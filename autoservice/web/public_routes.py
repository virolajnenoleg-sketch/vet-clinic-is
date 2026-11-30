"""Публичные страницы без авторизации: онлайн-запись и страница заказа по индивидуальной ссылке."""
from flask import Blueprint, jsonify, render_template, request, send_file

from ..services.base import NotFoundError
from ..services.booking_service import SERVICE_TYPES
from . import body, svc

bp = Blueprint("public", __name__)


@bp.get("/")
def indexPage():
    """Главная: онлайн-запись и вход."""
    return render_template("booking.html", serviceTypes=SERVICE_TYPES)


@bp.get("/o/<token>")
def orderPage(token):
    """Страница заказа по индивидуальной ссылке (данные подгружаются через API)."""
    return render_template("client_order.html", token=token)


@bp.get("/api/public/slots")
def slots():
    """Свободное время на дату: ``?date=ГГГГ-ММ-ДД``."""
    date = request.args.get("date", "")
    return jsonify(date=date, slots=svc().booking.getFreeSlots(date))


@bp.post("/api/public/book")
def bookSlot():
    """Бронирование слота (новая функция «Онлайн-запись»)."""
    d = body()
    result = svc().booking.bookSlot(d.get("date", ""), d.get("time", ""), d.get("name", ""), d.get("phone", ""),
                                    d.get("car", ""), d.get("serviceType", ""), d.get("comment", ""))
    return jsonify(result), 201


@bp.post("/api/public/cancel")
def cancelBooking():
    """Отмена записи клиентом по токену отмены."""
    return jsonify(svc().booking.cancelBooking(body().get("cancelToken", "")))


@bp.get("/api/public/order/<token>")
def clientOrder(token):
    """Сведения о заказе для клиента (только просмотр, разрешённые данные)."""
    return jsonify(svc().links.buildClientView(token))


@bp.get("/api/public/order/<token>/documents/<int:docId>")
def clientDocument(token, docId):
    """Скачивание документа, разрешённого к показу клиенту."""
    s = svc()
    link = s.links.resolveToken(token)
    path, name = s.docs.getFile(docId, onlyClientVisible=True, orderId=link.orderId)
    return send_file(path, as_attachment=True, download_name=name)
