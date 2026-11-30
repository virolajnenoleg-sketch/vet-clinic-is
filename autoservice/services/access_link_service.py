"""Индивидуальные ссылки клиента на страницу заказа (без регистрации и личного кабинета)."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import List

from ..models import (AccessLink, ORDER_STATUS_LABELS, ORDER_TYPE_LABELS, STAGE_STATUS_LABELS)
from .base import BaseService, ConflictError, NotFoundError, ValidationError
from .gantt_service import GanttService

LINK_ERROR = "Ссылка недействительна, просрочена или отозвана"
VISIBLE_HISTORY = {"ORDER_CREATED": "Заказ-наряд зарегистрирован", "STATUS": "Изменено состояние заказа",
                   "STAGE_STARTED": "Начат этап", "STAGE_DONE": "Завершён этап", "STAGE_REWORK": "Этап отправлен на доработку",
                   "STAGE_RESCHEDULED": "Изменены сроки этапа", "PLANNED_END": "Изменён срок готовности",
                   "COMMENT": "Комментарий мастера", "DOC_UPLOADED": "Добавлен документ"}


def hashToken(token: str) -> str:
    """Возвращает SHA-256 токена; в базе хранится только хеш."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AccessLinkService(BaseService):
    """Выпуск, отзыв и проверка ссылок; формирование клиентского представления заказа."""

    def createLink(self, orderId: int, adminId: int, validDays: int = 14) -> dict:
        """Создаёт ссылку с непредсказуемым токеном (256 бит случайности).

        Токен возвращается один раз — повторно получить его нельзя, при утере создаётся новая ссылка.

        :param validDays: срок действия в днях (1–90)
        """
        if self.db.execute("SELECT 1 FROM orders WHERE id = ?", (orderId,)).fetchone() is None:
            raise NotFoundError("Заказ-наряд не найден")
        if not 1 <= int(validDays) <= 90:
            raise ValidationError("Срок действия ссылки — от 1 до 90 дней", "bad-days")
        token = secrets.token_urlsafe(32)
        expires = (self.clock() + timedelta(days=int(validDays))).strftime("%Y-%m-%d %H:%M:%S")
        self.db.execute(
            "INSERT INTO access_links (order_id, token_hash, created_at, created_by, expires_at) VALUES (?,?,?,?,?)",
            (orderId, hashToken(token), self.now(), adminId, expires))
        self.recordHistory(orderId, adminId, "LINK_CREATED", None, f"до {expires[:10]}", False)
        self.db.commit()
        return {"token": token, "expiresAt": expires}

    def revokeLink(self, linkId: int, adminId: int) -> None:
        """Отзывает ссылку: доступ по ней прекращается немедленно."""
        row = self.db.execute("SELECT * FROM access_links WHERE id = ?", (linkId,)).fetchone()
        if row is None:
            raise NotFoundError("Ссылка не найдена")
        if row["revoked"]:
            raise ConflictError("Ссылка уже отозвана", "already-revoked")
        self.db.execute("UPDATE access_links SET revoked = 1, revoked_at = ? WHERE id = ?", (self.now(), linkId))
        self.recordHistory(row["order_id"], adminId, "LINK_REVOKED", None, None, False)
        self.db.commit()

    def listLinks(self, orderId: int) -> List[dict]:
        """Ссылки заказа с признаком действительности (токен не возвращается)."""
        now = self.now()
        result = []
        for r in self.db.execute("SELECT * FROM access_links WHERE order_id = ? ORDER BY id DESC", (orderId,)):
            link = AccessLink.fromRow(r)
            result.append({"id": link.id, "createdAt": link.createdAt, "expiresAt": link.expiresAt,
                           "revoked": bool(link.revoked), "revokedAt": link.revokedAt, "active": link.isActive(now)})
        return result

    def resolveToken(self, token: str) -> AccessLink:
        """Находит действующую ссылку по токену.

        Для неизвестной, просроченной и отозванной ссылки возвращается одинаковая ошибка,
        чтобы не раскрывать, существует ли заказ.

        :raises NotFoundError: если ссылка недействительна
        """
        row = self.db.execute("SELECT * FROM access_links WHERE token_hash = ?", (hashToken(token or ""),)).fetchone()
        link = AccessLink.fromRow(row)
        if link is None or not link.isActive(self.now()):
            raise NotFoundError(LINK_ERROR, "link-invalid")
        return link

    def buildClientView(self, token: str) -> dict:
        """Данные клиентской страницы: только разрешённые сведения, без персональных данных и внутренней информации."""
        link = self.resolveToken(token)
        order = self.db.execute(
            "SELECT o.*, a.brand, a.model, a.year, a.license_plate FROM orders o JOIN cars a ON a.id = o.car_id "
            "WHERE o.id = ?", (link.orderId,)).fetchone()
        plate = order["license_plate"]
        items = [{"kind": "Работа" if i["item_type"] == "WORK" else "Запчасть", "name": i["name"],
                  "quantity": i["quantity"], "unitPrice": i["unit_price"], "total": i["total"]}
                 for i in self.db.execute("SELECT * FROM order_items WHERE order_id = ? ORDER BY id", (order["id"],))]
        gantt = GanttService(self.db, self.clock).build(order["id"], forClient=True)
        comments = []
        for s in self.db.execute("SELECT id, name FROM stages WHERE order_id = ?", (order["id"],)).fetchall():
            for c in self.db.execute("SELECT created_at, text FROM stage_comments WHERE stage_id = ? "
                                     "AND visible_to_client = 1 ORDER BY id", (s["id"],)):
                comments.append({"stage": s["name"], "createdAt": c["created_at"], "text": c["text"]})
        history = [{"changedAt": h["changed_at"], "title": VISIBLE_HISTORY.get(h["change_type"], h["change_type"]),
                    "text": self._historyText(h)}
                   for h in self.db.execute("SELECT * FROM order_history WHERE order_id = ? AND visible_to_client = 1 "
                                            "ORDER BY id DESC", (order["id"],))]
        docs = [{"id": d["id"], "title": d["title"], "docType": d["doc_type"], "uploadedAt": d["uploaded_at"]}
                for d in self.db.execute("SELECT * FROM documents WHERE order_id = ? AND visible_to_client = 1 "
                                         "ORDER BY id", (order["id"],))]
        last = self.db.execute("SELECT MAX(changed_at) FROM order_history WHERE order_id = ?", (order["id"],)).fetchone()[0]
        return {
            "number": order["number"], "status": order["status"], "statusLabel": ORDER_STATUS_LABELS[order["status"]],
            "typeLabel": ORDER_TYPE_LABELS[order["order_type"]], "createdAt": order["created_at"],
            "car": f'{order["brand"]} {order["model"]}, {order["year"]} г.', "plateMasked": plate[:1] + "***" + plate[-3:],
            "plannedEnd": order["planned_end"], "readyAt": order["ready_at"], "handedAt": order["handed_at"],
            "readyForPickup": order["status"] == "READY", "items": items, "discountPercent": order["discount_percent"],
            "totalCost": order["total_cost"], "gantt": gantt, "comments": comments, "history": history,
            "documents": docs, "lastChange": last, "linkExpiresAt": link.expiresAt,
        }

    @staticmethod
    def _historyText(h) -> str:
        if h["change_type"] == "STATUS":
            return f'{ORDER_STATUS_LABELS.get(h["old_value"], h["old_value"])} → {ORDER_STATUS_LABELS.get(h["new_value"], h["new_value"])}'
        return h["new_value"] or ""
