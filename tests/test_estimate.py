"""Автоматический расчёт стоимости ремонта (новая функция)."""
import pytest
from decimal import Decimal

from autoservice.models import WorkItem, PartItem
from autoservice.services.base import ConflictError, ValidationError
from autoservice.services.estimate_service import EstimateService


def test_item_total_is_price_times_quantity():
    item = WorkItem(1, 1, "WORK", 1, "Замена масла", 2, 1500.0)
    assert item.calculateTotal() == Decimal("3000.00")
    assert item.kindLabel() == "Работа" and PartItem(1, 1, "PART", 1, "x", 1, 1).kindLabel() == "Запчасть"


def test_calculate_total_with_discount():
    items = [WorkItem(1, 1, "WORK", 1, "a", 1, 1500.0), PartItem(2, 1, "PART", 1, "b", 3, 250.5)]
    assert EstimateService.calculateTotal(items, 0) == Decimal("2251.50")
    assert EstimateService.calculateTotal(items, 10) == Decimal("2026.35")


@pytest.mark.parametrize("bad", [-1, 101])
def test_discount_out_of_range(bad):
    with pytest.raises(ValidationError):
        EstimateService.calculateTotal([], bad)


def test_estimate_recalculates_on_every_change(s, order):
    s.estimate.addWork(order.id, 1, 1, 1)
    assert s.estimate.addWork(order.id, 2, 1, 1)["totalCost"] == 2500.0
    assert s.estimate.addPart(order.id, 2, 2, 1)["totalCost"] == 3001.0
    assert s.estimate.applyDiscount(order.id, 10, 1)["totalCost"] == 2700.9
    item = s.db.execute("SELECT id FROM order_items WHERE item_type='WORK' LIMIT 1").fetchone()[0]
    assert s.estimate.removeItem(item, 1)["totalCost"] == 1350.9


def test_part_reserves_stock_and_returns_it(s, order):
    s.estimate.addPart(order.id, 1, 2, 1)
    assert s.db.execute("SELECT stock FROM spare_parts WHERE id=1").fetchone()[0] == 1
    with pytest.raises(ConflictError):
        s.estimate.addPart(order.id, 1, 2, 1)  # осталась 1 шт.
    item = s.db.execute("SELECT id FROM order_items").fetchone()[0]
    s.estimate.removeItem(item, 1)
    assert s.db.execute("SELECT stock FROM spare_parts WHERE id=1").fetchone()[0] == 3


def test_price_change_is_logged(s, order):
    s.estimate.addWork(order.id, 1, 1, 1)
    item = s.db.execute("SELECT id FROM order_items").fetchone()[0]
    assert s.estimate.changeItemPrice(item, 1200, 1)["totalCost"] == 1200.0
    row = s.db.execute("SELECT old_value, new_value FROM order_history WHERE change_type='PRICE_CHANGED'").fetchone()
    assert "1500.00" in row["old_value"] and row["new_value"] == "1200.00"


def test_estimate_locked_after_ready(s, order):
    s.estimate.addWork(order.id, 1, 1, 1)
    s.orders.changeStatus(order.id, "agree", 1)
    s.stages.planFromEstimate(order.id, 1, "2026-11-29", 1)
    st = s.stages.getStage(1)
    s.stages.startStage(st.id, s.mech1); s.stages.completeStage(st.id, s.mech1)
    s.orders.changeStatus(order.id, "markReady", 1)
    with pytest.raises(ConflictError):
        s.estimate.addWork(order.id, 2, 1, 1)


def test_quantity_validation(s, order):
    for bad in (0, -2, "abc"):
        with pytest.raises(ValidationError):
            s.estimate.addWork(order.id, 1, bad, 1)
