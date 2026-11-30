"""Смета заказ-наряда: добавление работ и запчастей, автоматический расчёт стоимости."""
from __future__ import annotations

from decimal import Decimal
from typing import Iterable, List, Optional

from ..models import OrderItem, ServiceItem, SparePart, money
from .base import BaseService, ConflictError, NotFoundError, ValidationError

EDITABLE_STATUSES = ("REGISTERED", "AGREED", "IN_REPAIR")


class EstimateService(BaseService):
    """Формирование и пересчёт сметы (новая функция «Автоматический расчёт стоимости ремонта»)."""

    @staticmethod
    def calculateTotal(items: Iterable[OrderItem], discountPercent: float = 0.0) -> Decimal:
        """Считает итог сметы с учётом скидки.

        Итог = сумма позиций × (1 − скидка/100), округление до копеек.

        :param items: позиции сметы
        :param discountPercent: скидка в процентах, 0…100
        :raises ValidationError: если скидка вне диапазона
        """
        if not 0 <= float(discountPercent) <= 100:
            raise ValidationError("Скидка должна быть в диапазоне 0–100 %", "bad-discount")
        subtotal = sum((item.calculateTotal() for item in items), Decimal("0"))
        factor = (Decimal("100") - Decimal(str(discountPercent))) / Decimal("100")
        return money(subtotal * factor)

    def _loadEditableOrder(self, orderId: int):
        row = self.db.execute("SELECT * FROM orders WHERE id = ?", (orderId,)).fetchone()
        if row is None:
            raise NotFoundError("Заказ-наряд не найден")
        if row["status"] not in EDITABLE_STATUSES:
            raise ConflictError("Смету можно менять только до состояния «Готов к выдаче»", "estimate-locked")
        return row

    def _quantity(self, value) -> float:
        try:
            quantity = float(value)
        except (TypeError, ValueError):
            raise ValidationError("Количество должно быть числом", "bad-quantity")
        if quantity <= 0 or quantity > 1000:
            raise ValidationError("Количество должно быть больше нуля", "bad-quantity")
        return quantity

    def addWork(self, orderId: int, serviceId: int, quantity: float, userId: int) -> dict:
        """Добавляет работу из прайс-листа и пересчитывает смету.

        :return: словарь с созданной позицией и новым итогом
        """
        self._loadEditableOrder(orderId)
        service = ServiceItem.fromRow(self.db.execute("SELECT * FROM price_list WHERE id = ?", (serviceId,)).fetchone())
        if service is None:
            raise NotFoundError("Работа не найдена в прайс-листе")
        quantity = self._quantity(quantity)
        total = money(Decimal(str(service.price)) * Decimal(str(quantity)))
        self.db.execute(
            "INSERT INTO order_items (order_id, item_type, ref_id, name, quantity, unit_price, total)"
            " VALUES (?,?,?,?,?,?,?)", (orderId, "WORK", serviceId, service.name, quantity, service.price, float(total)))
        self.recordHistory(orderId, userId, "ITEM_ADDED", None, f"{service.name} × {quantity:g}", False)
        return self._finish(orderId)

    def addPart(self, orderId: int, partId: int, quantity: float, userId: int) -> dict:
        """Добавляет запчасть, резервируя остаток на складе, и пересчитывает смету.

        :raises ConflictError: если на складе недостаточно запчастей
        """
        self._loadEditableOrder(orderId)
        part = SparePart.fromRow(self.db.execute("SELECT * FROM spare_parts WHERE id = ?", (partId,)).fetchone())
        if part is None:
            raise NotFoundError("Запчасть не найдена")
        quantity = self._quantity(quantity)
        if quantity != int(quantity):
            raise ValidationError("Запчасти считаются целым количеством", "bad-quantity")
        if not part.isAvailable(quantity):
            raise ConflictError(f"На складе только {part.stock} шт. — «{part.name}»", "no-stock")
        total = money(Decimal(str(part.price)) * Decimal(str(quantity)))
        self.db.execute("UPDATE spare_parts SET stock = stock - ? WHERE id = ?", (int(quantity), partId))
        self.db.execute(
            "INSERT INTO order_items (order_id, item_type, ref_id, name, quantity, unit_price, total)"
            " VALUES (?,?,?,?,?,?,?)", (orderId, "PART", partId, part.name, quantity, part.price, float(total)))
        self.recordHistory(orderId, userId, "ITEM_ADDED", None, f"{part.name} × {int(quantity)}", False)
        return self._finish(orderId)

    def removeItem(self, itemId: int, userId: int) -> dict:
        """Удаляет позицию сметы (запчасть возвращается на склад) и пересчитывает итог."""
        row = self.db.execute("SELECT * FROM order_items WHERE id = ?", (itemId,)).fetchone()
        if row is None:
            raise NotFoundError("Позиция сметы не найдена")
        self._loadEditableOrder(row["order_id"])
        if row["item_type"] == "PART":
            self.db.execute("UPDATE spare_parts SET stock = stock + ? WHERE id = ?", (int(row["quantity"]), row["ref_id"]))
        self.db.execute("DELETE FROM order_items WHERE id = ?", (itemId,))
        self.recordHistory(row["order_id"], userId, "ITEM_REMOVED", row["name"], None, False)
        return self._finish(row["order_id"])

    def changeItemPrice(self, itemId: int, newPrice: float, userId: int) -> dict:
        """Изменяет цену позиции; прежняя и новая цена сохраняются в истории."""
        row = self.db.execute("SELECT * FROM order_items WHERE id = ?", (itemId,)).fetchone()
        if row is None:
            raise NotFoundError("Позиция сметы не найдена")
        self._loadEditableOrder(row["order_id"])
        try:
            price = float(newPrice)
        except (TypeError, ValueError):
            raise ValidationError("Цена должна быть числом", "bad-price")
        if price < 0:
            raise ValidationError("Цена не может быть отрицательной", "bad-price")
        total = money(Decimal(str(price)) * Decimal(str(row["quantity"])))
        self.db.execute("UPDATE order_items SET unit_price = ?, total = ? WHERE id = ?", (price, float(total), itemId))
        self.recordHistory(row["order_id"], userId, "PRICE_CHANGED", f'{row["name"]}: {row["unit_price"]:.2f}',
                           f"{price:.2f}", False)
        return self._finish(row["order_id"])

    def applyDiscount(self, orderId: int, percent: float, userId: int) -> dict:
        """Устанавливает скидку на заказ и пересчитывает итог."""
        order = self._loadEditableOrder(orderId)
        try:
            percent = float(percent)
        except (TypeError, ValueError):
            raise ValidationError("Скидка должна быть числом", "bad-discount")
        if not 0 <= percent <= 100:
            raise ValidationError("Скидка должна быть в диапазоне 0–100 %", "bad-discount")
        self.db.execute("UPDATE orders SET discount_percent = ? WHERE id = ?", (percent, orderId))
        self.recordHistory(orderId, userId, "DISCOUNT", f'{order["discount_percent"]:g} %', f"{percent:g} %", False)
        return self._finish(orderId)

    def recalculate(self, orderId: int) -> Decimal:
        """Пересчитывает итоговую стоимость заказа по позициям и скидке и сохраняет её.

        :return: новая итоговая стоимость
        """
        items = [OrderItem.fromRow(r) for r in self.db.execute("SELECT * FROM order_items WHERE order_id = ?", (orderId,))]
        discount = self.db.execute("SELECT discount_percent FROM orders WHERE id = ?", (orderId,)).fetchone()[0]
        total = self.calculateTotal(items, discount)
        self.db.execute("UPDATE orders SET total_cost = ? WHERE id = ?", (float(total), orderId))
        return total

    def _finish(self, orderId: int) -> dict:
        total = self.recalculate(orderId)
        self.db.commit()
        return {"orderId": orderId, "totalCost": float(total)}
