"""Заказ-наряды: создание, поиск, смена состояния."""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from ..models import (Car, Client, Order, ORDER_STATUS_LABELS, ORDER_TYPE_LABELS, OrderItem)
from .base import BaseService, ConflictError, NotFoundError, ValidationError


class OrderTransitions:
    """Таблица допустимых переходов состояний заказ-наряда: (из, событие) -> в."""

    TABLE: Dict[Tuple[str, str], str] = {
        ("REGISTERED", "agree"): "AGREED",
        ("AGREED", "startRepair"): "IN_REPAIR",
        ("IN_REPAIR", "markReady"): "READY",
        ("READY", "returnToRepair"): "IN_REPAIR",
        ("READY", "handOver"): "COMPLETED",
        ("REGISTERED", "cancel"): "CANCELED",
        ("AGREED", "cancel"): "CANCELED",
        ("IN_REPAIR", "cancel"): "CANCELED",
    }

    @classmethod
    def target(cls, current: str, event: str) -> Optional[str]:
        """Возвращает новое состояние или ``None``, если переход недопустим."""
        return cls.TABLE.get((current, event))


class OrderService(BaseService):
    """Бизнес-логика заказ-нарядов."""

    def createOrder(self, adminId: int, clientId: int, carId: int, orderType: str,
                    complaint: str = "", preliminaryDiagnosis: str = "",
                    mileageIn: Optional[int] = None, plannedEnd: Optional[str] = None) -> Order:
        """Создаёт заказ-наряд и присваивает уникальный номер вида ``ЗН-2026-000123``.

        :param adminId: администратор, создающий заказ
        :param clientId: клиент
        :param carId: автомобиль (должен принадлежать клиенту)
        :param orderType: ``SERVICE``, ``DIAGNOSTICS`` или ``BODY``
        :param plannedEnd: согласованный срок готовности (``YYYY-MM-DD``)
        :return: созданный заказ в состоянии ``REGISTERED``
        :raises ValidationError: при неверном типе, клиенте, автомобиле или сроке
        """
        if orderType not in ORDER_TYPE_LABELS:
            raise ValidationError("Тип заказа: SERVICE, DIAGNOSTICS или BODY", "bad-type")
        car = Car.fromRow(self.db.execute("SELECT * FROM cars WHERE id = ?", (carId,)).fetchone())
        if car is None or car.clientId != int(clientId):
            raise ValidationError("Автомобиль не найден или принадлежит другому клиенту", "bad-car")
        if plannedEnd and plannedEnd < self.today():
            raise ValidationError("Срок готовности не может быть в прошлом", "bad-date")
        if not (complaint or "").strip() and orderType != "DIAGNOSTICS":
            raise ValidationError("Опишите жалобу клиента или причину обращения", "no-complaint")
        cur = self.db.execute(
            "INSERT INTO orders (created_at, client_id, car_id, admin_id, order_type, status, complaint,"
            " preliminary_diagnosis, mileage_in, planned_end) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (self.now(), clientId, carId, adminId, orderType, "REGISTERED", complaint.strip(),
             preliminaryDiagnosis.strip(), mileageIn, plannedEnd))
        orderId = cur.lastrowid
        number = f"ЗН-{self.clock().year}-{orderId:06d}"
        self.db.execute("UPDATE orders SET number = ? WHERE id = ?", (number, orderId))
        if mileageIn is not None and int(mileageIn) > car.mileage:
            self.db.execute("UPDATE cars SET mileage = ? WHERE id = ?", (int(mileageIn), carId))
        self.recordHistory(orderId, adminId, "ORDER_CREATED", None, number, True)
        self.db.commit()
        return self.getOrder(orderId)

    def getOrder(self, orderId: int) -> Order:
        """Возвращает заказ или бросает :class:`NotFoundError`."""
        order = Order.fromRow(self.db.execute("SELECT * FROM orders WHERE id = ?", (orderId,)).fetchone())
        if order is None:
            raise NotFoundError("Заказ-наряд не найден")
        return order

    def changeStatus(self, orderId: int, event: str, userId: Optional[int]) -> Order:
        """Меняет состояние заказа по событию из таблицы :class:`OrderTransitions`.

        При отмене возвращает зарезервированные запчасти на склад; при ``markReady`` и ``handOver``
        фиксирует даты готовности и передачи автомобиля.

        :raises ConflictError: если переход недопустим из текущего состояния
        """
        order = self.getOrder(orderId)
        target = OrderTransitions.target(order.status, event)
        if target is None:
            raise ConflictError(
                f"Переход «{event}» недопустим из состояния «{ORDER_STATUS_LABELS[order.status]}»", "bad-transition")
        if event == "agree" and order.totalCost <= 0:
            raise ConflictError("Нельзя согласовать заказ с пустой сметой", "empty-estimate")
        now = self.now()
        extra = ""
        if event == "markReady":
            extra = ", ready_at = ?"
        elif event == "handOver":
            extra = ", handed_at = ?"
        params = [target] + ([now] if extra else []) + [orderId]
        self.db.execute(f"UPDATE orders SET status = ?{extra} WHERE id = ?", params)
        if event == "cancel":
            self._restoreParts(orderId)
        self.recordHistory(orderId, userId, "STATUS", order.status, target, True)
        self.db.commit()
        return self.getOrder(orderId)

    def _restoreParts(self, orderId: int) -> None:
        """Возвращает на склад запчасти отменённого заказа."""
        for row in self.db.execute(
                "SELECT ref_id, quantity FROM order_items WHERE order_id = ? AND item_type = 'PART'", (orderId,)):
            self.db.execute("UPDATE spare_parts SET stock = stock + ? WHERE id = ?", (int(row["quantity"]), row["ref_id"]))

    def updateOrder(self, orderId: int, userId: int, plannedEnd: Optional[str] = None,
                    adminComment: Optional[str] = None, preliminaryDiagnosis: Optional[str] = None) -> Order:
        """Изменяет срок готовности, диагноз и внутренний комментарий; изменения пишутся в историю."""
        order = self.getOrder(orderId)
        if order.isFinal():
            raise ConflictError("Завершённый или отменённый заказ изменять нельзя", "order-final")
        if plannedEnd is not None and plannedEnd != order.plannedEnd:
            if plannedEnd < order.createdAt[:10]:
                raise ValidationError("Срок готовности раньше даты регистрации заказа", "bad-date")
            self.db.execute("UPDATE orders SET planned_end = ? WHERE id = ?", (plannedEnd, orderId))
            self.recordHistory(orderId, userId, "PLANNED_END", order.plannedEnd, plannedEnd, True)
        if adminComment is not None:
            self.db.execute("UPDATE orders SET admin_comment = ? WHERE id = ?", (adminComment, orderId))
        if preliminaryDiagnosis is not None and preliminaryDiagnosis != order.preliminaryDiagnosis:
            self.db.execute("UPDATE orders SET preliminary_diagnosis = ? WHERE id = ?", (preliminaryDiagnosis, orderId))
            self.recordHistory(orderId, userId, "DIAGNOSIS", order.preliminaryDiagnosis, preliminaryDiagnosis, False)
        self.db.commit()
        return self.getOrder(orderId)

    def listOrders(self, status: str = "", search: str = "", orderType: str = "", dateFrom: str = "",
                   dateTo: str = "", limit: int = 100, offset: int = 0) -> dict:
        """Возвращает страницу заказов с фильтрами и поиском.

        :param search: часть номера заказа, ФИО клиента, ГРЗ, VIN или телефона
        :return: словарь ``{"total": int, "items": [...]}``
        """
        where, params = ["1=1"], []
        if status:
            where.append("o.status = ?"); params.append(status)
        if orderType:
            where.append("o.order_type = ?"); params.append(orderType)
        if dateFrom:
            where.append("date(o.created_at) >= ?"); params.append(dateFrom)
        if dateTo:
            where.append("date(o.created_at) <= ?"); params.append(dateTo)
        if search:
            like = f"%{search.strip()}%"
            where.append("(o.number LIKE ? OR c.name LIKE ? OR c.phone LIKE ? OR a.license_plate LIKE ? OR a.vin LIKE ?)")
            params += [like] * 5
        base = (" FROM orders o JOIN clients c ON c.id = o.client_id JOIN cars a ON a.id = o.car_id WHERE "
                + " AND ".join(where))
        total = self.db.execute("SELECT COUNT(*)" + base, params).fetchone()[0]
        rows = self.db.execute(
            "SELECT o.*, c.name AS client_name, c.phone AS client_phone, a.brand, a.model, a.license_plate,"
            " (SELECT COUNT(*) FROM stages s WHERE s.order_id = o.id) AS stages_total,"
            " (SELECT COUNT(*) FROM stages s WHERE s.order_id = o.id AND s.status = 'DONE') AS stages_done"
            + base + " ORDER BY o.id DESC LIMIT ? OFFSET ?", params + [limit, offset]).fetchall()
        items = []
        for r in rows:
            order = Order.fromRow(r).toDict()
            order.update(clientName=r["client_name"], clientPhone=r["client_phone"],
                         carTitle=f'{r["brand"]} {r["model"]} ({r["license_plate"]})',
                         stagesTotal=r["stages_total"], stagesDone=r["stages_done"],
                         statusLabel=ORDER_STATUS_LABELS[r["status"]], typeLabel=ORDER_TYPE_LABELS[r["order_type"]])
            items.append(order)
        return {"total": total, "items": items}

    def getDetails(self, orderId: int) -> dict:
        """Полная карточка заказа: клиент, автомобиль, смета, этапы, документы, история."""
        order = self.getOrder(orderId)
        client = Client.fromRow(self.db.execute("SELECT * FROM clients WHERE id = ?", (order.clientId,)).fetchone())
        car = Car.fromRow(self.db.execute("SELECT * FROM cars WHERE id = ?", (order.carId,)).fetchone())
        items = [OrderItem.fromRow(r) for r in self.db.execute(
            "SELECT * FROM order_items WHERE order_id = ? ORDER BY id", (orderId,))]
        subtotal = sum(i.total for i in items)
        admin = self.db.execute("SELECT full_name FROM users WHERE id = ?", (order.adminId,)).fetchone()
        history = self.db.execute(
            "SELECT h.*, u.full_name AS user_name FROM order_history h LEFT JOIN users u ON u.id = h.user_id "
            "WHERE h.order_id = ? ORDER BY h.id DESC", (orderId,)).fetchall()
        return {
            "order": {**order.toDict(), "statusLabel": ORDER_STATUS_LABELS[order.status],
                      "typeLabel": ORDER_TYPE_LABELS[order.orderType], "adminName": admin["full_name"] if admin else ""},
            "client": client.toDict(), "car": car.toDict(),
            "items": [{**i.toDict(), "kind": i.kindLabel()} for i in items],
            "subtotal": round(subtotal, 2),
            "history": [{"changedAt": h["changed_at"], "userName": h["user_name"] or "система",
                         "changeType": h["change_type"], "oldValue": h["old_value"], "newValue": h["new_value"]}
                        for h in history],
        }
