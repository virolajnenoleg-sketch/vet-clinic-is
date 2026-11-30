from svglib import *

def save(s, name): open(f"/home/claude/diagrams/{name}.svg", "w", encoding="utf-8").write(s.render())

def state(s, x, y, w, h, text, fill="#eef3ff"):
    s.rect(x, y, w, h, fill, "#2b4fa3", 14, 1.6); s.mtext(x + w / 2, y + h / 2, [text], 13.5, "bold")
    return dict(x=x, y=y, w=w, h=h, cx=x + w / 2, cy=y + h / 2, r=x + w, b=y + h)

def order_state():
    s = Svg(1000, 480)
    W, H = 175, 58
    R = state(s, 70, 150, W, H, "REGISTERED\nЗарегистрирован".split("\n")[0]); 
    labels = {}
    names = [("REGISTERED", "Зарегистрирован", 70, 150), ("AGREED", "Согласован", 305, 150), ("IN_REPAIR", "В ремонте", 540, 150), ("READY", "Готов к выдаче", 775, 150),
             ("COMPLETED", "Завершён", 775, 340), ("CANCELED", "Отменён", 305, 340)]
    s = Svg(1000, 480); st = {}
    for k, ru, x, y in names:
        s.rect(x, y, W, H, "#eaf6ee" if k == "COMPLETED" else "#fdecec" if k == "CANCELED" else "#eef3ff", "#2b4fa3", 14, 1.6)
        s.mtext(x + W / 2, y + H / 2, [k, ru], 13, "bold"); st[k] = dict(x=x, y=y, cx=x + W / 2, cy=y + H / 2, r=x + W, b=y + H)
    s.circle(30, 179, 9, "#222", "#222"); s.poly([(39, 179), (70, 179)], end="solid")
    def arrow(pts, label, lp):
        s.poly(pts, end="solid"); s.text(lp[0], lp[1], label, 12, "middle", italic=True, fill="#333")
    arrow([(st["REGISTERED"]["r"], 179), (st["AGREED"]["x"], 179)], "agree", (st["REGISTERED"]["r"] + 30, 170))
    arrow([(st["AGREED"]["r"], 179), (st["IN_REPAIR"]["x"], 179)], "startRepair", (st["AGREED"]["r"] + 30, 170))
    arrow([(st["IN_REPAIR"]["r"], 179), (st["READY"]["x"], 179)], "markReady", (st["IN_REPAIR"]["r"] + 30, 170))
    arrow([(st["READY"]["x"] + 40, st["READY"]["y"]), (st["READY"]["x"] + 40, 95), (st["IN_REPAIR"]["r"] - 40, 95), (st["IN_REPAIR"]["r"] - 40, st["IN_REPAIR"]["y"])], "returnToRepair", (st["IN_REPAIR"]["r"] + 60, 87))
    arrow([(st["READY"]["cx"], st["READY"]["b"]), (st["COMPLETED"]["cx"], st["COMPLETED"]["y"])], "handOver", (st["READY"]["cx"] + 42, 290))
    arrow([(st["REGISTERED"]["cx"], st["REGISTERED"]["b"]), (st["REGISTERED"]["cx"], 369), (st["CANCELED"]["x"], 369)], "cancel", (st["REGISTERED"]["cx"] + 30, 300))
    arrow([(st["AGREED"]["cx"], st["AGREED"]["b"]), (st["CANCELED"]["cx"], st["CANCELED"]["y"])], "cancel", (st["AGREED"]["cx"] + 28, 290))
    arrow([(st["IN_REPAIR"]["cx"], st["IN_REPAIR"]["b"]), (st["IN_REPAIR"]["cx"], 369), (st["CANCELED"]["r"], 369)], "cancel", (st["IN_REPAIR"]["cx"] + 30, 300))
    for k in ("COMPLETED", "CANCELED"):
        c = st[k]; s.poly([(c["cx"], c["b"]), (c["cx"], c["b"] + 40)], end="solid")
        s.circle(c["cx"], c["b"] + 52, 12, "#fff", "#222", 1.6); s.circle(c["cx"], c["b"] + 52, 7, "#222", "#222")
    save(s, "16_state_order")

def stage_state():
    s = Svg(900, 460); W, H = 180, 58
    P = {"NOT_STARTED": ("Не начат", 50, 130), "IN_PROGRESS": ("Выполняется", 360, 130), "DONE": ("Завершён", 670, 130), "REWORK": ("Требует доработки", 360, 330)}
    st = {}
    for k, (ru, x, y) in P.items():
        s.rect(x, y, W, H, "#eaf6ee" if k == "DONE" else "#fff4dc" if k == "REWORK" else "#eef3ff", "#2b4fa3", 14, 1.6)
        s.mtext(x + W / 2, y + H / 2, [k, ru], 13, "bold"); st[k] = dict(x=x, y=y, cx=x + W / 2, cy=y + H / 2, r=x + W, b=y + H)
    s.circle(22, 159, 9, "#222", "#222"); s.poly([(31, 159), (50, 159)], end="solid")
    def arrow(pts, label, lp, anchor="middle"):
        s.poly(pts, end="solid"); s.text(lp[0], lp[1], label, 12, anchor, italic=True, fill="#333")
    arrow([(st["NOT_STARTED"]["r"], 159), (st["IN_PROGRESS"]["x"], 159)], "startStage", (st["NOT_STARTED"]["r"] + 65, 150))
    arrow([(st["IN_PROGRESS"]["r"], 159), (st["DONE"]["x"], 159)], "completeStage", (st["IN_PROGRESS"]["r"] + 65, 150))
    arrow([(st["IN_PROGRESS"]["cx"] - 40, st["IN_PROGRESS"]["b"]), (st["IN_PROGRESS"]["cx"] - 40, st["REWORK"]["y"])], "sendToRework", (st["IN_PROGRESS"]["cx"] - 48, 262), "end")
    arrow([(st["REWORK"]["cx"] + 40, st["REWORK"]["y"]), (st["REWORK"]["cx"] + 40, st["IN_PROGRESS"]["b"])], "startStage", (st["REWORK"]["cx"] + 48, 262), "start")
    arrow([(st["DONE"]["cx"], st["DONE"]["b"]), (st["DONE"]["cx"], 359), (st["REWORK"]["r"], 359)], "sendToRework", (st["DONE"]["cx"] + 8, 300), "start")
    s.text(450, 440, "Для перехода в «Требует доработки» обязательна причина (reworkReason); при завершении фиксируется actualEnd.", 12, "middle", fill="#333")
    save(s, "17_state_stage")

def architecture():
    s = Svg(1000, 760)
    def layer(y, h, title, fill):
        s.rect(20, y, 960, h, fill, "#556", 10, 1.4); s.text(36, y + 22, title, 14, "start", "bold")
    def box(x, y, w, h, lines, fill="#fff", bold=None):
        s.rect(x, y, w, h, fill, "#2b4fa3", 8, 1.4); s.mtext(x + w / 2, y + h / 2, lines, 12.5, lh=15)
    layer(15, 170, "Клиентский уровень (браузер): HTML + CSS + JavaScript без внешних зависимостей", "#f4f7ff")
    for i, (t) in enumerate([["booking.html", "booking.js", "онлайн-запись"], ["client_order.html", "client.js", "заказ по ссылке"], ["admin.html", "admin.js", "рабочее место", "администратора"], ["mechanic.html", "mechanic.js", "рабочее место механика"], ["common.js", "api(), renderGantt()", "login.html / login.js"]]):
        box(36 + i * 188, 55, 172, 110, t)
    s.poly([(500, 185), (500, 232)], end="solid"); s.poly([(520, 232), (520, 185)], end="solid")
    s.text(535, 215, "HTTP, JSON; сессия + CSRF-токен", 12, "start", italic=True)
    layer(235, 345, "Серверный уровень (Flask-приложение autoservice)", "#f7fbf4")
    box(36, 275, 928, 70, ["Web-слой: Blueprint'ы public_routes, auth_routes, admin_routes (≈30 методов API), mechanic_routes", "декоратор requireAuth(role) — проверка роли на сервере, обработка AppError → JSON-ответ с кодом"], "#eaf6ee")
    s.poly([(500, 345), (500, 375)], end="solid")
    box(36, 375, 928, 110, ["Сервисный слой (пакет services): BaseService ← AuthService, ClientService, OrderService, EstimateService,", "StageService, BookingService, AccessLinkService, GanttService, DocumentService, ReportService;", "OrderTransitions (таблица переходов); AppError ← ValidationError, NotFoundError, ConflictError, ForbiddenError"], "#fff8e6")
    s.poly([(500, 485), (500, 515)], end="solid")
    box(36, 515, 928, 50, ["Сущности (пакет entities, models.py): Entity ← User, Mechanic, Client, Car, Order, OrderItem ← WorkItem, PartItem,", "RepairStage, StageComment, Document, HistoryRecord, AccessLink, TimeSlot, Booking, ServiceItem, SparePart"], "#eef3ff")
    s.poly([(500, 580), (500, 620)], end="solid")
    layer(620, 125, "Хранение данных", "#fbf5f5")
    box(36, 660, 450, 70, ["SQLite: instance/autoservice.db", "15 таблиц, внешние ключи, CHECK-ограничения, индексы"])
    box(514, 660, 450, 70, ["Файловое хранилище instance/uploads", "документы заказов (случайные имена файлов)"])
    save(s, "18_architecture")

def er():
    cols = [20, 285, 550, 815]; BW = 235
    T = {
     "users": ["PK id", "login (UQ)", "password_hash", "role", "full_name", "is_active"],
     "mechanics": ["PK id", "FK user_id → users", "full_name", "specialization", "phone"],
     "clients": ["PK id", "name", "client_type", "phone", "email", "address"],
     "cars": ["PK id", "FK client_id → clients", "brand, model, year", "license_plate (UQ)", "vin (UQ)", "mileage"],
     "orders": ["PK id", "number (UQ)", "created_at", "FK client_id → clients", "FK car_id → cars", "FK admin_id → users", "order_type, status", "complaint", "discount_percent", "total_cost", "planned_end", "ready_at, handed_at"],
     "order_items": ["PK id", "FK order_id → orders", "item_type (WORK/PART)", "ref_id", "name", "quantity", "unit_price", "total"],
     "stages": ["PK id", "FK order_id → orders", "position", "name", "FK mechanic_id → mechanics", "norm_hours, priority", "status", "planned_start/_end", "actual_start/_end", "rework_reason"],
     "stage_comments": ["PK id", "FK stage_id → stages", "FK author_id → users", "created_at", "text", "visible_to_client"],
     "documents": ["PK id", "FK order_id → orders", "FK car_id → cars", "FK stage_id → stages", "title, doc_type", "stored_name", "visible_to_client"],
     "order_history": ["PK id", "FK order_id → orders", "changed_at", "FK user_id → users", "change_type", "old_value, new_value", "visible_to_client"],
     "access_links": ["PK id", "FK order_id → orders", "token_hash (UQ)", "created_at, expires_at", "revoked, revoked_at"],
     "bookings": ["PK id", "client_name, phone", "car_info, service_type", "status", "cancel_token (UQ)"],
     "time_slots": ["PK id", "slot_start + post_no (UQ)", "status", "FK booking_id → bookings"],
     "price_list": ["PK id", "code (UQ)", "name, category", "price", "norm_hours"],
     "spare_parts": ["PK id", "article (UQ)", "name, brand", "price", "stock"],
    }
    layout = {"users": (0, 0), "mechanics": (1, 0), "clients": (2, 0), "cars": (3, 0), "stage_comments": (0, 1), "stages": (1, 1), "orders": (2, 1), "order_items": (3, 1),
              "access_links": (0, 2), "documents": (1, 2), "order_history": (2, 2), "price_list": (3, 2), "bookings": (0, 3), "time_slots": (1, 3), "spare_parts": (3, 3)}
    boxes = {}
    rowY = [20]
    heights = {}
    for r in range(4):
        hs = [Box(n, T[n], None, 0, 0, w=BW, size=11.5).h for n, (c, rr) in layout.items() if rr == r]
        heights[r] = max(hs)
    ys = [20]
    for r in range(3): ys.append(ys[-1] + heights[r] + 62)
    for n, (c, r) in layout.items():
        boxes[n] = Box(n, T[n], None, cols[c], ys[r], w=BW, size=11.5)
    s = Svg(1090, int(ys[3] + heights[3] + 30))
    def link(a, b, m1="1", m2="*", pa=None, pb=None, dash=False):
        A, B = boxes[a], boxes[b]
        pa = pa or (A.cx, A.b); pb = pb or (B.cx, B.y)
        s.poly([pa, pb], dash="6,4" if dash else None)
        s.text(pa[0] + 5, pa[1] + (14 if pa[1] >= pb[1] - 1 or True else -6) * (1 if pb[1] > pa[1] else -1) if False else pa[1] + 14 * (1 if pb[1] > pa[1] else -1), m1, 12, "start")
        s.text(pb[0] + 5, pb[1] - 6 * (1 if pb[1] > pa[1] else -1) + (0 if pb[1] > pa[1] else 20), m2, 12, "start")
    A = boxes
    link("users", "mechanics", "1", "0..1", (A["users"].r, A["users"].y + 40), (A["mechanics"].x, A["mechanics"].y + 40))
    link("clients", "cars", "1", "*", (A["clients"].r, A["clients"].y + 40), (A["cars"].x, A["cars"].y + 40))
    link("clients", "orders", "1", "*", (A["clients"].cx, A["clients"].b), (A["orders"].cx, A["orders"].y))
    link("cars", "orders", "1", "*", (A["cars"].x + 60, A["cars"].b), (A["orders"].r - 40, A["orders"].y))
    link("users", "orders", "1", "*", (A["users"].r - 30, A["users"].b), (A["orders"].x + 40, A["orders"].y))
    link("mechanics", "stages", "0..1", "*", (A["mechanics"].cx, A["mechanics"].b), (A["stages"].cx, A["stages"].y))
    link("orders", "stages", "1", "*", (A["orders"].x, A["orders"].y + 90), (A["stages"].r, A["orders"].y + 90))
    link("orders", "order_items", "1", "*", (A["orders"].r, A["orders"].y + 90), (A["order_items"].x, A["orders"].y + 90))
    link("stages", "stage_comments", "1", "*", (A["stages"].x, A["stages"].y + 90), (A["stage_comments"].r, A["stages"].y + 90))
    link("orders", "order_history", "1", "*", (A["orders"].cx, A["orders"].b), (A["order_history"].cx, A["order_history"].y))
    link("orders", "documents", "1", "*", (A["orders"].x + 50, A["orders"].b), (A["documents"].r - 30, A["documents"].y))
    link("orders", "access_links", "1", "*", (A["orders"].x + 20, A["orders"].b), (A["access_links"].r - 20, A["access_links"].y))
    link("bookings", "time_slots", "0..1", "1", (A["bookings"].r, A["bookings"].y + 40), (A["time_slots"].x, A["time_slots"].y + 40))
    link("order_items", "price_list", "*", "ref", (A["order_items"].cx, A["order_items"].b), (A["price_list"].cx, A["price_list"].y), dash=True)
    for b in boxes.values(): b.draw(s)
    save(s, "19_er")

order_state(); stage_state(); architecture(); er()
