"""Документация заказа: загрузка файлов, видимость для клиента, скачивание."""
from __future__ import annotations

import secrets
from pathlib import Path
from typing import List, Optional

from ..models import Document
from .base import BaseService, NotFoundError, ValidationError

ALLOWED_EXT = {".pdf", ".jpg", ".jpeg", ".png", ".txt", ".docx"}
DOC_TYPES = ("Фото повреждений", "Скан документа", "Диагностическая карта", "Спецификация", "Акт", "Другое")
MAX_BYTES = 10 * 1024 * 1024


class DocumentService(BaseService):
    """Хранение документации; по умолчанию документ не виден клиенту."""

    def __init__(self, db, clock, uploadDir: str):
        super().__init__(db, clock)
        self._uploadDir = Path(uploadDir)
        self._uploadDir.mkdir(parents=True, exist_ok=True)

    def upload(self, orderId: int, userId: int, fileName: str, content: bytes, title: str, docType: str,
               visibleToClient: bool = False, stageId: Optional[int] = None) -> Document:
        """Сохраняет файл и привязывает его к заказу (и автомобилю заказа).

        :raises ValidationError: при недопустимом расширении, пустом файле или размере более 10 МБ
        """
        order = self.db.execute("SELECT car_id FROM orders WHERE id = ?", (orderId,)).fetchone()
        if order is None:
            raise NotFoundError("Заказ-наряд не найден")
        ext = Path(fileName or "").suffix.lower()
        if ext not in ALLOWED_EXT:
            raise ValidationError("Допустимые форматы: PDF, JPG, PNG, DOCX, TXT", "bad-format")
        if not content or len(content) > MAX_BYTES:
            raise ValidationError("Файл пуст или превышает 10 МБ", "bad-size")
        if docType not in DOC_TYPES:
            raise ValidationError("Неизвестный тип документа", "bad-doctype")
        stored = f"{secrets.token_hex(12)}{ext}"
        (self._uploadDir / stored).write_bytes(content)
        cur = self.db.execute(
            "INSERT INTO documents (order_id, car_id, stage_id, title, doc_type, file_name, stored_name, uploaded_at,"
            " uploaded_by, visible_to_client) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (orderId, order["car_id"], stageId, (title or fileName).strip(), docType, Path(fileName).name, stored,
             self.now(), userId, int(visibleToClient)))
        self.recordHistory(orderId, userId, "DOC_UPLOADED", None, (title or fileName).strip(), visibleToClient)
        self.db.commit()
        return Document.fromRow(self.db.execute("SELECT * FROM documents WHERE id = ?", (cur.lastrowid,)).fetchone())

    def setVisibility(self, docId: int, visible: bool) -> None:
        """Включает или отключает показ документа на клиентской странице."""
        self.db.execute("UPDATE documents SET visible_to_client = ? WHERE id = ?", (int(visible), docId))
        self.db.commit()

    def listForOrder(self, orderId: int) -> List[dict]:
        """Документы заказа (для администратора и механика)."""
        rows = self.db.execute(
            "SELECT d.*, u.full_name FROM documents d JOIN users u ON u.id = d.uploaded_by WHERE d.order_id = ? "
            "ORDER BY d.id", (orderId,)).fetchall()
        return [{**Document.fromRow(r).toDict(), "uploader": r["full_name"]} for r in rows]

    def getFile(self, docId: int, onlyClientVisible: bool = False, orderId: Optional[int] = None):
        """Возвращает ``(путь, имя файла)`` для скачивания.

        :param onlyClientVisible: ограничить документами, доступными клиенту
        :param orderId: ограничить документами конкретного заказа (для публичных ссылок)
        """
        doc = Document.fromRow(self.db.execute("SELECT * FROM documents WHERE id = ?", (docId,)).fetchone())
        if doc is None or (onlyClientVisible and not doc.visibleToClient) or (orderId and doc.orderId != orderId):
            raise NotFoundError("Документ не найден")
        path = self._uploadDir / doc.storedName
        if not path.exists():
            raise NotFoundError("Файл документа отсутствует на диске")
        return path, doc.fileName
