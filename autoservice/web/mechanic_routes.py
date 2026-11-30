"""Рабочее место механика: назначенные задания, фиксация выполнения этапов."""
from flask import Blueprint, g, jsonify, render_template, request

from ..services.base import ForbiddenError
from . import body, requireAuth, svc

bp = Blueprint("mechanic", __name__)


@bp.get("/mechanic")
def mechanicPage():
    """Страница механика (авторизация проверяется API; без входа — переход на форму входа в скрипте)."""
    return render_template("mechanic.html")


def _mechanicId(s):
    mech = s.auth.getMechanicByUser(g.user.id)
    if mech is None:
        raise ForbiddenError("Для учётной записи не заведён механик")
    return mech


@bp.get("/api/mechanic/tasks")
@requireAuth("MECHANIC")
def tasks():
    """Задания текущего механика; параметр ``status`` фильтрует по состоянию этапа."""
    s = svc()
    mech = _mechanicId(s)
    return jsonify(mechanic={"id": mech.id, "fullName": mech.fullName, "specialization": mech.specialization},
                   tasks=s.stages.listForMechanic(mech.id, request.args.get("status", "")))


@bp.post("/api/mechanic/stages/<int:stageId>/start")
@requireAuth("MECHANIC")
def start(stageId):
    """Фиксация начала этапа."""
    return jsonify(stage=svc().stages.startStage(stageId, g.user).toDict())


@bp.post("/api/mechanic/stages/<int:stageId>/complete")
@requireAuth("MECHANIC")
def complete(stageId):
    """Фиксация завершения этапа."""
    return jsonify(svc().stages.completeStage(stageId, g.user))


@bp.post("/api/mechanic/stages/<int:stageId>/rework")
@requireAuth("MECHANIC")
def rework(stageId):
    """Перевод этапа в «Требует доработки» (причина обязательна)."""
    return jsonify(stage=svc().stages.sendToRework(stageId, body().get("reason", ""), g.user).toDict())


@bp.post("/api/mechanic/stages/<int:stageId>/comments")
@requireAuth("MECHANIC")
def comment(stageId):
    """Комментарий к этапу; ``visibleToClient`` управляет показом клиенту."""
    d = body()
    return jsonify(svc().stages.addComment(stageId, g.user, d.get("text", ""), bool(d.get("visibleToClient")))), 201


@bp.get("/api/mechanic/orders/<int:orderId>")
@requireAuth("MECHANIC")
def orderBrief(orderId):
    """Краткие сведения о заказе, по которому у механика есть этап: автомобиль, жалоба, документы."""
    s = svc()
    mech = _mechanicId(s)
    if s.db.execute("SELECT 1 FROM stages WHERE order_id = ? AND mechanic_id = ?", (orderId, mech.id)).fetchone() is None:
        raise ForbiddenError("Заказ не связан с вашими заданиями")
    details = s.orders.getDetails(orderId)
    car = details["car"]
    return jsonify(number=details["order"]["number"], typeLabel=details["order"]["typeLabel"],
                   complaint=details["order"]["complaint"], diagnosis=details["order"]["preliminaryDiagnosis"],
                   car={k: car[k] for k in ("brand", "model", "year", "licensePlate", "vin", "mileage")},
                   documents=s.docs.listForOrder(orderId))
