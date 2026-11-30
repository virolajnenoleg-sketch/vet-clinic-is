"""Регистрация клиентов и автомобилей, справочники."""
from __future__ import annotations

import re
from typing import List, Optional

from ..models import Car, Client, ServiceItem, SparePart
from .base import BaseService, ConflictError, NotFoundError, ValidationError

PHONE_RE = re.compile(r"^\+7\(\d{3}\)\d{3}-\d{2}-\d{2}$")
VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")


def normalizePhone(raw: str) -> str:
    """Приводит телефон к виду ``+7(900)111-22-33``.

    :raises ValidationError: если номер не содержит 10–11 цифр
    """
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 11 and digits[0] in "78":
        digits = digits[1:]
    if len(digits) != 10:
        raise ValidationError("Телефон должен содержать 10 цифр, например +7(900)111-22-33", "bad-phone")
    return f"+7({digits[:3]}){digits[3:6]}-{digits[6:8]}-{digits[8:]}"


class ClientService(BaseService):
    """Клиенты, автомобили, прайс-лист и справочник запчастей."""

    def registerClient(self, name: str, phone: str, clientType: str = "PERSON",
                       email: Optional[str] = None, address: Optional[str] = None) -> Client:
        """Регистрирует клиента.

        :param name: ФИО или наименование организации
        :param phone: телефон (нормализуется)
        :param clientType: ``PERSON`` или ``COMPANY``
        :return: созданный клиент
        :raises ValidationError: при пустом имени, неверном телефоне или типе
        """
        name = (name or "").strip()
        if len(name) < 2:
            raise ValidationError("Укажите ФИО или наименование клиента", "bad-name")
        if clientType not in ("PERSON", "COMPANY"):
            raise ValidationError("Категория клиента: PERSON или COMPANY", "bad-type")
        if email and "@" not in email:
            raise ValidationError("Некорректный адрес электронной почты", "bad-email")
        cur = self.db.execute(
            "INSERT INTO clients (name, client_type, phone, email, address) VALUES (?,?,?,?,?)",
            (name, clientType, normalizePhone(phone), email or None, address or None))
        self.db.commit()
        return self.getClient(cur.lastrowid)

    def getClient(self, clientId: int) -> Client:
        """Возвращает клиента или бросает :class:`NotFoundError`."""
        client = Client.fromRow(self.db.execute("SELECT * FROM clients WHERE id = ?", (clientId,)).fetchone())
        if client is None:
            raise NotFoundError("Клиент не найден")
        return client

    def registerCar(self, clientId: int, brand: str, model: str, year: int,
                    licensePlate: str, vin: str, mileage: int = 0) -> Car:
        """Регистрирует автомобиль клиента.

        :raises ValidationError: при неверном VIN, годе выпуска или пробеге
        :raises ConflictError: если ГРЗ или VIN уже есть в базе
        """
        self.getClient(clientId)
        vin = (vin or "").strip().upper()
        if not VIN_RE.match(vin):
            raise ValidationError("VIN — 17 символов (латиница без I, O, Q и цифры)", "bad-vin")
        plate = (licensePlate or "").strip().upper()
        if len(plate) < 6:
            raise ValidationError("Укажите государственный регистрационный номер", "bad-plate")
        if not (brand or "").strip() or not (model or "").strip():
            raise ValidationError("Укажите марку и модель", "bad-model")
        year = int(year)
        if not 1980 <= year <= self.clock().year + 1:
            raise ValidationError("Год выпуска вне допустимого диапазона", "bad-year")
        if int(mileage) < 0:
            raise ValidationError("Пробег не может быть отрицательным", "bad-mileage")
        exists = self.db.execute("SELECT 1 FROM cars WHERE vin = ? OR license_plate = ?", (vin, plate)).fetchone()
        if exists:
            raise ConflictError("Автомобиль с таким VIN или номером уже зарегистрирован", "car-exists")
        cur = self.db.execute(
            "INSERT INTO cars (client_id, brand, model, year, license_plate, vin, mileage) VALUES (?,?,?,?,?,?,?)",
            (clientId, brand.strip(), model.strip(), year, plate, vin, int(mileage)))
        self.db.commit()
        return Car.fromRow(self.db.execute("SELECT * FROM cars WHERE id = ?", (cur.lastrowid,)).fetchone())

    def searchClients(self, query: str = "") -> List[dict]:
        """Ищет клиентов по имени, телефону, ГРЗ или VIN; возвращает клиентов с их автомобилями."""
        like = f"%{(query or '').strip()}%"
        rows = self.db.execute(
            "SELECT DISTINCT c.* FROM clients c LEFT JOIN cars a ON a.client_id = c.id "
            "WHERE c.name LIKE ? OR c.phone LIKE ? OR a.license_plate LIKE ? OR a.vin LIKE ? "
            "ORDER BY c.name LIMIT 200", (like, like, like, like)).fetchall()
        result = []
        for row in rows:
            client = Client.fromRow(row).toDict()
            cars = self.db.execute("SELECT * FROM cars WHERE client_id = ? ORDER BY id", (row["id"],)).fetchall()
            client["cars"] = [Car.fromRow(c).toDict() for c in cars]
            result.append(client)
        return result

    def listServices(self) -> List[ServiceItem]:
        """Возвращает прайс-лист работ."""
        rows = self.db.execute("SELECT * FROM price_list ORDER BY category, name").fetchall()
        return [ServiceItem.fromRow(r) for r in rows]

    def listParts(self) -> List[SparePart]:
        """Возвращает справочник запчастей с остатками."""
        rows = self.db.execute("SELECT * FROM spare_parts ORDER BY name").fetchall()
        return [SparePart.fromRow(r) for r in rows]

    def listMechanics(self) -> List[dict]:
        """Возвращает механиков с числом активных этапов."""
        rows = self.db.execute(
            "SELECT m.*, (SELECT COUNT(*) FROM stages s WHERE s.mechanic_id = m.id "
            "AND s.status IN ('NOT_STARTED','IN_PROGRESS','REWORK')) AS active_stages FROM mechanics m ORDER BY m.full_name"
        ).fetchall()
        return [{"id": r["id"], "fullName": r["full_name"], "specialization": r["specialization"],
                 "phone": r["phone"], "activeStages": r["active_stages"]} for r in rows]
