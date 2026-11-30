"""Веб-слой: Blueprint'ы REST API и страниц, общие помощники."""
from __future__ import annotations

from functools import wraps
from types import SimpleNamespace

from flask import current_app, g, jsonify, request, session

from ..models import User
from ..services.access_link_service import AccessLinkService
from ..services.auth_service import AuthService
from ..services.base import ForbiddenError, ValidationError
from ..services.booking_service import BookingService
from ..services.client_service import ClientService
from ..services.document_service import DocumentService
from ..services.estimate_service import EstimateService
from ..services.gantt_service import GanttService
from ..services.order_service import OrderService
from ..services.report_service import ReportService
from ..services.stage_service import StageService


def svc() -> SimpleNamespace:
    """Создаёт набор сервисов на соединении текущего запроса."""
    clock = current_app.config["CLOCK"]
    db = g.db
    return SimpleNamespace(
        auth=AuthService(db, clock), clients=ClientService(db, clock), orders=OrderService(db, clock),
        estimate=EstimateService(db, clock), stages=StageService(db, clock), booking=BookingService(db, clock),
        links=AccessLinkService(db, clock), gantt=GanttService(db, clock), reports=ReportService(db, clock),
        docs=DocumentService(db, clock, current_app.config["UPLOAD_DIR"]))


def currentUser() -> User | None:
    """Пользователь текущей сессии (``None``, если не авторизован или учётная запись заблокирована)."""
    uid = session.get("uid")
    if not uid:
        return None
    user = AuthService(g.db).getUser(uid)
    return user if user and user.isActive else None


def requireAuth(*roles: str):
    """Декоратор: доступ только для авторизованных пользователей с одной из ролей (RBAC)."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            user = currentUser()
            if user is None:
                return jsonify(error={"code": "unauthorized", "message": "Требуется вход в систему"}), 401
            if roles and user.role not in roles:
                raise ForbiddenError("Недостаточно прав для выполнения операции")
            g.user = user
            return func(*args, **kwargs)
        return wrapper
    return decorator


def body() -> dict:
    """JSON-тело запроса как словарь."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("Ожидается JSON-объект", "bad-json")
    return data
