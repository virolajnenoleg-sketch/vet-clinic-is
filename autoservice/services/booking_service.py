"""Онлайн-запись на сервис: свободные слоты, защищённое от двойного бронирования резервирование, отмена."""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from typing import List, Optional

from ..models import Booking
from .base import BaseService, ConflictError, NotFoundError, ValidationError
from .client_service import normalizePhone

SERVICE_TYPES = ("Диагностика", "Плановое ТО", "Ремонт ходовой", "Ремонт двигателя", "Кузовной ремонт",
                 "Шиномонтаж", "Другое")
WORK_HOURS = (9, 10, 11, 12, 14, 15, 16, 17)  # 13:00 — обеденный перерыв
POSTS = 2


class BookingService(BaseService):
    """Новая функция «Онлайн-запись на сервис»."""

    def generateSlots(self, startDate: str, days: int = 14, posts: int = POSTS) -> int:
        """Создаёт слоты на ``days`` дней вперёд (воскресенье — выходной, суббота до 15:00).

        :return: число созданных слотов
        """
        created = 0
        day = datetime.strptime(startDate, "%Y-%m-%d")
        for offset in range(days):
            current = day + timedelta(days=offset)
            if current.weekday() == 6:
                continue
            hours = [h for h in WORK_HOURS if current.weekday() != 5 or h < 15]
            for hour in hours:
                for post in range(1, posts + 1):
                    cur = self.db.execute(
                        "INSERT OR IGNORE INTO time_slots (slot_start, duration_min, post_no) VALUES (?,60,?)",
                        (current.replace(hour=hour).strftime("%Y-%m-%d %H:%M"), post))
                    created += cur.rowcount
        self.db.commit()
        return created

    def getFreeSlots(self, date: str) -> List[dict]:
        """Возвращает время визита на дату: для каждого часа — число свободных постов.

        Прошедшее время и занятые слоты не показываются как доступные (``free = 0``).
        """
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except (TypeError, ValueError):
            raise ValidationError("Дата должна быть в формате ГГГГ-ММ-ДД", "bad-date")
        nowText = self.clock().strftime("%Y-%m-%d %H:%M")
        rows = self.db.execute(
            "SELECT substr(slot_start, 12, 5) AS t, slot_start, SUM(status = 'FREE') AS free, COUNT(*) AS total "
            "FROM time_slots WHERE substr(slot_start, 1, 10) = ? GROUP BY slot_start ORDER BY slot_start", (date,)).fetchall()
        return [{"time": r["t"], "free": 0 if r["slot_start"] <= nowText else int(r["free"] or 0), "total": r["total"]}
                for r in rows]

    def bookSlot(self, date: str, time: str, clientName: str, phone: str, carInfo: str,
                 serviceType: str, comment: str = "") -> dict:
        """Бронирует слот и создаёт предварительную заявку.

        Резервирование выполняется одним атомарным оператором ``UPDATE ... WHERE status = 'FREE'``,
        поэтому один и тот же слот не может быть занят двумя клиентами одновременно.

        :return: словарь с заявкой, постом и токеном отмены
        :raises ConflictError: если на выбранное время не осталось свободных постов
        :raises ValidationError: при неверных данных клиента или времени в прошлом
        """
        clientName = (clientName or "").strip()
        if len(clientName) < 2:
            raise ValidationError("Укажите имя", "bad-name")
        if not (carInfo or "").strip():
            raise ValidationError("Укажите марку и модель автомобиля", "bad-car")
        if serviceType not in SERVICE_TYPES:
            raise ValidationError("Выберите вид услуги из списка", "bad-service")
        phone = normalizePhone(phone)
        slotStart = f"{date} {time}"
        try:
            when = datetime.strptime(slotStart, "%Y-%m-%d %H:%M")
        except ValueError:
            raise ValidationError("Некорректные дата или время", "bad-date")
        if when <= self.clock():
            raise ValidationError("Нельзя записаться на прошедшее время", "past-slot")
        token = secrets.token_urlsafe(16)
        cur = self.db.execute(
            "INSERT INTO bookings (client_name, phone, car_info, service_type, comment, created_at, status, cancel_token)"
            " VALUES (?,?,?,?,?,?, 'ACTIVE', ?)",
            (clientName, phone, carInfo.strip(), serviceType, (comment or "").strip(), self.now(), token))
        bookingId = cur.lastrowid
        reserved = self.db.execute(
            "UPDATE time_slots SET status = 'BOOKED', booking_id = ? WHERE id = ("
            "SELECT id FROM time_slots WHERE slot_start = ? AND status = 'FREE' ORDER BY post_no LIMIT 1)",
            (bookingId, slotStart))
        if reserved.rowcount != 1:
            self.db.rollback()
            raise ConflictError("Это время уже занято — выберите другое", "slot-taken")
        post = self.db.execute("SELECT post_no FROM time_slots WHERE booking_id = ?", (bookingId,)).fetchone()[0]
        self.db.commit()
        booking = self.getBooking(bookingId)
        return {"booking": booking.toDict(), "slotStart": slotStart, "post": post, "cancelToken": token}

    def getBooking(self, bookingId: int) -> Booking:
        """Возвращает заявку по идентификатору."""
        booking = Booking.fromRow(self.db.execute("SELECT * FROM bookings WHERE id = ?", (bookingId,)).fetchone())
        if booking is None:
            raise NotFoundError("Запись не найдена")
        return booking

    def cancelBooking(self, cancelToken: str) -> dict:
        """Отменяет запись по токену и освобождает слот для других клиентов.

        :raises NotFoundError: если токен неизвестен
        :raises ConflictError: если запись уже отменена
        """
        row = self.db.execute("SELECT * FROM bookings WHERE cancel_token = ?", (cancelToken,)).fetchone()
        if row is None:
            raise NotFoundError("Запись не найдена")
        if row["status"] == "CANCELED":
            raise ConflictError("Запись уже отменена", "already-canceled")
        self.db.execute("UPDATE bookings SET status = 'CANCELED' WHERE id = ?", (row["id"],))
        self.db.execute("UPDATE time_slots SET status = 'FREE', booking_id = NULL WHERE booking_id = ?", (row["id"],))
        self.db.commit()
        return {"status": "CANCELED"}

    def listBookings(self, dateFrom: str = "", dateTo: str = "") -> List[dict]:
        """Список записей для администратора с временем и постом."""
        sql = ("SELECT b.*, s.slot_start, s.post_no FROM bookings b LEFT JOIN time_slots s ON s.booking_id = b.id "
               "WHERE 1=1 ")
        params: list = []
        if dateFrom:
            sql += "AND (s.slot_start >= ? OR s.slot_start IS NULL) "; params.append(dateFrom)
        if dateTo:
            sql += "AND (s.slot_start <= ? OR s.slot_start IS NULL) "; params.append(dateTo + " 23:59")
        sql += "ORDER BY COALESCE(s.slot_start, b.created_at)"
        return [{"id": r["id"], "clientName": r["client_name"], "phone": r["phone"], "carInfo": r["car_info"],
                 "serviceType": r["service_type"], "comment": r["comment"], "status": r["status"],
                 "slotStart": r["slot_start"], "post": r["post_no"], "createdAt": r["created_at"]}
                for r in self.db.execute(sql, params)]
