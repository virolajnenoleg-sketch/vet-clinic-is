"""Страницы и API аутентификации."""
import secrets

from flask import Blueprint, g, jsonify, redirect, render_template, session, url_for

from . import body, currentUser, requireAuth, svc

bp = Blueprint("auth", __name__)


@bp.get("/login")
def loginPage():
    """Страница входа для сотрудников."""
    user = currentUser()
    if user:
        return redirect(url_for("admin.adminPage" if user.role == "ADMIN" else "mechanic.mechanicPage"))
    return render_template("login.html")


@bp.post("/api/login")
def login():
    """Вход по логину и паролю; при успехе создаётся сессия и выдаётся CSRF-токен."""
    data = body()
    user = svc().auth.authenticate(str(data.get("login", "")), str(data.get("password", "")))
    if user is None:
        return jsonify(error={"code": "bad-credentials", "message": "Неверный логин или пароль"}), 401
    session.clear()
    session["uid"] = user.id
    session["csrf"] = secrets.token_hex(16)
    return jsonify(user=user.toDict(), csrf=session["csrf"],
                   redirect="/admin" if user.role == "ADMIN" else "/mechanic")


@bp.post("/api/logout")
@requireAuth()
def logout():
    """Завершение сессии."""
    session.clear()
    return jsonify(ok=True)


@bp.get("/api/me")
@requireAuth()
def me():
    """Текущий пользователь и CSRF-токен."""
    return jsonify(user=g.user.toDict(), csrf=session["csrf"])
