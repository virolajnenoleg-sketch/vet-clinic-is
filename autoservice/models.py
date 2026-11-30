"""Пакет entities: классы-сущности предметной области автосервиса.

Имена полей и методов следуют методическим указаниям (camelCase); в базе данных
используется snake_case, преобразование выполняет :meth:`Entity.fromRow`.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, fields, asdict
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Optional

TWO_PLACES = Decimal("0.01")

ORDER_STATUSES = ("REGISTERED", "AGREED", "IN_REPAIR", "READY", "COMPLETED", "CANCELED")
STAGE_STATUSES = ("NOT_STARTED", "IN_PROGRESS", "DONE", "REWORK")

ORDER_STATUS_LABELS = {
    "REGISTERED": "Зарегистрирован", "AGREED": "Согласован", "IN_REPAIR": "В ремонте",
    "READY": "Готов к выдаче", "COMPLETED": "Завершён", "CANCELED": "Отменён",
}
STAGE_STATUS_LABELS = {
    "NOT_STARTED": "Не начат", "IN_PROGRESS": "Выполняется", "DONE": "Завершён", "REWORK": "Требует доработки",
}
ORDER_TYPE_LABELS = {"SERVICE": "Плановый ремонт", "DIAGNOSTICS": "Диагностика", "BODY": "Кузовной ремонт"}


def snakeToCamel(name: str) -> str:
    """Преобразует ``snake_case`` в ``camelCase``."""
    head, *tail = name.split("_")
    return head + "".join(part.capitalize() for part in tail)


def money(value: Any) -> Decimal:
    """Округляет денежную сумму до копеек (математическое округление)."""
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


@dataclass
class Entity:
    """Базовый класс сущности: создание из строки БД и преобразование в словарь."""

    @classmethod
    def fromRow(cls, row: Any):
        """Создаёт сущность из строки результата SQL-запроса.

        :param row: строка ``sqlite3.Row`` или ``None``
        :return: экземпляр сущности либо ``None``, если строка пуста
        """
        if row is None:
            return None
        data = {snakeToCamel(key): row[key] for key in row.keys()}
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in names})

    def toDict(self) -> dict:
        """Возвращает словарь полей (для JSON-ответа API)."""
        return asdict(self)


@dataclass
class User(Entity):
    """Учётная запись сотрудника (администратор или механик)."""
    id: int
    login: str
    passwordHash: str
    role: str
    fullName: str
    isActive: int = 1

    def toDict(self) -> dict:
        """Словарь без хеша пароля."""
        data = asdict(self)
        data.pop("passwordHash", None)
        return data


@dataclass
class Mechanic(Entity):
    """Сотрудник-механик: специализация и связь с учётной записью."""
    id: int
    userId: int
    fullName: str
    specialization: str
    phone: Optional[str] = None


@dataclass
class Client(Entity):
    """Клиент автосервиса: физическое лицо или организация."""
    id: int
    name: str
    clientType: str
    phone: str
    email: Optional[str] = None
    address: Optional[str] = None


@dataclass
class Car(Entity):
    """Автомобиль клиента."""
    id: int
    clientId: int
    brand: str
    model: str
    year: int
    licensePlate: str
    vin: str
    mileage: int = 0

    def title(self) -> str:
        """Краткое название автомобиля, например «Toyota Camry (А123ВС36)»."""
        return f"{self.brand} {self.model} ({self.licensePlate})"


@dataclass
class ServiceItem(Entity):
    """Работа (услуга) из прайс-листа."""
    id: int
    code: str
    name: str
    category: str
    price: float
    normHours: float


@dataclass
class SparePart(Entity):
    """Запасная часть на складе."""
    id: int
    article: str
    name: str
    price: float
    stock: int
    brand: Optional[str] = None

    def isAvailable(self, quantity: float) -> bool:
        """Проверяет, хватает ли остатка на складе для заданного количества."""
        return self.stock >= quantity


@dataclass
class OrderItem(Entity, ABC):
    """Абстрактная позиция сметы заказ-наряда (работа или запчасть)."""
    id: int
    orderId: int
    itemType: str
    refId: int
    name: str
    quantity: float
    unitPrice: float
    total: float = 0.0

    @abstractmethod
    def kindLabel(self) -> str:
        """Возвращает человекочитаемый тип позиции."""

    def calculateTotal(self) -> Decimal:
        """Считает стоимость позиции: цена за единицу × количество.

        :return: сумма, округлённая до копеек
        """
        return money(Decimal(str(self.unitPrice)) * Decimal(str(self.quantity)))

    @classmethod
    def fromRow(cls, row: Any):
        """Фабрика: по ``item_type`` создаёт :class:`WorkItem` или :class:`PartItem`."""
        if row is None:
            return None
        target = WorkItem if row["item_type"] == "WORK" else PartItem
        data = {snakeToCamel(k): row[k] for k in row.keys()}
        names = {f.name for f in fields(target)}
        return target(**{k: v for k, v in data.items() if k in names})


@dataclass
class WorkItem(OrderItem):
    """Позиция сметы — работа из прайс-листа."""

    def kindLabel(self) -> str:
        return "Работа"


@dataclass
class PartItem(OrderItem):
    """Позиция сметы — запасная часть."""

    def kindLabel(self) -> str:
        return "Запчасть"


@dataclass
class Order(Entity):
    """Заказ-наряд на ремонт автомобиля."""
    id: int
    number: str
    createdAt: str
    clientId: int
    carId: int
    adminId: int
    orderType: str
    status: str
    complaint: Optional[str] = None
    preliminaryDiagnosis: Optional[str] = None
    mileageIn: Optional[int] = None
    discountPercent: float = 0.0
    totalCost: float = 0.0
    plannedEnd: Optional[str] = None
    readyAt: Optional[str] = None
    handedAt: Optional[str] = None
    adminComment: Optional[str] = None

    def isFinal(self) -> bool:
        """Возвращает ``True``, если заказ завершён или отменён."""
        return self.status in ("COMPLETED", "CANCELED")


@dataclass
class RepairStage(Entity):
    """Ремонтный этап (производственное задание механика)."""
    id: int
    orderId: int
    position: int
    name: str
    normHours: float
    priority: int
    status: str
    plannedStart: str
    plannedEnd: str
    mechanicId: Optional[int] = None
    actualStart: Optional[str] = None
    actualEnd: Optional[str] = None
    reworkReason: Optional[str] = None

    def isOverdue(self, today: str) -> bool:
        """Проверяет просрочку этапа.

        Незавершённый этап просрочен, если плановая дата окончания раньше ``today``;
        завершённый — если фактическая дата завершения позже плановой.

        :param today: текущая дата в формате ``YYYY-MM-DD``
        """
        if self.status == "DONE":
            return bool(self.actualEnd) and self.actualEnd[:10] > self.plannedEnd
        return self.plannedEnd < today


@dataclass
class StageComment(Entity):
    """Комментарий механика к этапу."""
    id: int
    stageId: int
    authorId: int
    createdAt: str
    text: str
    visibleToClient: int = 0


@dataclass
class Document(Entity):
    """Метаданные документа, прикреплённого к заказу."""
    id: int
    title: str
    docType: str
    fileName: str
    storedName: str
    uploadedAt: str
    uploadedBy: int
    orderId: Optional[int] = None
    carId: Optional[int] = None
    stageId: Optional[int] = None
    visibleToClient: int = 0


@dataclass
class HistoryRecord(Entity):
    """Запись истории изменений заказа."""
    id: int
    orderId: int
    changedAt: str
    changeType: str
    userId: Optional[int] = None
    oldValue: Optional[str] = None
    newValue: Optional[str] = None
    visibleToClient: int = 0


@dataclass
class AccessLink(Entity):
    """Индивидуальная ссылка клиента на страницу заказа (хранится только хеш токена)."""
    id: int
    orderId: int
    tokenHash: str
    createdAt: str
    createdBy: int
    expiresAt: str
    revoked: int = 0
    revokedAt: Optional[str] = None

    def isActive(self, now: str) -> bool:
        """Ссылка действительна, если не отозвана и срок не истёк."""
        return not self.revoked and self.expiresAt > now


@dataclass
class TimeSlot(Entity):
    """Временной слот онлайн-записи на конкретный пост."""
    id: int
    slotStart: str
    durationMin: int
    postNo: int
    status: str
    bookingId: Optional[int] = None


@dataclass
class Booking(Entity):
    """Предварительная заявка клиента (онлайн-запись)."""
    id: int
    clientName: str
    phone: str
    carInfo: str
    serviceType: str
    createdAt: str
    status: str
    cancelToken: str
    comment: Optional[str] = None
