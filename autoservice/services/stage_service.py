"""Ремонтные этапы (производственные задания): планирование, выполнение механиками, комментарии."""
from __future__ import annotations

import math
from datetime import date, timedelta
from typing import List, Optional

from ..models import Mechanic, OrderItem, RepairStage, STAGE_STATUS_LABELS
from .base import BaseService, ConflictError, ForbiddenError, NotFoundError, ValidationError

WORK_DAY_HOURS = 8


class StageService(BaseService):
    """Назначение, перепланирование и фиксация выполнения ремонтных этапов."""

    def getStage(self, stageId: int) -> RepairStage:
        """Возвращает этап или бросает :class:`NotFoundError`."""
        stage = RepairStage.fromRow(self.db.execute("SELECT * FROM stages WHERE id = ?", (stageId,)).fetchone())
        if stage is None:
            raise NotFoundError("Этап не найден")
        return stage

    def createStage(self, orderId: int, userId: int, name: str, plannedStart: str, plannedEnd: str,
                    mechanicId: Optional[int] = None, normHours: float = 1.0, priority: int = 2) -> RepairStage:
        """Создаёт этап в конце последовательности работ заказа.

        :raises ValidationError: если дата окончания раньше даты начала, не задано название или приоритет вне 1–3
        """
        order = self.db.execute("SELECT status FROM orders WHERE id = ?", (orderId,)).fetchone()
        if order is None:
            raise NotFoundError("Заказ-наряд не найден")
        if order["status"] in ("COMPLETED", "CANCELED"):
            raise ConflictError("Нельзя менять этапы завершённого или отменённого заказа", "order-final")
        if not (name or "").strip():
            raise ValidationError("Укажите наименование этапа", "bad-name")
        if plannedEnd < plannedStart:
            raise ValidationError("Дата завершения не может быть раньше даты начала", "bad-dates")
        if int(priority) not in (1, 2, 3):
            raise ValidationError("Приоритет: 1 (высокий), 2 или 3", "bad-priority")
        if mechanicId is not None:
            self._requireMechanic(mechanicId)
        position = self.db.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM stages WHERE order_id = ?",
                                   (orderId,)).fetchone()[0]
        cur = self.db.execute(
            "INSERT INTO stages (order_id, position, name, mechanic_id, norm_hours, priority, planned_start, planned_end)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (orderId, position, name.strip(), mechanicId, float(normHours), int(priority), plannedStart, plannedEnd))
        self.recordHistory(orderId, userId, "STAGE_CREATED", None, name.strip(), False)
        self.db.commit()
        return self.getStage(cur.lastrowid)

    def planFromEstimate(self, orderId: int, userId: int, startDate: str, mechanicId: Optional[int] = None) -> List[RepairStage]:
        """Формирует последовательность этапов по работам сметы.

        Для каждой работы создаётся этап; длительность в днях = нормо-часы × количество / 8 (не менее одного дня),
        этапы идут последовательно, воскресенья пропускаются.

        :raises ConflictError: если у заказа уже есть этапы или в смете нет работ
        """
        if self.db.execute("SELECT 1 FROM stages WHERE order_id = ?", (orderId,)).fetchone():
            raise ConflictError("Этапы уже сформированы", "stages-exist")
        works = self.db.execute(
            "SELECT i.*, p.norm_hours FROM order_items i JOIN price_list p ON p.id = i.ref_id "
            "WHERE i.order_id = ? AND i.item_type = 'WORK' ORDER BY i.id", (orderId,)).fetchall()
        if not works:
            raise ConflictError("В смете нет работ — добавьте работы перед планированием", "no-works")
        cursor = date.fromisoformat(startDate)
        stages = []
        for row in works:
            hours = row["norm_hours"] * row["quantity"]
            days = max(1, math.ceil(hours / WORK_DAY_HOURS))
            while cursor.weekday() == 6:
                cursor += timedelta(days=1)
            end, left = cursor, days - 1
            while left > 0:
                end += timedelta(days=1)
                if end.weekday() != 6:
                    left -= 1
            stages.append(self.createStage(orderId, userId, row["name"], cursor.isoformat(), end.isoformat(),
                                           mechanicId, hours))
            cursor = end + timedelta(days=1)
        return stages

    def _requireMechanic(self, mechanicId: int) -> None:
        if self.db.execute("SELECT 1 FROM mechanics WHERE id = ?", (mechanicId,)).fetchone() is None:
            raise NotFoundError("Механик не найден")

    def assignMechanic(self, stageId: int, mechanicId: int, userId: int) -> RepairStage:
        """Назначает или меняет ответственного механика; изменение сохраняется в истории."""
        stage = self.getStage(stageId)
        self._requireMechanic(mechanicId)
        if stage.status == "DONE":
            raise ConflictError("Этап уже завершён", "stage-done")
        self.db.execute("UPDATE stages SET mechanic_id = ? WHERE id = ?", (mechanicId, stageId))
        old = self.db.execute("SELECT full_name FROM mechanics WHERE id = ?", (stage.mechanicId,)).fetchone()
        new = self.db.execute("SELECT full_name FROM mechanics WHERE id = ?", (mechanicId,)).fetchone()
        self.recordHistory(stage.orderId, userId, "STAGE_ASSIGNED", old["full_name"] if old else None,
                           f'{stage.name}: {new["full_name"]}', False)
        self.db.commit()
        return self.getStage(stageId)

    def reschedule(self, stageId: int, userId: int, plannedStart: str, plannedEnd: str,
                   priority: Optional[int] = None) -> RepairStage:
        """Изменяет плановые сроки и приоритет этапа."""
        stage = self.getStage(stageId)
        if plannedEnd < plannedStart:
            raise ValidationError("Дата завершения не может быть раньше даты начала", "bad-dates")
        if stage.status == "DONE":
            raise ConflictError("Этап уже завершён", "stage-done")
        priority = stage.priority if priority is None else int(priority)
        if priority not in (1, 2, 3):
            raise ValidationError("Приоритет: 1 (высокий), 2 или 3", "bad-priority")
        self.db.execute("UPDATE stages SET planned_start = ?, planned_end = ?, priority = ? WHERE id = ?",
                        (plannedStart, plannedEnd, priority, stageId))
        self.recordHistory(stage.orderId, userId, "STAGE_RESCHEDULED", f"{stage.plannedStart}…{stage.plannedEnd}",
                           f"{stage.name}: {plannedStart}…{plannedEnd}", True)
        self.db.commit()
        return self.getStage(stageId)

    def _checkAccess(self, stage: RepairStage, user) -> None:
        """Механик работает только с назначенными ему этапами; администратор — с любыми."""
        if user.role == "ADMIN":
            return
        mech = Mechanic.fromRow(self.db.execute("SELECT * FROM mechanics WHERE user_id = ?", (user.id,)).fetchone())
        if mech is None or stage.mechanicId != mech.id:
            raise ForbiddenError("Этап назначен другому механику")

    def startStage(self, stageId: int, user) -> RepairStage:
        """Фиксирует фактическое начало этапа (или возобновление после доработки).

        Если заказ был согласован, он автоматически переходит в состояние «В ремонте».

        :raises ConflictError: если этап уже выполняется или завершён, либо заказ не согласован
        """
        stage = self.getStage(stageId)
        self._checkAccess(stage, user)
        if stage.status not in ("NOT_STARTED", "REWORK"):
            raise ConflictError(f"Этап в состоянии «{STAGE_STATUS_LABELS[stage.status]}» нельзя начать", "bad-transition")
        orderStatus = self.db.execute("SELECT status FROM orders WHERE id = ?", (stage.orderId,)).fetchone()["status"]
        if orderStatus not in ("AGREED", "IN_REPAIR"):
            raise ConflictError("Работы можно начинать только по согласованному заказу", "order-not-agreed")
        self.db.execute("UPDATE stages SET status = 'IN_PROGRESS', actual_start = COALESCE(actual_start, ?),"
                        " actual_end = NULL WHERE id = ?", (self.now(), stageId))
        self.recordHistory(stage.orderId, user.id, "STAGE_STARTED", None, stage.name, True)
        if orderStatus == "AGREED":
            self.db.execute("UPDATE orders SET status = 'IN_REPAIR' WHERE id = ?", (stage.orderId,))
            self.recordHistory(stage.orderId, None, "STATUS", "AGREED", "IN_REPAIR", True)
        self.db.commit()
        return self.getStage(stageId)

    def completeStage(self, stageId: int, user) -> dict:
        """Фиксирует фактическое завершение этапа.

        :return: словарь с этапом и признаком ``allDone`` (все этапы заказа завершены; передача автомобиля
                 при этом не происходит автоматически — готовность фиксирует администратор)
        """
        stage = self.getStage(stageId)
        self._checkAccess(stage, user)
        if stage.status != "IN_PROGRESS":
            raise ConflictError("Завершить можно только выполняемый этап", "bad-transition")
        self.db.execute("UPDATE stages SET status = 'DONE', actual_end = ? WHERE id = ?", (self.now(), stageId))
        self.recordHistory(stage.orderId, user.id, "STAGE_DONE", None, stage.name, True)
        left = self.db.execute("SELECT COUNT(*) FROM stages WHERE order_id = ? AND status != 'DONE'",
                               (stage.orderId,)).fetchone()[0]
        self.db.commit()
        return {"stage": self.getStage(stageId).toDict(), "allDone": left == 0}

    def sendToRework(self, stageId: int, reason: str, user) -> RepairStage:
        """Переводит этап в состояние «Требует доработки» с обязательной причиной."""
        stage = self.getStage(stageId)
        self._checkAccess(stage, user)
        if not (reason or "").strip():
            raise ValidationError("Укажите причину доработки", "reason-required")
        if stage.status not in ("IN_PROGRESS", "DONE"):
            raise ConflictError("В доработку можно отправить выполняемый или завершённый этап", "bad-transition")
        self.db.execute("UPDATE stages SET status = 'REWORK', rework_reason = ?, actual_end = NULL WHERE id = ?",
                        (reason.strip(), stageId))
        self.recordHistory(stage.orderId, user.id, "STAGE_REWORK", stage.name, reason.strip(), True)
        self.db.commit()
        return self.getStage(stageId)

    def addComment(self, stageId: int, user, text: str, visibleToClient: bool = False) -> dict:
        """Добавляет комментарий к этапу; по умолчанию он внутренний."""
        stage = self.getStage(stageId)
        self._checkAccess(stage, user)
        text = (text or "").strip()
        if not text:
            raise ValidationError("Текст комментария пуст", "empty-comment")
        now = self.now()
        cur = self.db.execute(
            "INSERT INTO stage_comments (stage_id, author_id, created_at, text, visible_to_client) VALUES (?,?,?,?,?)",
            (stageId, user.id, now, text, int(visibleToClient)))
        self.recordHistory(stage.orderId, user.id, "COMMENT", stage.name, text, visibleToClient)
        self.db.commit()
        return {"id": cur.lastrowid, "stageId": stageId, "createdAt": now, "text": text,
                "visibleToClient": int(visibleToClient)}

    def listForOrder(self, orderId: int) -> List[dict]:
        """Этапы заказа в порядке выполнения с именем механика и комментариями."""
        rows = self.db.execute(
            "SELECT s.*, m.full_name AS mechanic_name FROM stages s LEFT JOIN mechanics m ON m.id = s.mechanic_id "
            "WHERE s.order_id = ? ORDER BY s.position", (orderId,)).fetchall()
        today = self.today()
        result = []
        for r in rows:
            stage = RepairStage.fromRow(r)
            data = stage.toDict()
            data.update(mechanicName=r["mechanic_name"], overdue=stage.isOverdue(today),
                        statusLabel=STAGE_STATUS_LABELS[stage.status],
                        comments=self._comments(stage.id))
            result.append(data)
        return result

    def _comments(self, stageId: int, onlyVisible: bool = False) -> List[dict]:
        sql = ("SELECT c.*, u.full_name FROM stage_comments c JOIN users u ON u.id = c.author_id WHERE c.stage_id = ? "
               + ("AND c.visible_to_client = 1 " if onlyVisible else "") + "ORDER BY c.id")
        return [{"id": c["id"], "createdAt": c["created_at"], "text": c["text"], "author": c["full_name"],
                 "visibleToClient": c["visible_to_client"]} for c in self.db.execute(sql, (stageId,))]

    def listForMechanic(self, mechanicId: int, status: str = "") -> List[dict]:
        """Задания механика с данными заказа и автомобиля; сначала высокий приоритет и ранний срок."""
        sql = ("SELECT s.*, o.number, o.status AS order_status, a.brand, a.model, a.license_plate FROM stages s "
               "JOIN orders o ON o.id = s.order_id JOIN cars a ON a.id = o.car_id WHERE s.mechanic_id = ? "
               "AND o.status NOT IN ('CANCELED') ")
        params: list = [mechanicId]
        if status:
            sql += "AND s.status = ? "; params.append(status)
        sql += "ORDER BY CASE s.status WHEN 'DONE' THEN 1 ELSE 0 END, s.priority, s.planned_end, s.id"
        today = self.today()
        result = []
        for r in self.db.execute(sql, params):
            stage = RepairStage.fromRow(r)
            data = stage.toDict()
            data.update(orderNumber=r["number"], orderStatus=r["order_status"],
                        carTitle=f'{r["brand"]} {r["model"]} ({r["license_plate"]})', overdue=stage.isOverdue(today),
                        statusLabel=STAGE_STATUS_LABELS[stage.status], comments=self._comments(stage.id))
            result.append(data)
        return result
