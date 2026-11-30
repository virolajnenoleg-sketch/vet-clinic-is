"""Аутентификация сотрудников и проверка ролей (RBAC)."""
from __future__ import annotations

from typing import Optional

from werkzeug.security import check_password_hash, generate_password_hash

from ..models import User
from .base import BaseService, ForbiddenError

MAX_FAILED_ATTEMPTS = 5


class AuthService(BaseService):
    """Проверка логина и пароля, хеширование паролей, защита от подбора."""

    _failed: dict = {}

    @staticmethod
    def hashPassword(password: str) -> str:
        """Возвращает хеш пароля (scrypt с солью)."""
        return generate_password_hash(password)

    def authenticate(self, login: str, password: str) -> Optional[User]:
        """Проверяет учётные данные.

        После пяти неудачных попыток подряд вход для логина блокируется до перезапуска сервера.

        :param login: логин
        :param password: пароль в открытом виде
        :return: пользователь либо ``None``, если данные неверны, учётная запись заблокирована
                 или превышен лимит попыток
        """
        key = (login or "").strip().lower()
        if self._failed.get(key, 0) >= MAX_FAILED_ATTEMPTS:
            return None
        user = User.fromRow(self.db.execute(
            "SELECT * FROM users WHERE lower(login) = ?", (key,)).fetchone())
        if user is None or not user.isActive or not check_password_hash(user.passwordHash, password or ""):
            self._failed[key] = self._failed.get(key, 0) + 1
            return None
        self._failed.pop(key, None)
        return user

    def getUser(self, userId: int) -> Optional[User]:
        """Загружает пользователя по идентификатору."""
        return User.fromRow(self.db.execute("SELECT * FROM users WHERE id = ?", (userId,)).fetchone())

    @staticmethod
    def requireRole(user: Optional[User], *roles: str) -> None:
        """Бросает :class:`ForbiddenError`, если роль пользователя не входит в ``roles``."""
        if user is None or user.role not in roles:
            raise ForbiddenError("Недостаточно прав для выполнения операции")

    def getMechanicByUser(self, userId: int):
        """Возвращает карточку механика, связанную с учётной записью."""
        from ..models import Mechanic
        return Mechanic.fromRow(self.db.execute(
            "SELECT * FROM mechanics WHERE user_id = ?", (userId,)).fetchone())

    @classmethod
    def resetAttempts(cls) -> None:
        """Сбрасывает счётчики неудачных входов (используется в тестах)."""
        cls._failed.clear()
