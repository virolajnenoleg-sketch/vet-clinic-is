"""Данные диаграммы Ганта по ремонтным этапам заказа."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from ..models import RepairStage, STAGE_STATUS_LABELS
from .base import BaseService, NotFoundError


class GanttService(BaseService):
    """Формирует модель для отрисовки диаграммы Ганта; отдельной таблицы для неё нет."""

    def build(self, orderId: int, forClient: bool = False) -> dict:
        """Строит модель диаграммы по этапам заказа.

        Для каждого этапа возвращаются плановый интервал, фактический интервал (для выполняемого этапа —
        от даты начала до сегодняшней даты), состояние и признак просрочки. Клиентская модель не содержит
        фамилий механиков и причин доработки.

        :param orderId: идентификатор заказа
        :param forClient: ``True`` для публичной страницы
        :return: словарь ``{"car", "start", "end", "today", "stages": [...]}``; ``stages`` пуст, если этапов нет
        """
        order = self.db.execute(
            "SELECT o.id, a.brand, a.model, a.license_plate FROM orders o JOIN cars a ON a.id = o.car_id "
            "WHERE o.id = ?", (orderId,)).fetchone()
        if order is None:
            raise NotFoundError("Заказ-наряд не найден")
        today = self.today()
        rows = self.db.execute(
            "SELECT s.*, m.full_name AS mechanic_name FROM stages s LEFT JOIN mechanics m ON m.id = s.mechanic_id "
            "WHERE s.order_id = ? ORDER BY s.position", (orderId,)).fetchall()
        bars, dates = [], [today]
        for r in rows:
            stage = RepairStage.fromRow(r)
            actualFrom = stage.actualStart[:10] if stage.actualStart else None
            if stage.actualEnd:
                actualTo = stage.actualEnd[:10]
            elif stage.status in ("IN_PROGRESS", "REWORK") and actualFrom:
                actualTo = max(today, actualFrom)
            else:
                actualTo = None
            overdue = stage.isOverdue(today)
            bar = {"id": stage.id, "position": stage.position, "name": stage.name, "status": stage.status,
                   "statusLabel": STAGE_STATUS_LABELS[stage.status], "plannedStart": stage.plannedStart,
                   "plannedEnd": stage.plannedEnd, "actualStart": actualFrom, "actualEnd": actualTo,
                   "overdue": overdue, "visualState": "overdue" if overdue else stage.status.lower()}
            if not forClient:
                bar.update(mechanic=r["mechanic_name"], reworkReason=stage.reworkReason)
            bars.append(bar)
            dates += [stage.plannedStart, stage.plannedEnd] + [d for d in (actualFrom, actualTo) if d]
        start, end = (min(dates), max(dates)) if rows else (today, today)
        start = (date.fromisoformat(start) - timedelta(days=1)).isoformat()
        end = (date.fromisoformat(end) + timedelta(days=1)).isoformat()
        return {"car": f'{order["brand"]} {order["model"]}' + ("" if forClient else f' ({order["license_plate"]})'),
                "start": start, "end": end, "today": today, "stages": bars}
