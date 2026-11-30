"""Безопасность и права доступа на уровне REST API."""
import io


def login(client, user="admin", pw="pass1234"):
    r = client.post("/api/login", json={"login": user, "password": pw})
    return r, {"X-CSRF-Token": r.json.get("csrf", "")}


def test_requires_login(client):
    assert client.get("/api/admin/orders").status_code == 401
    assert client.get("/api/mechanic/tasks").status_code == 401


def test_bad_password_and_lockout(client):
    for _ in range(5):
        assert client.post("/api/login", json={"login": "admin", "password": "x"}).status_code == 401
    assert login(client)[0].status_code == 401  # логин заблокирован после 5 неудач


def test_rbac_roles_are_separated(client):
    _, h = login(client, "mech1")
    assert client.get("/api/admin/orders").status_code == 403
    assert client.get("/api/mechanic/tasks").status_code == 200
    client.post("/api/logout", headers=h)
    _, h = login(client, "admin")
    assert client.get("/api/mechanic/tasks").status_code == 403
    assert client.get("/api/admin/orders").status_code == 200


def test_csrf_required_for_changes(client):
    login(client)
    assert client.post("/api/admin/clients", json={"name": "Тест", "phone": "9001112233"}).status_code == 403
    r = client.post("/api/admin/clients", json={"name": "Тест", "phone": "9001112233"}, headers={"X-CSRF-Token": "bad"})
    assert r.status_code == 403


def test_full_flow_through_api(client):
    _, h = login(client)
    r = client.post("/api/admin/clients", headers=h, json={"name": "Сергеев Олег", "phone": "+79051234567",
        "car": {"brand": "Kia", "model": "Rio", "year": 2019, "licensePlate": "О777ОО36", "vin": "Z94CB41AAKR000001", "mileage": 90000}})
    assert r.status_code == 201
    cid, carid = r.json["client"]["id"], r.json["car"]["id"]
    o = client.post("/api/admin/orders", headers=h, json={"clientId": cid, "carId": carid, "orderType": "SERVICE", "complaint": "ТО"})
    assert o.status_code == 201
    oid = o.json["order"]["id"]
    # справочников в пустой БД нет — добавляем позицию напрямую
    from autoservice.db import connect
    conn = connect(client.application.config["DATABASE"])
    conn.execute("INSERT INTO price_list (code,name,category,price,norm_hours) VALUES ('X','Замена масла','ТО',1500,1)"); conn.commit(); conn.close()
    r = client.post(f"/api/admin/orders/{oid}/items/work", headers=h, json={"serviceId": 1, "quantity": 2})
    assert r.status_code == 201 and r.json["order"]["totalCost"] == 3000.0
    assert client.post(f"/api/admin/orders/{oid}/status", headers=h, json={"event": "agree"}).json["order"]["status"] == "AGREED"
    r = client.post(f"/api/admin/orders/{oid}/status", headers=h, json={"event": "handOver"})
    assert r.status_code == 409 and r.json["error"]["code"] == "bad-transition"
    link = client.post(f"/api/admin/orders/{oid}/links", headers=h, json={"days": 7}).json
    token = link["url"].rsplit("/", 1)[1]
    pub = client.application.test_client()               # без сессии
    page = pub.get(f"/api/public/order/{token}")
    assert page.status_code == 200 and "Сергеев" not in page.get_data(as_text=True)
    assert pub.get("/api/public/order/wrong").status_code == 404
    assert pub.get(f"/api/public/order/{token}").json["totalCost"] == 3000.0


def test_document_upload_and_visibility(client):
    _, h = login(client)
    from autoservice.db import connect
    conn = connect(client.application.config["DATABASE"])
    conn.execute("INSERT INTO clients (name,client_type,phone) VALUES ('А Б','PERSON','+7(900)000-00-00')")
    conn.execute("INSERT INTO cars (client_id,brand,model,year,license_plate,vin) VALUES (1,'Lada','Vesta',2020,'К111КК36','XTAGFL110L0000001')")
    conn.execute("INSERT INTO orders (number,created_at,client_id,car_id,admin_id,order_type) VALUES ('ЗН-1','2026-11-28 10:00:00',1,1,1,'SERVICE')"); conn.commit(); conn.close()
    bad = client.post("/api/admin/orders/1/documents", headers=h, data={"file": (io.BytesIO(b"x"), "virus.exe"), "title": "x", "docType": "Акт"})
    assert bad.status_code == 422
    ok = client.post("/api/admin/orders/1/documents", headers=h, data={"file": (io.BytesIO(b"hello"), "act.txt"), "title": "Акт", "docType": "Акт", "visible": "0"})
    assert ok.status_code == 201
    token = client.post("/api/admin/orders/1/links", headers=h, json={"days": 3}).json["url"].rsplit("/", 1)[1]
    pub = client.application.test_client()
    assert pub.get(f"/api/public/order/{token}/documents/1").status_code == 404   # по умолчанию скрыт
    client.patch("/api/admin/documents/1", headers=h, json={"visible": True})
    assert pub.get(f"/api/public/order/{token}/documents/1").status_code == 200


def test_public_booking_api(client):
    from autoservice.db import connect
    from autoservice.services.booking_service import BookingService
    conn = connect(client.application.config["DATABASE"]); BookingService(conn).generateSlots("2099-01-05", 1); conn.close()
    pub = client.application.test_client()
    slots = pub.get("/api/public/slots?date=2099-01-05").json["slots"]
    assert slots[0]["free"] == 2
    body = {"date": "2099-01-05", "time": "10:00", "name": "Анна", "phone": "9001234567", "car": "Kia Rio", "serviceType": "Диагностика"}
    r = pub.post("/api/public/book", json=body); assert r.status_code == 201
    pub.post("/api/public/book", json=body)
    third = pub.post("/api/public/book", json=body)
    assert third.status_code == 409
    assert pub.post("/api/public/cancel", json={"cancelToken": r.json["cancelToken"]}).status_code == 200
