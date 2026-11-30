"""Заказы, этапы, диаграмма Ганта, ссылки доступа, отчёты."""
import pytest
from datetime import datetime

from autoservice.services.base import ConflictError, ForbiddenError, NotFoundError, ValidationError
from autoservice.services.order_service import OrderTransitions


def prepared(s, order):
    s.estimate.addWork(order.id, 1, 1, 1)
    s.estimate.addWork(order.id, 3, 1, 1)  # 12 н-ч -> 2 дня
    s.orders.changeStatus(order.id, "agree", 1)
    return s.stages.planFromEstimate(order.id, 1, "2026-11-28", 1)


def test_order_number_and_validation(s):
    o = s.orders.createOrder(1, s.client.id, s.car.id, "DIAGNOSTICS", "")
    assert o.number == f"ЗН-2026-{o.id:06d}" and o.status == "REGISTERED"
    with pytest.raises(ValidationError):
        s.orders.createOrder(1, s.client.id, s.car.id, "SERVICE", "")  # нет жалобы
    with pytest.raises(ValidationError):
        s.orders.createOrder(1, s.client.id, 999, "SERVICE", "x")
    with pytest.raises(ValidationError):
        s.orders.createOrder(1, s.client.id, s.car.id, "SERVICE", "x", plannedEnd="2026-01-01")


def test_status_transitions_table():
    assert OrderTransitions.target("REGISTERED", "agree") == "AGREED"
    assert OrderTransitions.target("READY", "handOver") == "COMPLETED"
    assert OrderTransitions.target("COMPLETED", "cancel") is None


def test_cannot_agree_empty_estimate(s, order):
    with pytest.raises(ConflictError) as e:
        s.orders.changeStatus(order.id, "agree", 1)
    assert e.value.code == "empty-estimate"


def test_plan_from_estimate_skips_sunday_and_sequences(s, order):
    stages = prepared(s, order)
    assert [x.name for x in stages] == ["Замена масла", "Замена ГРМ"]
    assert stages[0].plannedStart == stages[0].plannedEnd == "2026-11-28"        # суббота
    assert stages[1].plannedStart == "2026-11-29" or stages[1].plannedStart == "2026-11-30"
    assert stages[1].plannedStart >= "2026-11-30"                               # воскресенье пропущено
    with pytest.raises(ConflictError):
        s.stages.planFromEstimate(order.id, 1, "2026-11-28")


def test_stage_lifecycle_and_auto_in_repair(s, order):
    st = prepared(s, order)[0]
    s.stages.startStage(st.id, s.mech1)
    assert s.orders.getOrder(order.id).status == "IN_REPAIR"
    with pytest.raises(ConflictError):
        s.stages.startStage(st.id, s.mech1)
    with pytest.raises(ValidationError):
        s.stages.sendToRework(st.id, " ", s.mech1)
    s.stages.sendToRework(st.id, "Течь после сборки", s.mech1)
    assert s.stages.getStage(st.id).status == "REWORK"
    s.stages.startStage(st.id, s.mech1)
    res = s.stages.completeStage(st.id, s.mech1)
    assert res["stage"]["status"] == "DONE" and res["allDone"] is False


def test_mechanic_sees_only_own_stages(s, order):
    st = prepared(s, order)[0]
    with pytest.raises(ForbiddenError):
        s.stages.startStage(st.id, s.mech2)
    assert s.stages.listForMechanic(2) == []
    assert len(s.stages.listForMechanic(1)) == 2


def test_stage_cannot_start_before_agreement(s, order):
    s.estimate.addWork(order.id, 1, 1, 1)
    st = s.stages.createStage(order.id, 1, "Работа", "2026-11-28", "2026-11-28", 1)
    with pytest.raises(ConflictError) as e:
        s.stages.startStage(st.id, s.mech1)
    assert e.value.code == "order-not-agreed"


def test_dates_validation(s, order):
    with pytest.raises(ValidationError):
        s.stages.createStage(order.id, 1, "X", "2026-12-05", "2026-12-01")


def test_gantt_overdue_and_client_view_hides_staff_data(s, order, clock):
    st = prepared(s, order)[0]
    s.stages.startStage(st.id, s.mech1)
    clock.t = datetime(2026, 12, 3, 12, 0)          # плановый срок прошёл, этап не завершён
    g = s.gantt.build(order.id)
    bar = g["stages"][0]
    assert bar["overdue"] and bar["visualState"] == "overdue" and bar["actualEnd"] == "2026-12-03"
    assert bar["mechanic"] == "Механик Один"
    gc = s.gantt.build(order.id, forClient=True)
    assert "mechanic" not in gc["stages"][0] and "А123ВС36" not in gc["car"]
    assert g["start"] <= "2026-11-27" and g["end"] >= "2026-12-04"


def test_completed_late_is_flagged(s, order, clock):
    st = prepared(s, order)[0]
    s.stages.startStage(st.id, s.mech1)
    clock.t = datetime(2026, 11, 30, 9, 0)
    s.stages.completeStage(st.id, s.mech1)
    assert s.stages.getStage(st.id).isOverdue("2026-11-30") is True
    assert any(r["stageId"] == st.id and r["delayDays"] == 2 for r in s.reports.overdueStages())


def test_access_link_lifecycle(s, order, clock):
    prepared(s, order)
    res = s.links.createLink(order.id, 1, 7)
    token = res["token"]
    assert len(token) >= 43 and token not in str(s.db.execute("SELECT * FROM access_links").fetchall()[0][2])
    assert s.links.buildClientView(token)["number"] == order.number
    link = s.links.listLinks(order.id)[0]
    s.links.revokeLink(link["id"], 1)
    with pytest.raises(NotFoundError) as e:
        s.links.resolveToken(token)
    assert e.value.code == "link-invalid"
    new = s.links.createLink(order.id, 1, 1)["token"]
    clock.t = datetime(2026, 12, 5)
    with pytest.raises(NotFoundError):
        s.links.resolveToken(new)                  # истёк срок
    with pytest.raises(NotFoundError):
        s.links.resolveToken("неизвестный")
    with pytest.raises(ValidationError):
        s.links.createLink(order.id, 1, 365)


def test_client_view_shows_only_allowed(s, order):
    st = prepared(s, order)[0]
    s.stages.startStage(st.id, s.mech1)
    s.stages.addComment(st.id, s.mech1, "Внутренняя заметка", False)
    s.stages.addComment(st.id, s.mech1, "Масло заменено", True)
    view = s.links.buildClientView(s.links.createLink(order.id, 1)["token"])
    assert [c["text"] for c in view["comments"]] == ["Масло заменено"]
    assert "Внутренняя заметка" not in str(view) and "Иванов" not in str(view)
    assert view["plateMasked"] == "А***С36" or view["plateMasked"].startswith("А***")


def test_cancel_restores_parts(s, order):
    s.estimate.addPart(order.id, 1, 2, 1)
    s.orders.changeStatus(order.id, "agree", 1)
    s.orders.changeStatus(order.id, "cancel", 1)
    assert s.db.execute("SELECT stock FROM spare_parts WHERE id=1").fetchone()[0] == 3
    with pytest.raises(ConflictError):
        s.orders.changeStatus(order.id, "agree", 1)


def test_order_list_filters(s, order):
    s.estimate.addWork(order.id, 1, 1, 1)
    assert s.orders.listOrders(search="А123ВС")["total"] == 1
    assert s.orders.listOrders(search="Петров")["total"] == 0
    assert s.orders.listOrders(status="REGISTERED")["total"] == 1
    assert s.orders.listOrders(orderType="BODY")["total"] == 0


def test_client_validation(s):
    with pytest.raises(ValidationError):
        s.clients.registerClient("И", "89001112233")
    with pytest.raises(ValidationError):
        s.clients.registerClient("Иван", "12345")
    with pytest.raises(ValidationError):
        s.clients.registerCar(s.client.id, "Lada", "Vesta", 2020, "К777КК36", "SHORTVIN", 0)
    with pytest.raises(ConflictError):
        s.clients.registerCar(s.client.id, "Lada", "Vesta", 2020, "А123ВС36", "XW7BF4FK50S000009", 0)
