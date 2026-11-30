from svglib import *

def fig2():
    """Классы-сущности: ядро (заказ, клиент, автомобиль, смета)."""
    s = Svg(1020, 1240)
    user = Box("User", ["+id: int", "+login: str", "-passwordHash: str", "+role: str", "+fullName: str", "+isActive: int"], ["+toDict(): dict"], 30, 30)
    mech = Box("Mechanic", ["+id: int", "+userId: int", "+fullName: str", "+specialization: str", "+phone: str"], [], 30, 270)
    client = Box("Client", ["+id: int", "+name: str", "+clientType: str", "+phone: str", "+email: str", "+address: str"], ["+toDict(): dict"], 400, 30)
    car = Box("Car", ["+id: int", "+clientId: int", "+brand: str", "+model: str", "+year: int", "+licensePlate: str", "+vin: str", "+mileage: int"], ["+title(): str"], 740, 30)
    order = Box("Order", ["+id: int", "+number: str", "+createdAt: str", "+clientId: int", "+carId: int", "+adminId: int", "+orderType: str", "+status: str",
                          "+complaint: str", "+discountPercent: float", "+totalCost: float", "+plannedEnd: str", "+readyAt: str", "+handedAt: str"], ["+isFinal(): bool"], 400, 330)
    oi = Box("OrderItem", ["+id: int", "+orderId: int", "+itemType: str", "+refId: int", "+name: str", "+quantity: float", "+unitPrice: float", "+total: float"],
             ["+kindLabel(): str {abstract}", "+calculateTotal(): Decimal", "+fromRow(row): OrderItem"], 380, 790, abstract=True)
    work = Box("WorkItem", None, ["+kindLabel(): str"], 150, 1130, w=190)
    part = Box("PartItem", None, ["+kindLabel(): str"], 640, 1130, w=190)
    serv = Box("ServiceItem", ["+id: int", "+code: str", "+name: str", "+category: str", "+price: float", "+normHours: float"], [], 20, 840)
    spare = Box("SparePart", ["+id: int", "+article: str", "+name: str", "+brand: str", "+price: float", "+stock: int"], ["+isAvailable(quantity): bool"], 740, 790)
    for b in (user, mech, client, car, order, oi, work, part, serv, spare): b.draw(s)
    rel(s, [(70, user.b), (70, mech.y)], "assoc", m1=("1", 78, user.b + 16, "start"), m2=("0..1", 78, mech.y - 6, "start"))
    rel(s, [(client.cx, client.b), (client.cx, order.y)], "assoc", m1=("1", client.cx + 8, client.b + 16, "start"), m2=("0..*", client.cx + 8, order.y - 6, "start"), label="заказывает", labelAt=(client.cx + 62, (client.b + order.y) / 2))
    rel(s, [(car.cx, car.b), (car.cx, order.cy), (order.r, order.cy)], "assoc", m1=("1", car.cx + 8, car.b + 16, "start"), m2=("0..*", order.r + 6, order.cy - 6, "start"), label="ремонтируется", labelAt=(car.cx + 8, car.b + 200) if False else (car.cx - 52, order.cy - 8))
    rel(s, [(client.r, client.y + 60), (car.x, client.y + 60)], "assoc", m1=("1", client.r + 6, client.y + 50, "start"), m2=("0..*", car.x - 6, client.y + 50, "end"), label="владеет", labelAt=((client.r + car.x) / 2, client.y + 78))
    rel(s, [(user.r, 90), (330, 90), (330, 500), (order.x, 500)], "assoc", m1=("1", user.r + 6, 82, "start"), m2=("0..*", order.x - 6, 492, "end"), label="создаёт", labelAt=(300, 300))
    rel(s, [(order.cx, order.b), (oi.cx, oi.y)], "compos", m1=("1", order.cx + 8, order.b + 18, "start"), m2=("0..*", oi.cx + 8, oi.y - 6, "start"), label="состав сметы", labelAt=(order.cx + 62, (order.b + oi.y) / 2))
    # наследование
    mid = oi.b + 45
    s.poly([(work.cx, work.y), (work.cx, mid), (part.cx, mid), (part.cx, part.y)])
    s.poly([(oi.cx, mid), (oi.cx, oi.b)], end="hollow")
    rel(s, [(work.x, work.cy + 4), (serv.cx, work.cy + 4), (serv.cx, serv.b)], "depend", label="refId", labelAt=(serv.cx + 40, work.cy - 6))
    rel(s, [(part.r, part.cy + 4), (spare.cx, part.cy + 4), (spare.cx, spare.b)], "depend", label="refId", labelAt=(spare.cx - 36, part.cy - 4))
    save(s, "02_class_entities1")

def fig3():
    s = Svg(1020, 1090)
    order = Box("Order", ["+id: int", "+number: str", "+status: str", "+totalCost: float", "+plannedEnd: str"], ["+isFinal(): bool"], 380, 30, w=260)
    hist = Box("HistoryRecord", ["+id: int", "+orderId: int", "+changedAt: str", "+changeType: str", "+oldValue: str", "+newValue: str", "+visibleToClient: int"], None, 730, 30, w=260)
    doc = Box("Document", ["+id: int", "+title: str", "+docType: str", "+fileName: str", "-storedName: str", "+uploadedAt: str", "+visibleToClient: int"], None, 20, 290, w=290)
    stage = Box("RepairStage", ["+id: int", "+orderId: int", "+position: int", "+name: str", "+normHours: float", "+priority: int", "+status: str",
                                "+plannedStart: str", "+plannedEnd: str", "+actualStart: str", "+actualEnd: str", "+reworkReason: str"], ["+isOverdue(today): bool"], 370, 290, w=280)
    link = Box("AccessLink", ["+id: int", "+orderId: int", "-tokenHash: str", "+createdAt: str", "+expiresAt: str", "+revoked: int"], ["+isActive(now): bool"], 700, 290, w=290)
    com = Box("StageComment", ["+id: int", "+stageId: int", "+authorId: int", "+createdAt: str", "+text: str", "+visibleToClient: int"], None, 370, 680, w=280)
    mech = Box("Mechanic", ["+id: int", "+fullName: str", "+specialization: str"], None, 20, 560, w=240)
    book = Box("Booking", ["+id: int", "+clientName: str", "+phone: str", "+carInfo: str", "+serviceType: str", "+status: str", "-cancelToken: str"], None, 20, 900, w=290)
    slot = Box("TimeSlot", ["+id: int", "+slotStart: str", "+durationMin: int", "+postNo: int", "+status: str", "+bookingId: int"], None, 420, 900, w=260)
    for x in (order, hist, doc, stage, link, com, mech, book, slot): x.draw(s)
    rel(s, [(order.r, order.cy), (hist.x, order.cy)], "compos", m1=("1", order.r + 6, order.cy - 6, "start"), m2=("0..*", hist.x - 6, order.cy - 6, "end"), label="журнал", labelAt=((order.r + hist.x) / 2, order.cy + 16))
    rel(s, [(430, order.b), (430, order.b + 30), (doc.cx, order.b + 30), (doc.cx, doc.y)], "compos", m1=("1", 438, order.b + 16, "start"), m2=("0..*", doc.cx + 8, doc.y - 6, "start"), label="документы", labelAt=(250, order.b + 24))
    rel(s, [(order.cx, order.b), (order.cx, stage.y)], "compos", m1=("1", order.cx + 8, order.b + 16, "start"), m2=("0..*", order.cx + 8, stage.y - 6, "start"), label="этапы", labelAt=(order.cx + 36, order.b + 54))
    rel(s, [(590, order.b), (590, order.b + 30), (link.cx, order.b + 30), (link.cx, link.y)], "assoc", m1=("1", 598, order.b + 16, "start"), m2=("0..*", link.cx + 8, link.y - 6, "start"), label="ссылки", labelAt=(760, order.b + 24))
    rel(s, [(stage.cx, stage.b), (stage.cx, com.y)], "compos", m1=("1", stage.cx + 8, stage.b + 16, "start"), m2=("0..*", stage.cx + 8, com.y - 6, "start"), label="комментарии", labelAt=(stage.cx + 66, (stage.b + com.y) / 2 + 4))
    rel(s, [(mech.r, mech.cy), (340, mech.cy), (340, stage.y + 250), (stage.x, stage.y + 250)], "assoc", m1=("0..1", mech.r + 4, mech.cy - 6, "start"), m2=("0..*", stage.x - 6, stage.y + 242, "end"), label="исполнитель", labelAt=(300, mech.cy + 18))
    rel(s, [(book.r, book.cy), (slot.x, book.cy)], "assoc", m1=("0..1", book.r + 6, book.cy - 6, "start"), m2=("1", slot.x - 6, book.cy - 6, "end"), label="занимает слот", labelAt=((book.r + slot.x) / 2, book.cy + 16))
    save(s, "03_class_entities2")

def stack(boxes, x, y0, gap=45):
    y = y0
    for b in boxes:
        b.x, b.y = x, y; y += b.h + gap
    return y

def fig4():
    base = Box("BaseService", ["+db: Connection", "+clock: Callable"], ["+now(): str", "+today(): str", "+recordHistory(orderId, userId, changeType,", "      oldValue, newValue, visible): void"], 330, 20, w=340)
    osv = Box("OrderService", None, ["+createOrder(adminId, clientId, carId, orderType,", "      complaint, diagnosis, mileage, end): Order", "+changeStatus(orderId, event, userId): Order",
                                    "+updateOrder(orderId, userId, ...): Order", "+listOrders(status, search, ...): dict", "+getDetails(orderId): dict", "-restoreParts(orderId): void"], 40, 250, w=420)
    est = Box("EstimateService", ["+EDITABLE_STATUSES: tuple"], ["+calculateTotal(items, discountPercent): Decimal", "+addWork(orderId, serviceId, qty, userId): dict", "+addPart(orderId, partId, qty, userId): dict",
                                                               "+removeItem(itemId, userId): dict", "+changeItemPrice(itemId, price, userId): dict", "+applyDiscount(orderId, percent, userId): dict",
                                                               "+recalculate(orderId): Decimal", "-loadEditableOrder(orderId): Row"], 520, 250, w=440)
    st = Box("StageService", ["+WORK_DAY_HOURS: int"], ["+planFromEstimate(orderId, userId, start): List", "+createStage(orderId, userId, name, ...): RepairStage", "+assignMechanic(stageId, mechanicId, userId)",
                                                       "+reschedule(stageId, userId, start, end, prio)", "+startStage(stageId, user): RepairStage", "+completeStage(stageId, user): dict",
                                                       "+sendToRework(stageId, reason, user): RepairStage", "+addComment(stageId, user, text, visible): dict", "+listForMechanic(mechanicId, status): List", "-checkAccess(stage, user): void"], 40, osv.b + 70, w=440)
    ot = Box("OrderTransitions", ["+TABLE: Dict[(str, str), str]"], ["+target(current, event): str"], 560, est.b + 70, w=300)
    s = Svg(1000, int(st.b + 40))
    for b in (base, osv, est, st, ot): b.draw(s)
    bus = base.b + 35
    s.poly([(base.cx, base.b), (base.cx, bus)], end="hollow")
    s.poly([(18, bus), (980, bus)])
    s.poly([(18, bus), (18, st.y + 20)])
    for b in (osv, st): s.poly([(18, b.y + 20), (b.x, b.y + 20)])
    s.poly([(980, bus), (980, est.y + 20), (est.r, est.y + 20)])
    rel(s, [(osv.x + 370, osv.b), (osv.x + 370, osv.b + 30), (ot.cx, osv.b + 30), (ot.cx, ot.y)], "depend", label="использует", labelAt=(ot.cx + 60, osv.b + 24))
    save(s, "04_class_services1")

def fig5():
    base = Box("BaseService", ["+db: Connection", "+clock: Callable"], ["+now(): str", "+today(): str", "+recordHistory(...): void"], 360, 20, w=280)
    auth = Box("AuthService", ["-failed: dict", "+MAX_FAILED_ATTEMPTS: int"], ["+hashPassword(password): str", "+authenticate(login, password): User", "+getUser(userId): User", "+requireRole(user, roles): void", "+getMechanicByUser(userId): Mechanic"], 0, 0, w=440)
    book = Box("BookingService", ["+SERVICE_TYPES: tuple", "+POSTS: int"], ["+generateSlots(startDate, days, posts): int", "+getFreeSlots(date): List[dict]", "+bookSlot(date, time, name, phone,", "      car, serviceType, comment): dict", "+cancelBooking(cancelToken): dict", "+listBookings(from, to): List"], 0, 0, w=440)
    doc = Box("DocumentService", ["-uploadDir: Path", "+ALLOWED_EXT: set"], ["+upload(orderId, userId, fileName, content,", "      title, docType, visible): Document", "+setVisibility(docId, visible): void", "+listForOrder(orderId): List", "+getFile(docId, onlyClientVisible): tuple"], 0, 0, w=440)
    cls = Box("ClientService", None, ["+registerClient(name, phone, type, ...): Client", "+registerCar(clientId, brand, model, year,", "      plate, vin, mileage): Car", "+searchClients(query): List", "+listServices(): List[ServiceItem]", "+listParts(): List[SparePart]", "+listMechanics(): List"], 0, 0, w=440)
    al = Box("AccessLinkService", ["+VISIBLE_HISTORY: dict"], ["+createLink(orderId, adminId, validDays): dict", "+revokeLink(linkId, adminId): void", "+listLinks(orderId): List", "+resolveToken(token): AccessLink", "+buildClientView(token): dict", "-historyText(row): str"], 0, 0, w=440)
    gantt = Box("GanttService", None, ["+build(orderId, forClient): dict"], 0, 0, w=440)
    rep = Box("ReportService", None, ["+dashboard(): dict", "+revenueByDay(days): List", "+overdueStages(): List", "+completedStages(from, to): List", "+mechanicLoad(from, to): List", "+planVsFact(from, to): dict"], 0, 0, w=440)
    left, right = [auth, book, doc], [cls, al, gantt, rep]
    yl = stack(left, 30, 240); yr = stack(right, 530, 240)
    s = Svg(1000, int(max(yl, yr)))
    for b in [base] + left + right: b.draw(s)
    bus = 200
    s.poly([(base.cx, base.b), (base.cx, bus)], end="hollow")
    s.poly([(14, bus), (986, bus)])
    s.poly([(14, bus), (14, doc.y + 20)])
    for b in left: s.poly([(14, b.y + 20), (b.x, b.y + 20)])
    s.poly([(986, bus), (986, rep.y + 20)])
    for b in right: s.poly([(986, b.y + 20), (b.r, b.y + 20)])
    rel(s, [(al.cx, al.b), (al.cx, gantt.y)], "depend", label="строит диаграмму", labelAt=(al.cx + 70, al.b + 28))
    save(s, "05_class_services2")

fig2(); fig3(); fig4(); fig5()
