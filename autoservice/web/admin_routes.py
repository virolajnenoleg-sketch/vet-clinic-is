"""Рабочее место администратора (мастера-приёмщика): заказы, смета, этапы, документы, ссылки, отчёты."""
from flask import Blueprint, g, jsonify, render_template, request, send_file

from ..services.base import ValidationError
from . import body, requireAuth, svc

bp = Blueprint("admin", __name__)


@bp.get("/admin")
def adminPage():
    """Страница администратора (данные загружаются через API)."""
    return render_template("admin.html")


@bp.get("/api/admin/dashboard")
@requireAuth("ADMIN")
def dashboard():
    """Показатели дашборда."""
    return jsonify(svc().reports.dashboard())


@bp.get("/api/admin/catalog")
@requireAuth("ADMIN")
def catalog():
    """Справочники: прайс-лист, запчасти, механики."""
    s = svc()
    return jsonify(services=[i.toDict() for i in s.clients.listServices()],
                   parts=[p.toDict() for p in s.clients.listParts()], mechanics=s.clients.listMechanics())


@bp.get("/api/admin/clients")
@requireAuth("ADMIN")
def clients():
    """Поиск клиентов (имя, телефон, ГРЗ, VIN) вместе с автомобилями."""
    return jsonify(clients=svc().clients.searchClients(request.args.get("q", "")))


@bp.post("/api/admin/clients")
@requireAuth("ADMIN")
def createClient():
    """Регистрация клиента; опционально сразу с автомобилем (поле ``car``)."""
    d, s = body(), svc()
    client = s.clients.registerClient(d.get("name", ""), d.get("phone", ""), d.get("clientType", "PERSON"),
                                      d.get("email"), d.get("address"))
    car = None
    if d.get("car"):
        c = d["car"]
        car = s.clients.registerCar(client.id, c.get("brand", ""), c.get("model", ""), c.get("year", 0),
                                    c.get("licensePlate", ""), c.get("vin", ""), c.get("mileage", 0)).toDict()
    return jsonify(client=client.toDict(), car=car), 201


@bp.post("/api/admin/clients/<int:clientId>/cars")
@requireAuth("ADMIN")
def createCar(clientId):
    """Регистрация автомобиля существующего клиента."""
    c = body()
    car = svc().clients.registerCar(clientId, c.get("brand", ""), c.get("model", ""), c.get("year", 0),
                                    c.get("licensePlate", ""), c.get("vin", ""), c.get("mileage", 0))
    return jsonify(car=car.toDict()), 201


@bp.get("/api/admin/orders")
@requireAuth("ADMIN")
def listOrders():
    """Реестр заказ-нарядов с фильтрами ``status``, ``type``, ``q``, ``from``, ``to``."""
    a = request.args
    return jsonify(svc().orders.listOrders(a.get("status", ""), a.get("q", ""), a.get("type", ""), a.get("from", ""),
                                           a.get("to", ""), min(int(a.get("limit", 100)), 200), int(a.get("offset", 0))))


@bp.post("/api/admin/orders")
@requireAuth("ADMIN")
def createOrder():
    """Создание заказ-наряда."""
    d = body()
    order = svc().orders.createOrder(g.user.id, int(d.get("clientId", 0)), int(d.get("carId", 0)), d.get("orderType", ""),
                                     d.get("complaint", ""), d.get("preliminaryDiagnosis", ""),
                                     d.get("mileageIn"), d.get("plannedEnd") or None)
    return jsonify(order=order.toDict()), 201


def _orderPayload(orderId):
    s = svc()
    data = s.orders.getDetails(orderId)
    data["stages"] = s.stages.listForOrder(orderId)
    data["gantt"] = s.gantt.build(orderId)
    data["documents"] = s.docs.listForOrder(orderId)
    data["links"] = s.links.listLinks(orderId)
    return data


@bp.get("/api/admin/orders/<int:orderId>")
@requireAuth("ADMIN")
def orderDetails(orderId):
    """Карточка заказа: смета, этапы, диаграмма Ганта, документы, ссылки, история."""
    return jsonify(_orderPayload(orderId))


@bp.patch("/api/admin/orders/<int:orderId>")
@requireAuth("ADMIN")
def updateOrder(orderId):
    """Изменение срока готовности, диагноза и комментария."""
    d = body()
    svc().orders.updateOrder(orderId, g.user.id, d.get("plannedEnd"), d.get("adminComment"), d.get("preliminaryDiagnosis"))
    return jsonify(_orderPayload(orderId))


@bp.post("/api/admin/orders/<int:orderId>/status")
@requireAuth("ADMIN")
def changeStatus(orderId):
    """Смена состояния заказа по событию (agree, markReady, handOver, cancel, returnToRepair)."""
    svc().orders.changeStatus(orderId, body().get("event", ""), g.user.id)
    return jsonify(_orderPayload(orderId))


@bp.post("/api/admin/orders/<int:orderId>/items/work")
@requireAuth("ADMIN")
def addWork(orderId):
    """Добавление работы из прайс-листа в смету."""
    d = body()
    svc().estimate.addWork(orderId, int(d.get("serviceId", 0)), d.get("quantity", 1), g.user.id)
    return jsonify(_orderPayload(orderId)), 201


@bp.post("/api/admin/orders/<int:orderId>/items/part")
@requireAuth("ADMIN")
def addPart(orderId):
    """Добавление запчасти в смету."""
    d = body()
    svc().estimate.addPart(orderId, int(d.get("partId", 0)), d.get("quantity", 1), g.user.id)
    return jsonify(_orderPayload(orderId)), 201


@bp.delete("/api/admin/orders/<int:orderId>/items/<int:itemId>")
@requireAuth("ADMIN")
def removeItem(orderId, itemId):
    """Удаление позиции сметы."""
    svc().estimate.removeItem(itemId, g.user.id)
    return jsonify(_orderPayload(orderId))


@bp.patch("/api/admin/orders/<int:orderId>/items/<int:itemId>")
@requireAuth("ADMIN")
def changePrice(orderId, itemId):
    """Изменение цены позиции."""
    svc().estimate.changeItemPrice(itemId, body().get("unitPrice"), g.user.id)
    return jsonify(_orderPayload(orderId))


@bp.post("/api/admin/orders/<int:orderId>/discount")
@requireAuth("ADMIN")
def discount(orderId):
    """Установка скидки на заказ."""
    svc().estimate.applyDiscount(orderId, body().get("percent"), g.user.id)
    return jsonify(_orderPayload(orderId))


@bp.post("/api/admin/orders/<int:orderId>/stages")
@requireAuth("ADMIN")
def createStage(orderId):
    """Создание этапа вручную."""
    d = body()
    svc().stages.createStage(orderId, g.user.id, d.get("name", ""), d.get("plannedStart", ""), d.get("plannedEnd", ""),
                             d.get("mechanicId"), d.get("normHours", 1), d.get("priority", 2))
    return jsonify(_orderPayload(orderId)), 201


@bp.post("/api/admin/orders/<int:orderId>/stages/plan")
@requireAuth("ADMIN")
def planStages(orderId):
    """Автоматическое формирование этапов по работам сметы."""
    d = body()
    if not d.get("startDate"):
        raise ValidationError("Укажите дату начала работ", "bad-date")
    svc().stages.planFromEstimate(orderId, g.user.id, d["startDate"], d.get("mechanicId"))
    return jsonify(_orderPayload(orderId)), 201


@bp.patch("/api/admin/stages/<int:stageId>")
@requireAuth("ADMIN")
def updateStage(stageId):
    """Изменение плановых сроков, приоритета и исполнителя этапа."""
    d, s = body(), svc()
    stage = s.stages.getStage(stageId)
    if d.get("mechanicId"):
        s.stages.assignMechanic(stageId, int(d["mechanicId"]), g.user.id)
    if d.get("plannedStart") or d.get("plannedEnd") or d.get("priority"):
        s.stages.reschedule(stageId, g.user.id, d.get("plannedStart", stage.plannedStart),
                            d.get("plannedEnd", stage.plannedEnd), d.get("priority"))
    return jsonify(_orderPayload(stage.orderId))


@bp.post("/api/admin/orders/<int:orderId>/documents")
@requireAuth("ADMIN")
def uploadDocument(orderId):
    """Загрузка документа (multipart/form-data: file, title, docType, visible)."""
    f = request.files.get("file")
    if f is None:
        raise ValidationError("Файл не передан", "no-file")
    svc().docs.upload(orderId, g.user.id, f.filename or "", f.read(), request.form.get("title", ""),
                      request.form.get("docType", "Другое"), request.form.get("visible") == "1")
    return jsonify(_orderPayload(orderId)), 201


@bp.patch("/api/admin/documents/<int:docId>")
@requireAuth("ADMIN")
def documentVisibility(docId):
    """Включение/отключение показа документа клиенту."""
    s = svc()
    s.docs.setVisibility(docId, bool(body().get("visible")))
    return jsonify(ok=True)


@bp.get("/api/admin/documents/<int:docId>/download")
@requireAuth("ADMIN", "MECHANIC")
def downloadDocument(docId):
    """Скачивание документа сотрудником."""
    path, name = svc().docs.getFile(docId)
    return send_file(path, as_attachment=True, download_name=name)


@bp.post("/api/admin/orders/<int:orderId>/links")
@requireAuth("ADMIN")
def createLink(orderId):
    """Создание индивидуальной ссылки; токен показывается только в этом ответе."""
    result = svc().links.createLink(orderId, g.user.id, int(body().get("days", 14)))
    return jsonify(url=request.host_url.rstrip("/") + "/o/" + result["token"], expiresAt=result["expiresAt"]), 201


@bp.delete("/api/admin/links/<int:linkId>")
@requireAuth("ADMIN")
def revokeLink(linkId):
    """Отзыв ссылки."""
    svc().links.revokeLink(linkId, g.user.id)
    return jsonify(ok=True)


@bp.get("/api/admin/bookings")
@requireAuth("ADMIN")
def bookings():
    """Записи клиентов на сервис."""
    return jsonify(bookings=svc().booking.listBookings(request.args.get("from", ""), request.args.get("to", "")))


@bp.get("/api/admin/reports")
@requireAuth("ADMIN")
def reports():
    """Отчёты за период: загрузка механиков, план/факт, просрочки, завершённые этапы."""
    s, a = svc(), request.args
    today = s.reports.today()
    start, end = a.get("from") or today[:8] + "01", a.get("to") or today
    return jsonify(dateFrom=start, dateTo=end, mechanicLoad=s.reports.mechanicLoad(start, end),
                   planVsFact=s.reports.planVsFact(start, end), overdue=s.reports.overdueStages(),
                   completed=s.reports.completedStages(start, end))
