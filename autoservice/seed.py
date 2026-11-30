"""Наполнение базы демонстрационными данными, близкими к реальному автосервису.

Все объекты создаются теми же сервисами, что и в работе системы, поэтому данные согласованы
(номера, история, остатки на складе, смета). Время имитируется «часами», которые двигаются
по ходу выполнения заказов в прошлом.
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta

from .db import initSchema
from .models import Mechanic, User
from .services.access_link_service import AccessLinkService, hashToken
from .services.auth_service import AuthService
from .services.booking_service import BookingService, SERVICE_TYPES
from .services.client_service import ClientService
from .services.document_service import DocumentService
from .services.estimate_service import EstimateService
from .services.order_service import OrderService
from .services.stage_service import StageService

DEMO_TOKENS = {"inRepair": "demo-camry-v-remonte-2026", "ready": "demo-gotov-k-vydache-2026",
               "completed": "demo-zavershen-2026", "expired": "demo-istekshaya-ssylka", "revoked": "demo-otozvannaya-ssylka"}

MECHANICS = [
    ("sidorov", "Сидоров Андрей Петрович", "Двигатель и трансмиссия", "+7(910)200-11-01"),
    ("kuznetsov", "Кузнецов Виктор Сергеевич", "Ходовая часть и рулевое управление", "+7(910)200-11-02"),
    ("mikhailov", "Михайлов Станислав Игоревич", "Электрика и диагностика", "+7(910)200-11-03"),
    ("fedorov", "Фёдоров Дмитрий Олегович", "Тормозная система", "+7(910)200-11-04"),
    ("orlov", "Орлов Максим Владимирович", "Кузовной ремонт и покраска", "+7(910)200-11-05"),
    ("volkov", "Волков Илья Николаевич", "Техобслуживание и шиномонтаж", "+7(910)200-11-06"),
]

PRICE_LIST = [
    ("ТО-01", "Замена моторного масла и масляного фильтра", "Техобслуживание", 1200, 0.6),
    ("ТО-02", "Замена воздушного фильтра", "Техобслуживание", 400, 0.3),
    ("ТО-03", "Замена салонного фильтра", "Техобслуживание", 400, 0.3),
    ("ТО-04", "Замена топливного фильтра", "Техобслуживание", 900, 0.6),
    ("ТО-05", "Замена свечей зажигания (комплект)", "Техобслуживание", 1000, 0.7),
    ("ТО-06", "Замена охлаждающей жидкости", "Техобслуживание", 1800, 1.2),
    ("ДВ-01", "Замена ремня ГРМ с роликами", "Двигатель", 7500, 4.0),
    ("ДВ-02", "Замена прокладки клапанной крышки", "Двигатель", 3500, 2.0),
    ("ДВ-03", "Замена помпы системы охлаждения", "Двигатель", 4200, 2.5),
    ("ДВ-04", "Капитальный ремонт двигателя (снятие, разборка, сборка)", "Двигатель", 48000, 24.0),
    ("ТР-01", "Замена масла в АКПП", "Трансмиссия", 3500, 1.5),
    ("ТР-02", "Замена сцепления в сборе", "Трансмиссия", 9500, 6.0),
    ("ХЧ-01", "Замена передних амортизаторов (пара)", "Ходовая часть", 4800, 3.0),
    ("ХЧ-02", "Замена задних амортизаторов (пара)", "Ходовая часть", 3600, 2.2),
    ("ХЧ-03", "Замена ступичного подшипника", "Ходовая часть", 3200, 2.0),
    ("ХЧ-04", "Замена шаровой опоры", "Ходовая часть", 1800, 1.2),
    ("ХЧ-05", "Замена рулевой рейки", "Ходовая часть", 11000, 7.0),
    ("ХЧ-06", "Развал-схождение (2 оси)", "Ходовая часть", 3000, 1.0),
    ("ТМ-01", "Замена передних тормозных колодок", "Тормозная система", 1800, 1.0),
    ("ТМ-02", "Замена задних тормозных колодок", "Тормозная система", 1800, 1.0),
    ("ТМ-03", "Замена тормозных дисков (пара)", "Тормозная система", 3200, 2.0),
    ("ТМ-04", "Замена тормозной жидкости", "Тормозная система", 1500, 0.8),
    ("ДИ-01", "Компьютерная диагностика двигателя", "Диагностика", 1500, 0.8),
    ("ДИ-02", "Диагностика ходовой части", "Диагностика", 1000, 0.7),
    ("ДИ-03", "Диагностика перед покупкой (комплексная)", "Диагностика", 4500, 2.5),
    ("ЭЛ-01", "Замена аккумулятора", "Электрика", 500, 0.3),
    ("ЭЛ-02", "Замена генератора", "Электрика", 3800, 2.5),
    ("ЭЛ-03", "Замена стартера", "Электрика", 3600, 2.3),
    ("КУ-01", "Рихтовка и покраска элемента кузова", "Кузовной ремонт", 12000, 10.0),
    ("КУ-02", "Полировка кузова", "Кузовной ремонт", 7000, 5.0),
    ("КУ-03", "Замена лобового стекла", "Кузовной ремонт", 4500, 3.0),
    ("ШМ-01", "Шиномонтаж (комплект 4 колеса)", "Шиномонтаж", 2400, 1.2),
    ("ШМ-02", "Балансировка колёс (4 шт.)", "Шиномонтаж", 1600, 0.8),
    ("КЛ-01", "Заправка и диагностика кондиционера", "Климат", 3200, 1.5),
]

SPARE_PARTS = [
    ("OC-90915", "Фильтр масляный", "Toyota", 650, 40), ("OC-1041", "Фильтр масляный", "Mann", 520, 35),
    ("AF-2208", "Фильтр воздушный", "Bosch", 780, 30), ("CF-1130", "Фильтр салонный угольный", "Mann", 900, 28),
    ("FF-5012", "Фильтр топливный", "Filtron", 1100, 18), ("OIL-5W30-4", "Масло моторное 5W-30, 4 л", "Castrol", 3600, 45),
    ("OIL-5W40-4", "Масло моторное 5W-40, 4 л", "Lukoil", 2800, 40), ("ATF-WS", "Масло трансмиссионное ATF WS, 1 л", "Toyota", 1250, 24),
    ("SP-IR-4", "Свеча зажигания иридиевая", "NGK", 820, 60), ("TB-KIT-01", "Комплект ГРМ (ремень + ролики)", "Gates", 8900, 6),
    ("WP-2204", "Помпа охлаждающей жидкости", "Aisin", 4300, 5), ("CL-ANT-5", "Антифриз G12 красный, 5 л", "Sintec", 1100, 30),
    ("BP-F-1201", "Колодки тормозные передние", "Brembo", 3400, 14), ("BP-R-1202", "Колодки тормозные задние", "Brembo", 2600, 12),
    ("BD-F-3301", "Диск тормозной передний (шт.)", "TRW", 3900, 10), ("BF-DOT4", "Тормозная жидкость DOT 4, 1 л", "Lukoil", 450, 33),
    ("SH-F-7701", "Амортизатор передний (шт.)", "KYB", 5200, 8), ("SH-R-7702", "Амортизатор задний (шт.)", "KYB", 3900, 8),
    ("HB-4410", "Подшипник ступицы передний", "SKF", 3100, 9), ("BJ-1520", "Опора шаровая", "Lemforder", 1950, 14),
    ("SR-9001", "Рейка рулевая (восстановленная)", "Maxgear", 21000, 2), ("CK-6001", "Комплект сцепления", "Sachs", 12800, 3),
    ("BAT-60", "Аккумулятор 60 А·ч", "Bosch", 7400, 7), ("BAT-75", "Аккумулятор 75 А·ч", "Varta", 9300, 4),
    ("ALT-3201", "Генератор (восстановленный)", "Bosch", 14800, 2), ("ST-3305", "Стартер", "Valeo", 11200, 2),
    ("GL-W-8801", "Стекло лобовое", "Pilkington", 14500, 2), ("LK-PN-01", "Лакокрасочные материалы (на элемент)", "Sikkens", 4200, 20),
    ("GKT-VC-5", "Прокладка клапанной крышки", "Victor Reinz", 1250, 11), ("TYR-VLV", "Вентиль бескамерный", "Tip-Top", 90, 200),
    ("WB-WGT", "Грузики балансировочные (комплект)", "Hofmann", 300, 100), ("AC-R134", "Хладагент R134a, 0,5 кг", "Dupont", 1100, 15),
    ("WP-BELT-6", "Ремень приводной поликлиновой", "Gates", 1450, 12), ("WIP-24", "Щётки стеклоочистителя (пара)", "Bosch", 1200, 20),
]

SURNAMES = ["Иванов", "Петров", "Сидоров", "Смирнов", "Кузнецов", "Попов", "Васильев", "Соколов", "Михайлов", "Новиков",
            "Фёдоров", "Морозов", "Волков", "Алексеев", "Лебедев", "Семёнов", "Егоров", "Павлов", "Козлов", "Степанов",
            "Николаев", "Орлов", "Андреев", "Макаров", "Никитин", "Захаров"]
NAMES_M = ["Александр", "Дмитрий", "Сергей", "Андрей", "Алексей", "Михаил", "Иван", "Евгений", "Николай", "Артём"]
PATR_M = ["Александрович", "Дмитриевич", "Сергеевич", "Андреевич", "Алексеевич", "Михайлович", "Иванович", "Евгеньевич"]
NAMES_F = ["Анна", "Ольга", "Елена", "Наталья", "Мария", "Татьяна", "Ирина", "Светлана"]
PATR_F = ["Александровна", "Дмитриевна", "Сергеевна", "Андреевна", "Алексеевна", "Михайловна", "Ивановна"]
COMPANIES = ["ООО «Воронежстройсервис»", "ООО «АгроТранс36»", "ИП Рябов Е. Н.", "ООО «Центр-Логистик»"]
CARS = [("Toyota", "Camry", 2018), ("Kia", "Rio", 2019), ("Hyundai", "Solaris", 2017), ("Lada", "Vesta", 2020),
        ("Ford", "Focus", 2014), ("Skoda", "Octavia", 2016), ("Volkswagen", "Polo", 2018), ("Renault", "Duster", 2015),
        ("Nissan", "Qashqai", 2016), ("Mazda", "6", 2017), ("Lada", "Granta", 2021), ("Geely", "Coolray", 2022),
        ("Haval", "Jolion", 2023), ("Chery", "Tiggo 7 Pro", 2022), ("Hyundai", "Creta", 2019), ("Kia", "Sportage", 2018),
        ("Toyota", "RAV4", 2020), ("BMW", "320i", 2015), ("Mercedes-Benz", "E200", 2016), ("Lada", "Niva Travel", 2021),
        ("ГАЗ", "Газель Next", 2020), ("Toyota", "Corolla", 2013), ("Skoda", "Rapid", 2019), ("Volkswagen", "Tiguan", 2017)]
COMPLAINTS = [
    ("SERVICE", "Плановое ТО, замена масла и фильтров"), ("SERVICE", "Стук в передней подвеске на неровностях"),
    ("SERVICE", "Скрип при торможении, увеличился тормозной путь"), ("DIAGNOSTICS", "Горит индикатор Check Engine"),
    ("SERVICE", "Вибрация руля на скорости 90–100 км/ч"), ("SERVICE", "Течь масла из-под клапанной крышки"),
    ("BODY", "Вмятина и царапины на левой двери после парковки"), ("DIAGNOSTICS", "Диагностика перед покупкой автомобиля"),
    ("SERVICE", "Двигатель плохо заводится в мороз"), ("SERVICE", "Пробуксовка сцепления при разгоне"),
    ("SERVICE", "Замена ремня ГРМ по пробегу"), ("BODY", "Скол на лобовом стекле, трещина растёт"),
    ("SERVICE", "Не работает кондиционер"), ("SERVICE", "Перегрев двигателя в пробках")]
WORK_SETS = {  # типовые наборы работ (коды прайса) и запчастей (артикулы)
    "oil": (["ТО-01", "ТО-02", "ТО-03"], [("OIL-5W30-4", 1), ("OC-90915", 1), ("AF-2208", 1), ("CF-1130", 1)]),
    "susp": (["ДИ-02", "ХЧ-01", "ХЧ-06"], [("SH-F-7701", 2)]),
    "brake": (["ТМ-01", "ТМ-03", "ТМ-04"], [("BP-F-1201", 1), ("BD-F-3301", 2), ("BF-DOT4", 1)]),
    "diag": (["ДИ-01"], []),
    "wheel": (["ХЧ-03", "ХЧ-06"], [("HB-4410", 1)]),
    "gasket": (["ДВ-02", "ТО-01"], [("GKT-VC-5", 1), ("OIL-5W40-4", 1), ("OC-1041", 1)]),
    "body": (["КУ-01", "КУ-02"], [("LK-PN-01", 1)]),
    "buy": (["ДИ-03"], []),
    "clutch": (["ТР-02", "ДИ-01"], [("CK-6001", 1)]),
    "timing": (["ДВ-01", "ДВ-03", "ТО-06"], [("TB-KIT-01", 1), ("WP-2204", 1), ("CL-ANT-5", 1)]),
    "glass": (["КУ-03"], [("GL-W-8801", 1)]),
    "climate": (["КЛ-01"], [("AC-R134", 1)]),
    "cooling": (["ДИ-01", "ДВ-03", "ТО-06"], [("WP-2204", 1), ("CL-ANT-5", 1)]),
}
SET_BY_COMPLAINT = ["oil", "susp", "brake", "diag", "wheel", "gasket", "body", "buy", "diag", "clutch", "timing", "glass", "climate", "cooling"]
VIN_ALPHABET = "ABCDEFGHJKLMNPRSTUVWXYZ0123456789"
PLATE_LETTERS = "АВЕКМНОРСТУХ"


class FakeClock:
    """Управляемые часы для имитации хода времени при наполнении базы."""

    def __init__(self, start: datetime):
        self.t = start

    def __call__(self) -> datetime:
        return self.t


def seedDemo(db, uploadDir: str, today: datetime = None, rng_seed: int = 36) -> dict:
    """Создаёт справочники, сотрудников, клиентов, заказы с этапами, записи на сервис и демо-ссылки.

    :param db: соединение SQLite с созданной схемой
    :param uploadDir: каталог для файлов документов
    :param today: «текущий момент» (по умолчанию — сейчас)
    :return: сводка созданных объектов
    """
    rng = random.Random(rng_seed)
    realNow = (today or datetime.now()).replace(microsecond=0)
    clock = FakeClock(realNow)
    initSchema(db)
    auth, clients = AuthService(db, clock), ClientService(db, clock)
    orders, estimate, stages = OrderService(db, clock), EstimateService(db, clock), StageService(db, clock)
    links, booking = AccessLinkService(db, clock), BookingService(db, clock)
    docs = DocumentService(db, clock, uploadDir)

    def addUser(login, password, role, fullName):
        return db.execute("INSERT INTO users (login, password_hash, role, full_name) VALUES (?,?,?,?)",
                          (login, auth.hashPassword(password), role, fullName)).lastrowid

    admins = [addUser("admin", "admin123", "ADMIN", "Морозова Елена Викторовна"),
              addUser("reception", "reception123", "ADMIN", "Лебедев Артём Игоревич")]
    mechIds = []
    for login, name, spec, phone in MECHANICS:
        uid = addUser(login, "mech123", "MECHANIC", name)
        mechIds.append(db.execute("INSERT INTO mechanics (user_id, full_name, specialization, phone) VALUES (?,?,?,?)",
                                  (uid, name, spec, phone)).lastrowid)
    db.executemany("INSERT INTO price_list (code, name, category, price, norm_hours) VALUES (?,?,?,?,?)", PRICE_LIST)
    db.executemany("INSERT INTO spare_parts (article, name, brand, price, stock) VALUES (?,?,?,?,?)", SPARE_PARTS)
    db.commit()
    serviceId = {r["code"]: r["id"] for r in db.execute("SELECT id, code FROM price_list")}
    partId = {r["article"]: r["id"] for r in db.execute("SELECT id, article FROM spare_parts")}

    # --- клиенты и автомобили
    clientRows, usedPlates, usedVins = [], set(), set()
    for i in range(30):
        if i < len(COMPANIES):
            name, ctype = COMPANIES[i], "COMPANY"
        elif rng.random() < 0.35:
            name, ctype = f"{rng.choice(SURNAMES)}а {rng.choice(NAMES_F)} {rng.choice(PATR_F)}", "PERSON"
        else:
            name, ctype = f"{rng.choice(SURNAMES)} {rng.choice(NAMES_M)} {rng.choice(PATR_M)}", "PERSON"
        phone = f"+7(9{rng.randint(10, 99)}){rng.randint(100, 999)}-{rng.randint(10, 99)}-{rng.randint(10, 99)}"
        client = clients.registerClient(name, phone, ctype, f"client{i + 1}@mail.ru" if rng.random() < .6 else None,
                                        "г. Воронеж" if rng.random() < .7 else None)
        for _ in range(1 if rng.random() < 0.7 else 2):
            brand, model, year = rng.choice(CARS)
            while True:
                plate = (f"{rng.choice(PLATE_LETTERS)}{rng.randint(100, 999)}{rng.choice(PLATE_LETTERS)}"
                         f"{rng.choice(PLATE_LETTERS)}{rng.choice(['36', '136'])}")
                vin = "".join(rng.choice(VIN_ALPHABET) for _ in range(17))
                if plate not in usedPlates and vin not in usedVins:
                    break
            usedPlates.add(plate); usedVins.add(vin)
            car = clients.registerCar(client.id, brand, model, year + rng.choice([0, 0, 1]), plate, vin,
                                      rng.randint(30, 220) * 1000)
            clientRows.append((client, car))

    # --- заказы по сценариям (первым создаются самые старые)
    scenarios = (["COMPLETED"] * 15 + ["CANCELED"] * 2 + ["READY"] * 3 + ["IN_REPAIR"] * 8 + ["AGREED"] * 3 + ["REGISTERED"] * 3)
    ageDays = {"COMPLETED": (4, 34), "CANCELED": (3, 15), "READY": (2, 5), "IN_REPAIR": (1, 7), "AGREED": (0, 1), "REGISTERED": (0, 1)}
    plan = sorted(((rng.randint(*ageDays[s]), s) for s in scenarios), reverse=True)
    result = {"orders": 0, "byStatus": {}}
    tracked = {}

    def clamp(dt):
        return min(dt, realNow)

    for n, (age, target) in enumerate(plan):
        client, car = rng.choice(clientRows)
        orderType, complaint = rng.choice(COMPLAINTS)
        idx = COMPLAINTS.index((orderType, complaint))
        workCodes, partList = WORK_SETS[SET_BY_COMPLAINT[idx]]
        created = (realNow - timedelta(days=age)).replace(hour=rng.randint(9, 16), minute=rng.choice([0, 10, 20, 30, 40, 50]))
        clock.t = clamp(created)
        admin = rng.choice(admins)
        order = orders.createOrder(admin, client.id, car.id, orderType, complaint, "",
                                   car.mileage + rng.randint(0, 800), None)
        for code in workCodes:
            estimate.addWork(order.id, serviceId[code], 1, admin)
        for article, qty in partList:
            try:
                estimate.addPart(order.id, partId[article], qty, admin)
            except Exception:
                pass
        if rng.random() < 0.25:
            estimate.applyDiscount(order.id, rng.choice([3, 5, 10]), admin)
        if target == "REGISTERED":
            continue_ = False
        else:
            continue_ = True
        if continue_:
            clock.t = clamp(created + timedelta(minutes=40))
            orders.changeStatus(order.id, "agree", admin)
        if target == "CANCELED":
            clock.t = clamp(created + timedelta(days=1))
            orders.changeStatus(order.id, "cancel", admin)
        if target in ("AGREED", "IN_REPAIR", "READY", "COMPLETED"):
            planned = stages.planFromEstimate(order.id, admin, created.date().isoformat())
            for stg in planned:
                stages.assignMechanic(stg.id, rng.choice(mechIds), admin)
            last = max(s.plannedEnd for s in planned)
            db.execute("UPDATE orders SET planned_end = ? WHERE id = ?", (last, order.id))
            db.commit()
        if target in ("IN_REPAIR", "READY", "COMPLETED"):
            rows = [stages.getStage(s.id) for s in planned]
            limit = len(rows) if target != "IN_REPAIR" else rng.randint(0, len(rows) - 1)
            cursor = created + timedelta(hours=2)
            for k, stg in enumerate(rows):
                mech = Mechanic.fromRow(db.execute("SELECT * FROM mechanics WHERE id = ?", (stg.mechanicId,)).fetchone())
                mechUser = User.fromRow(db.execute("SELECT * FROM users WHERE id = ?", (mech.userId,)).fetchone())
                startAt = max(cursor, datetime.fromisoformat(stg.plannedStart + " 09:30:00"))
                if startAt > realNow:
                    break
                clock.t = startAt
                stages.startStage(stg.id, mechUser)
                if target == "IN_REPAIR" and k >= limit:
                    if rng.random() < 0.5:
                        stages.addComment(stg.id, mechUser, rng.choice(
                            ["Разобрал узел, выявлен износ — детали заказаны", "Работа в процессе, осталась сборка",
                             "Ожидаю запчасть от поставщика, срок — завтра"]), rng.random() < 0.7)
                    if rng.random() < 0.2 and k > 0:
                        stages.sendToRework(stg.id, "Обнаружена течь после сборки — требуется повторная затяжка", mechUser)
                    break
                delay = timedelta(days=1) if rng.random() < 0.18 else timedelta()
                finish = clamp(datetime.fromisoformat(stg.plannedEnd + " 17:00:00") + delay)
                finish = max(finish, startAt + timedelta(minutes=30))
                if finish > realNow:
                    break
                clock.t = finish
                if rng.random() < 0.5:
                    stages.addComment(stg.id, mechUser, rng.choice(
                        ["Работа выполнена, замечаний нет", "Заменено, проверено на подъёмнике", "Выполнено по регламенту производителя",
                         "Рекомендовано повторно проверить через 5 000 км"]), rng.random() < 0.6)
                stages.completeStage(stg.id, mechUser)
                cursor = finish + timedelta(minutes=30)
            if target in ("READY", "COMPLETED"):
                clock.t = clamp(cursor + timedelta(hours=1))
                orders.changeStatus(order.id, "markReady", admin)
            if target == "COMPLETED":
                clock.t = clamp(clock.t + timedelta(hours=rng.randint(3, 30)))
                orders.changeStatus(order.id, "handOver", admin)
        tracked.setdefault(target, []).append(order.id)
        result["byStatus"][target] = result["byStatus"].get(target, 0) + 1
        result["orders"] += 1

    clock.t = realNow
    tracked = {}
    for row in db.execute("SELECT id, status, (SELECT COUNT(*) FROM stages s WHERE s.order_id = o.id) AS n FROM orders o ORDER BY id"):
        tracked.setdefault(row["status"], []).append(row["id"])
    # демонстрационный заказ «в ремонте» — с наибольшим числом этапов
    tracked["IN_REPAIR"].sort(key=lambda oid: -db.execute("SELECT COUNT(*) FROM stages WHERE order_id = ?", (oid,)).fetchone()[0])
    # документы
    for oid in tracked["IN_REPAIR"][:4] + tracked["COMPLETED"][:3]:
        docs.upload(oid, admins[0], "diag_card.txt", "Диагностическая карта автомобиля\nОшибки по блокам: нет критических.\n".encode("utf-8"),
                    "Диагностическая карта", "Диагностическая карта", visibleToClient=rng.random() < 0.6)
        docs.upload(oid, admins[0], "defects.txt", "Акт осмотра: царапины на бампере, сколы на капоте (зафиксировано при приёмке).\n".encode("utf-8"),
                    "Акт приёмки автомобиля", "Акт", visibleToClient=True)

    # демо-ссылки
    def demoLink(token, orderId, days, revoked=False):
        exp = (realNow + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        db.execute("INSERT INTO access_links (order_id, token_hash, created_at, created_by, expires_at, revoked, revoked_at)"
                   " VALUES (?,?,?,?,?,?,?)", (orderId, hashToken(token), realNow.strftime("%Y-%m-%d %H:%M:%S"), admins[0],
                                                exp, int(revoked), realNow.strftime("%Y-%m-%d %H:%M:%S") if revoked else None))
    demoLink(DEMO_TOKENS["inRepair"], tracked["IN_REPAIR"][0], 14)
    demoLink(DEMO_TOKENS["ready"], tracked["READY"][0], 14)
    demoLink(DEMO_TOKENS["completed"], tracked["COMPLETED"][-1], 30)
    demoLink(DEMO_TOKENS["expired"], tracked["COMPLETED"][0], -2)
    demoLink(DEMO_TOKENS["revoked"], tracked["IN_REPAIR"][1], 10, True)
    db.commit()
    result["demoOrderInRepair"] = tracked["IN_REPAIR"][0]
    result["byStatus"] = {k: len(v) for k, v in tracked.items()}

    # слоты и записи
    booking.generateSlots(realNow.strftime("%Y-%m-%d"), 14)
    names = ["Григорьев Павел", "Тихонова Мария", "Белов Антон", "Крылова Ирина", "Дорофеев Кирилл", "Зайцева Юлия",
             "Ковалёв Роман", "Исаев Тимур", "Громова Алла", "Лукин Олег", "Осипов Глеб", "Назарова Вера"]
    free = db.execute("SELECT slot_start FROM time_slots WHERE status = 'FREE' AND slot_start > ? ORDER BY slot_start",
                      (realNow.strftime("%Y-%m-%d %H:%M"),)).fetchall()
    for row in rng.sample(free, 22):
        d, t = row["slot_start"].split(" ")
        brand, model, _ = rng.choice(CARS)
        try:
            booking.bookSlot(d, t, rng.choice(names), f"+7(9{rng.randint(10, 99)}){rng.randint(100, 999)}-{rng.randint(10, 99)}-{rng.randint(10, 99)}",
                             f"{brand} {model}", rng.choice(SERVICE_TYPES), "")
        except Exception:
            pass
    result["bookings"] = db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]
    return result
