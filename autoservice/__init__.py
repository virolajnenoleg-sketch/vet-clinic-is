"""Информационная система автосервиса: фабрика приложения Flask."""
from __future__ import annotations

import os
import secrets
from datetime import datetime
from pathlib import Path

from flask import Flask, g, jsonify, request, session

from .db import connect, initSchema
from .services.base import AppError


def createApp(config: dict = None) -> Flask:
    """Создаёт и настраивает приложение.

    :param config: переопределение настроек (``DATABASE``, ``UPLOAD_DIR``, ``SECRET_KEY``, ``TESTING``)
    """
    app = Flask(__name__)
    base = Path(__file__).resolve().parent.parent
    app.config.update(
        DATABASE=str(base / "instance" / "autoservice.db"),
        UPLOAD_DIR=str(base / "instance" / "uploads"),
        SECRET_KEY=os.environ.get("AUTOSERVICE_SECRET") or secrets.token_hex(32),
        MAX_CONTENT_LENGTH=12 * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        CLOCK=datetime.now,
    )
    if config:
        app.config.update(config)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True) if app.config["DATABASE"] != ":memory:" else None

    @app.before_request
    def openDb():
        """Открывает соединение с БД и проверяет CSRF-токен для изменяющих запросов."""
        g.db = connect(app.config["DATABASE"])
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.path.startswith("/api/") \
                and request.endpoint not in ("auth.login", "public.bookSlot", "public.cancelBooking"):
            if request.headers.get("X-CSRF-Token") != session.get("csrf") or not session.get("csrf"):
                return jsonify(error={"code": "csrf", "message": "Недействительный CSRF-токен"}), 403

    @app.teardown_request
    def closeDb(_exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.errorhandler(AppError)
    def handleAppError(err: AppError):
        return jsonify(error={"code": err.code, "message": err.message}), err.status

    @app.errorhandler(404)
    def handleNotFound(_e):
        return jsonify(error={"code": "not-found", "message": "Страница не найдена"}), 404

    @app.errorhandler(413)
    def handleTooLarge(_e):
        return jsonify(error={"code": "too-large", "message": "Файл превышает 10 МБ"}), 413

    @app.after_request
    def securityHeaders(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'"
        if request.path.startswith("/api/") or request.path.startswith("/o/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    from .web import auth_routes, admin_routes, mechanic_routes, public_routes
    for module in (auth_routes, admin_routes, mechanic_routes, public_routes):
        app.register_blueprint(module.bp)

    with app.app_context():
        conn = connect(app.config["DATABASE"])
        initSchema(conn)
        conn.close()
    return app
