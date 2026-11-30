"""Базовые классы сервисного слоя: ошибки, время, история изменений."""
from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Callable, Optional

DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"
DATE_FORMAT = "%Y-%m-%d"


class AppError(Exception):
    """Прикладная ошибка с HTTP-статусом и машинным кодом."""

    status = 400
    code = "bad-request"

    def __init__(self, message: str, code: Optional[str] = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class ValidationError(AppError):
    """Некорректные входные данные (HTTP 422)."""
    status = 422
    code = "validation"


class NotFoundError(AppError):
    """Объект не найден (HTTP 404)."""
    status = 404
    code = "not-found"


class ConflictError(AppError):
    """Операция недопустима в текущем состоянии (HTTP 409)."""
    status = 409
    code = "conflict"


class ForbiddenError(AppError):
    """Недостаточно прав (HTTP 403)."""
    status = 403
    code = "forbidden"


class BaseService:
    """Базовый сервис: доступ к БД, время и запись истории изменений.

    :param db: соединение SQLite
    :param clock: функция, возвращающая текущие дату и время (подменяется в тестах)
    """

    def __init__(self, db: sqlite3.Connection, clock: Callable[[], datetime] = datetime.now):
        self.db = db
        self.clock = clock

    def now(self) -> str:
        """Текущие дата и время в формате ``YYYY-MM-DD HH:MM:SS``."""
        return self.clock().strftime(DATETIME_FORMAT)

    def today(self) -> str:
        """Текущая дата в формате ``YYYY-MM-DD``."""
        return self.clock().strftime(DATE_FORMAT)

    def recordHistory(self, orderId: int, userId: Optional[int], changeType: str,
                      oldValue: Optional[str] = None, newValue: Optional[str] = None,
                      visibleToClient: bool = False) -> None:
        """Добавляет запись в историю изменений заказа (журнал только дополняется).

        :param orderId: идентификатор заказа
        :param userId: автор изменения (``None`` для системных действий)
        :param changeType: вид изменения, например ``STATUS`` или ``PRICE_CHANGED``
        :param oldValue: прежнее значение
        :param newValue: новое значение
        :param visibleToClient: показывать ли запись на клиентской странице
        """
        self.db.execute(
            "INSERT INTO order_history (order_id, changed_at, user_id, change_type, old_value, new_value,"
            " visible_to_client) VALUES (?,?,?,?,?,?,?)",
            (orderId, self.now(), userId, changeType, oldValue, newValue, int(visibleToClient)))
