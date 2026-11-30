"""Отчётность и показатели дашборда."""
from __future__ import annotations

from datetime import date, timedelta
from typing import List

from ..models import ORDER_STATUS_LABELS
from .base import BaseService


class ReportService(BaseService):
    """Сводные показатели для администратора."""

    def dashboard(self) -> dict:
        """KPI: заказы в работе, готовые к выдаче, выручка за месяц, записи на сегодня, просроченные этапы."""
        today = self.today()
        monthStart = today[:8] + "01"
        one = lambda sql, *p: self.db.execute(sql, p).fetchone()[0]
        statuses = {r["status"]: r["n"] for r in self.db.execute("SELECT status, COUNT(*) AS n FROM orders GROUP BY status")}
        return {
            "inRepair": one("SELECT COUNT(*) FROM orders WHERE status = 'IN_REPAIR'"),
            "ready": one("SELECT COUNT(*) FROM orders WHERE status = 'READY'"),
            "registered": one("SELECT COUNT(*) FROM orders WHERE status IN ('REGISTERED','AGREED')"),
            "revenueMonth": round(one("SELECT COALESCE(SUM(total_cost), 0) FROM orders WHERE status = 'COMPLETED' "
                                      "AND date(handed_at) >= ?", monthStart), 2),
            "bookingsToday": one("SELECT COUNT(*) FROM time_slots WHERE status = 'BOOKED' "
                                 "AND substr(slot_start,1,10) = ?", today),
            "overdueStages": sum(1 for r in self.overdueStages() if r["status"] != "DONE"),
            "statuses": [{"status": s, "label": ORDER_STATUS_LABELS[s], "count": statuses.get(s, 0)}
                         for s in ORDER_STATUS_LABELS],
            "revenueByDay": self.revenueByDay(14),
        }

    def revenueByDay(self, days: int = 14) -> List[dict]:
        """Выручка по дням передачи автомобилей за последние ``days`` дней."""
        end = date.fromisoformat(self.today())
        result = []
        for offset in range(days - 1, -1, -1):
            d = (end - timedelta(days=offset)).isoformat()
            value = self.db.execute("SELECT COALESCE(SUM(total_cost), 0) FROM orders WHERE status = 'COMPLETED' "
                                    "AND date(handed_at) = ?", (d,)).fetchone()[0]
            result.append({"date": d, "revenue": round(value, 2)})
        return result

    def overdueStages(self) -> List[dict]:
        """Просроченные этапы: незавершённые с истёкшим планом и завершённые позже плана."""
        today = self.today()
        rows = self.db.execute(
            "SELECT s.*, o.number, m.full_name AS mechanic_name FROM stages s JOIN orders o ON o.id = s.order_id "
            "LEFT JOIN mechanics m ON m.id = s.mechanic_id WHERE o.status NOT IN ('CANCELED') AND "
            "((s.status != 'DONE' AND s.planned_end < ?) OR (s.status = 'DONE' AND date(s.actual_end) > s.planned_end)) "
            "ORDER BY s.planned_end", (today,)).fetchall()
        return [{"stageId": r["id"], "orderId": r["order_id"], "orderNumber": r["number"], "name": r["name"],
                 "mechanic": r["mechanic_name"], "plannedEnd": r["planned_end"], "status": r["status"],
                 "actualEnd": r["actual_end"],
                 "delayDays": ((date.fromisoformat(today) if r["status"] != "DONE" else date.fromisoformat(r["actual_end"][:10]))
                               - date.fromisoformat(r["planned_end"])).days} for r in rows]

    def completedStages(self, dateFrom: str, dateTo: str) -> List[dict]:
        """Завершённые этапы за период."""
        rows = self.db.execute(
            "SELECT s.*, o.number, m.full_name AS mechanic_name FROM stages s JOIN orders o ON o.id = s.order_id "
            "LEFT JOIN mechanics m ON m.id = s.mechanic_id WHERE s.status = 'DONE' AND date(s.actual_end) BETWEEN ? AND ? "
            "ORDER BY s.actual_end DESC", (dateFrom, dateTo)).fetchall()
        return [{"orderNumber": r["number"], "name": r["name"], "mechanic": r["mechanic_name"],
                 "plannedEnd": r["planned_end"], "actualEnd": r["actual_end"][:10],
                 "deviationDays": (date.fromisoformat(r["actual_end"][:10]) - date.fromisoformat(r["planned_end"])).days}
                for r in rows]

    def mechanicLoad(self, dateFrom: str, dateTo: str) -> List[dict]:
        """Загрузка механиков: этапы в работе, нормо-часы запланированные и выполненные, просрочки."""
        today = self.today()
        result = []
        for m in self.db.execute("SELECT * FROM mechanics ORDER BY full_name").fetchall():
            q = lambda sql, *p: self.db.execute(sql, (m["id"],) + p).fetchone()[0]
            planned = q("SELECT COALESCE(SUM(norm_hours),0) FROM stages WHERE mechanic_id = ? AND planned_start <= ? "
                        "AND planned_end >= ?", dateTo, dateFrom)
            done = q("SELECT COALESCE(SUM(norm_hours),0) FROM stages WHERE mechanic_id = ? AND status = 'DONE' "
                     "AND date(actual_end) BETWEEN ? AND ?", dateFrom, dateTo)
            active = q("SELECT COUNT(*) FROM stages WHERE mechanic_id = ? AND status IN ('IN_PROGRESS','REWORK')")
            queue = q("SELECT COUNT(*) FROM stages WHERE mechanic_id = ? AND status = 'NOT_STARTED'")
            overdue = q("SELECT COUNT(*) FROM stages WHERE mechanic_id = ? AND status != 'DONE' AND planned_end < ?", today)
            result.append({"mechanicId": m["id"], "fullName": m["full_name"], "specialization": m["specialization"],
                           "plannedHours": round(planned, 1), "doneHours": round(done, 1), "inProgress": active,
                           "queued": queue, "overdue": overdue})
        return result

    def planVsFact(self, dateFrom: str, dateTo: str) -> dict:
        """Сопоставление плановых и фактических сроков: доля этапов в срок и среднее отклонение (дни)."""
        rows = self.completedStages(dateFrom, dateTo)
        if not rows:
            return {"completed": 0, "onTime": 0, "onTimePercent": 0.0, "avgDeviationDays": 0.0}
        onTime = sum(1 for r in rows if r["deviationDays"] <= 0)
        return {"completed": len(rows), "onTime": onTime, "onTimePercent": round(onTime * 100 / len(rows), 1),
                "avgDeviationDays": round(sum(r["deviationDays"] for r in rows) / len(rows), 2)}
