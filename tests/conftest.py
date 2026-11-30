"""Общие фикстуры тестов: временная БД, сервисы, подменяемые часы."""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from autoservice import createApp
from autoservice.db import connect, initSchema
from autoservice.models import User
from autoservice.services.auth_service import AuthService
from autoservice.services.booking_service import BookingService
from autoservice.services.client_service import ClientService
from autoservice.services.estimate_service import EstimateService
from autoservice.services.order_service import OrderService
from autoservice.services.stage_service import StageService
from autoservice.services.access_link_service import AccessLinkService
from autoservice.services.gantt_service import GanttService
from autoservice.services.report_service import ReportService


class Clock:
    """Управляемые часы."""
    def __init__(self, t): self.t = t
    def __call__(self): return self.t


@pytest.fixture
def clock():
    return Clock(datetime(2026, 11, 28, 10, 0, 0))


@pytest.fixture
def db(tmp_path):
    conn = connect(":memory:")
    initSchema(conn)
    auth = AuthService(conn)
    for login, role, name in (("admin", "ADMIN", "Админ"), ("mech1", "MECHANIC", "Механик Один"), ("mech2", "MECHANIC", "Механик Два")):
        conn.execute("INSERT INTO users (login, password_hash, role, full_name) VALUES (?,?,?,?)",
                     (login, auth.hashPassword("pass1234"), role, name))
    conn.execute("INSERT INTO mechanics (user_id, full_name, specialization) VALUES (2,'Механик Один','Двигатель')")
    conn.execute("INSERT INTO mechanics (user_id, full_name, specialization) VALUES (3,'Механик Два','Ходовая')")
    conn.executemany("INSERT INTO price_list (code,name,category,price,norm_hours) VALUES (?,?,?,?,?)",
                     [("A1", "Замена масла", "ТО", 1500, 1), ("A2", "Диагностика подвески", "Диагностика", 1000, 1),
                      ("A3", "Замена ГРМ", "Двигатель", 7500, 12)])
    conn.executemany("INSERT INTO spare_parts (article,name,brand,price,stock) VALUES (?,?,?,?,?)",
                     [("P1", "Масляный фильтр", "Mann", 800, 3), ("P2", "Свеча", "NGK", 250.5, 10)])
    conn.commit()
    return conn


@pytest.fixture
def s(db, clock):
    """Набор сервисов на одной БД и одних часах."""
    class S: pass
    o = S()
    o.db, o.clock = db, clock
    o.auth, o.clients, o.orders = AuthService(db, clock), ClientService(db, clock), OrderService(db, clock)
    o.estimate, o.stages, o.booking = EstimateService(db, clock), StageService(db, clock), BookingService(db, clock)
    o.links, o.gantt, o.reports = AccessLinkService(db, clock), GanttService(db, clock), ReportService(db, clock)
    o.admin = User.fromRow(db.execute("SELECT * FROM users WHERE id = 1").fetchone())
    o.mech1 = User.fromRow(db.execute("SELECT * FROM users WHERE id = 2").fetchone())
    o.mech2 = User.fromRow(db.execute("SELECT * FROM users WHERE id = 3").fetchone())
    o.client = o.clients.registerClient("Иванов Иван Иванович", "89001112233")
    o.car = o.clients.registerCar(o.client.id, "Toyota", "Camry", 2018, "А123ВС36", "XW7BF4FK50S000001", 120000)
    return o


@pytest.fixture
def order(s):
    return s.orders.createOrder(1, s.client.id, s.car.id, "SERVICE", "Стук в подвеске")


@pytest.fixture
def client(tmp_path):
    app = createApp({"DATABASE": str(tmp_path / "t.db"), "UPLOAD_DIR": str(tmp_path / "up"), "TESTING": True})
    conn = connect(str(tmp_path / "t.db"))
    auth = AuthService(conn)
    for login, role, name in (("admin", "ADMIN", "Админ"), ("mech1", "MECHANIC", "Механик Один")):
        conn.execute("INSERT INTO users (login, password_hash, role, full_name) VALUES (?,?,?,?)", (login, auth.hashPassword("pass1234"), role, name))
    conn.execute("INSERT INTO mechanics (user_id, full_name, specialization) VALUES (2,'Механик Один','Двигатель')")
    conn.commit(); conn.close()
    AuthService.resetAttempts()
    return app.test_client()
