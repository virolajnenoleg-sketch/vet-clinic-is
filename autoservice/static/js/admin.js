/* Рабочее место администратора (мастера-приёмщика). Маршрутизация по hash. */
const view = $("#view");
let catalog = null;
const today = () => new Date().toISOString().slice(0, 10);

async function getCatalog() { if (!catalog) catalog = await api("GET", "/api/admin/catalog"); return catalog; }
function setNav(name) { $$("[data-nav]").forEach(a => a.classList.toggle("active", a.dataset.nav === name)); }
const statusChip = s => chip(s, STATUS[s]);

/* ---------- Дашборд ---------- */
async function pageDashboard() {
  setNav("dashboard");
  const d = await api("GET", "/api/admin/dashboard");
  const max = Math.max(1, ...d.revenueByDay.map(r => r.revenue));
  const W = 640, H = 190, bw = W / d.revenueByDay.length;
  const bars = d.revenueByDay.map((r, i) => { const h = Math.round(r.revenue / max * (H - 34));
    return `<rect x="${i * bw + 6}" y="${H - 20 - h}" width="${bw - 12}" height="${h}" rx="4" fill="#1f4fd8"><title>${fmtDate(r.date)}: ${fmtMoney(r.revenue)}</title></rect>
    <text x="${i * bw + bw / 2}" y="${H - 5}" font-size="10" text-anchor="middle" fill="#6b7689">${r.date.slice(8)}</text>`; }).join("");
  const smax = Math.max(1, ...d.statuses.map(s => s.count));
  view.innerHTML = `<div class="topline"><h1>Панель управления</h1><a class="btn primary" href="#/orders/new">➕ Новый заказ-наряд</a></div>
  <div class="grid g4 mb">
    <div class="card kpi"><span class="v">${d.inRepair}</span><span class="l">Автомобилей в ремонте</span></div>
    <div class="card kpi"><span class="v">${d.ready}</span><span class="l">Готовы к выдаче</span></div>
    <div class="card kpi"><span class="v">${fmtMoney(d.revenueMonth)}</span><span class="l">Выручка за месяц (завершённые)</span></div>
    <div class="card kpi ${d.overdueStages ? "warnk" : ""}"><span class="v">${d.overdueStages}</span><span class="l">Просроченных этапов</span></div></div>
  <div class="grid" style="grid-template-columns:3fr 2fr">
    <div class="card"><h2>Выручка за 14 дней</h2><svg viewBox="0 0 ${W} ${H}" width="100%">${bars}</svg></div>
    <div class="card"><h2>Заказы по состояниям</h2>${d.statuses.map(s => `<div class="bar-row"><span>${esc(s.label)}</span><div class="bar-track"><div class="bar-fill" style="width:${s.count * 100 / smax}%"></div></div><b>${s.count}</b></div>`).join("")}
      <p class="muted small mt">Записей на сегодня: <b>${d.bookingsToday}</b> · на согласовании: <b>${d.registered}</b></p></div></div>`;
}

/* ---------- Реестр заказов ---------- */
let ordFilter = { q: "", status: "", type: "", from: "", to: "" };
async function pageOrders() {
  setNav("orders");
  view.innerHTML = `<div class="topline"><h1>Заказ-наряды</h1><a class="btn primary" href="#/orders/new">➕ Новый заказ-наряд</a></div>
  <div class="card"><div class="filters">
    <div><label>Поиск</label><input id="f-q" placeholder="Номер, клиент, телефон, ГРЗ, VIN" value="${esc(ordFilter.q)}"></div>
    <div><label>Состояние</label><select id="f-status"><option value="">Все</option>${Object.entries(STATUS).map(([k, v]) => `<option value="${k}" ${ordFilter.status === k ? "selected" : ""}>${v}</option>`).join("")}</select></div>
    <div><label>Тип</label><select id="f-type"><option value="">Все</option><option value="SERVICE">Плановый ремонт</option><option value="DIAGNOSTICS">Диагностика</option><option value="BODY">Кузовной ремонт</option></select></div>
    <div><label>С даты</label><input id="f-from" type="date" value="${ordFilter.from}"></div><div><label>По дату</label><input id="f-to" type="date" value="${ordFilter.to}"></div></div>
    <div class="table-wrap"><table><thead><tr><th>Номер</th><th>Дата</th><th>Клиент</th><th>Автомобиль</th><th>Тип</th><th>Состояние</th><th>Этапы</th><th class="right">Сумма</th></tr></thead><tbody id="ord-body"></tbody></table></div><div class="muted small mt" id="ord-total"></div></div>`;
  $("#f-type").value = ordFilter.type;
  const load = async () => {
    const p = new URLSearchParams(Object.entries(ordFilter).filter(([, v]) => v));
    const r = await api("GET", "/api/admin/orders?" + p);
    $("#ord-body").innerHTML = r.items.map(o => `<tr class="click" data-open="${o.id}"><td><b>${esc(o.number)}</b></td><td class="nowrap">${fmtDate(o.createdAt)}</td><td>${esc(o.clientName)}<div class="muted small">${esc(o.clientPhone)}</div></td>
      <td>${esc(o.carTitle)}</td><td>${esc(o.typeLabel)}</td><td>${statusChip(o.status)}</td>
      <td>${o.stagesTotal ? `<div class="progress"><i style="width:${o.stagesDone * 100 / o.stagesTotal}%"></i></div><span class="muted small">${o.stagesDone}/${o.stagesTotal}</span>` : "—"}</td><td class="right nowrap">${fmtMoney(o.totalCost)}</td></tr>`).join("") || `<tr><td colspan="8" class="muted">Ничего не найдено</td></tr>`;
    $("#ord-total").textContent = `Найдено заказов: ${r.total}`;
  };
  let timer;
  const bind = (id, key, delay = 0) => $(id).addEventListener("input", e => { ordFilter[key] = e.target.value; clearTimeout(timer); timer = setTimeout(load, delay); });
  bind("#f-q", "q", 300); bind("#f-status", "status"); bind("#f-type", "type"); bind("#f-from", "from"); bind("#f-to", "to");
  $("#ord-body").addEventListener("click", e => { const tr = e.target.closest("[data-open]"); if (tr) location.hash = "#/order/" + tr.dataset.open; });
  await load();
}

/* ---------- Новый заказ ---------- */
async function pageNewOrder() {
  setNav("new");
  await getCatalog();
  view.innerHTML = `<div class="topline"><h1>Новый заказ-наряд</h1></div>
  <div class="grid g2" style="align-items:start"><div class="card"><h2>1. Клиент и автомобиль</h2>
    <div class="field"><label>Поиск клиента</label><input id="c-q" placeholder="ФИО, телефон, ГРЗ или VIN"></div><div id="c-list" class="mb"></div>
    <button class="btn" id="c-new">➕ Новый клиент с автомобилем</button><div id="c-chosen" class="mt"></div></div>
  <div class="card"><h2>2. Параметры заказа</h2><div id="o-err" class="alert bad" style="display:none"></div>
    <div class="field"><label>Тип заказа</label><select id="o-type"><option value="SERVICE">Плановый ремонт</option><option value="DIAGNOSTICS">Диагностика</option><option value="BODY">Кузовной ремонт</option></select></div>
    <div class="field"><label>Жалоба клиента / причина обращения</label><textarea id="o-complaint"></textarea></div>
    <div class="field"><label>Предварительный диагноз</label><input id="o-diag"></div>
    <div class="grid g2"><div class="field"><label>Пробег при приёмке, км</label><input id="o-mileage" type="number" min="0"></div><div class="field"><label>Желаемый срок готовности</label><input id="o-end" type="date" min="${today()}"></div></div>
    <button class="btn primary" id="o-save" disabled>Создать заказ-наряд</button></div></div>`;
  let chosen = null, timer;
  const showClients = async () => {
    const r = await api("GET", "/api/admin/clients?q=" + encodeURIComponent($("#c-q").value));
    $("#c-list").innerHTML = r.clients.slice(0, 6).map(c => `<div class="card" style="padding:10px 12px;margin-bottom:8px;box-shadow:none;border:1px solid var(--line)"><b>${esc(c.name)}</b> <span class="muted small">${esc(c.phone)}</span>
      ${c.cars.map(a => `<div><button class="btn link" data-pick='${esc(JSON.stringify({ c: c.id, n: c.name, a: a.id, t: a.brand + " " + a.model + " (" + a.licensePlate + ")", m: a.mileage }))}'>🚗 ${esc(a.brand)} ${esc(a.model)} · ${esc(a.licensePlate)}</button></div>`).join("")}</div>`).join("") || `<div class="muted">Клиенты не найдены</div>`;
  };
  $("#c-q").addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(showClients, 250); });
  $("#c-list").addEventListener("click", e => { const b = e.target.closest("[data-pick]"); if (!b) return; chosen = JSON.parse(b.dataset.pick);
    $("#c-chosen").innerHTML = `<div class="alert info"><b>${esc(chosen.n)}</b><br>${esc(chosen.t)}</div>`; $("#o-save").disabled = false; $("#o-mileage").value = chosen.m; });
  $("#c-new").addEventListener("click", () => clientModal(r => { chosen = { c: r.client.id, n: r.client.name, a: r.car.id, t: r.car.brand + " " + r.car.model + " (" + r.car.licensePlate + ")", m: r.car.mileage };
    $("#c-chosen").innerHTML = `<div class="alert ok"><b>${esc(chosen.n)}</b> зарегистрирован<br>${esc(chosen.t)}</div>`; $("#o-save").disabled = false; $("#o-mileage").value = chosen.m; }));
  $("#o-save").addEventListener("click", async () => {
    const err = $("#o-err"); err.style.display = "none";
    try {
      const r = await api("POST", "/api/admin/orders", { clientId: chosen.c, carId: chosen.a, orderType: $("#o-type").value, complaint: $("#o-complaint").value,
        preliminaryDiagnosis: $("#o-diag").value, mileageIn: $("#o-mileage").value ? +$("#o-mileage").value : null, plannedEnd: $("#o-end").value || null });
      toast("Создан " + r.order.number); location.hash = "#/order/" + r.order.id;
    } catch (e) { err.textContent = e.message; err.style.display = "block"; }
  });
  showClients();
}

function clientModal(onDone, clientId = null) {
  const m = modal(`<h2>${clientId ? "Новый автомобиль клиента" : "Новый клиент и автомобиль"}</h2><div id="m-err" class="alert bad" style="display:none"></div>
  ${clientId ? "" : `<div class="grid g2"><div class="field"><label>ФИО / организация</label><input id="n-name"></div><div class="field"><label>Категория</label><select id="n-type"><option value="PERSON">Физическое лицо</option><option value="COMPANY">Юридическое лицо</option></select></div>
  <div class="field"><label>Телефон</label><input id="n-phone" placeholder="+7(900)123-45-67"></div><div class="field"><label>E-mail</label><input id="n-email"></div></div>`}
  <h3>Автомобиль</h3><div class="grid g2"><div class="field"><label>Марка</label><input id="a-brand"></div><div class="field"><label>Модель</label><input id="a-model"></div>
  <div class="field"><label>Год выпуска</label><input id="a-year" type="number"></div><div class="field"><label>Пробег, км</label><input id="a-mil" type="number" value="0"></div>
  <div class="field"><label>Гос. номер</label><input id="a-plate" placeholder="А123ВС36"></div><div class="field"><label>VIN (17 знаков)</label><input id="a-vin" maxlength="17"></div></div>
  <div class="row"><button class="btn primary" id="m-ok">Сохранить</button><button class="btn" id="m-cancel">Отмена</button></div>`, true);
  m.$("#m-cancel").onclick = m.close;
  m.$("#m-ok").onclick = async () => {
    const car = { brand: m.$("#a-brand").value, model: m.$("#a-model").value, year: +m.$("#a-year").value, mileage: +m.$("#a-mil").value, licensePlate: m.$("#a-plate").value, vin: m.$("#a-vin").value };
    try {
      let r;
      if (clientId) { const x = await api("POST", `/api/admin/clients/${clientId}/cars`, car); r = { car: x.car }; }
      else r = await api("POST", "/api/admin/clients", { name: m.$("#n-name").value, clientType: m.$("#n-type").value, phone: m.$("#n-phone").value, email: m.$("#n-email").value || null, car });
      m.close(); toast("Сохранено"); onDone(r);
    } catch (e) { const el = m.$("#m-err"); el.textContent = e.message; el.style.display = "block"; }
  };
}

/* ---------- Карточка заказа ---------- */
let orderTab = "estimate";
async function pageOrder(id) {
  setNav("orders");
  const [d] = await Promise.all([api("GET", `/api/admin/orders/${id}`), getCatalog()]);
  drawOrder(d);
}
function drawOrder(d) {
  const o = d.order, tabs = [["estimate", "Смета"], ["stages", "Этапы и диаграмма Ганта"], ["docs", `Документы (${d.documents.length})`], ["links", "Ссылка для клиента"], ["history", "История"]];
  const acts = { REGISTERED: [["agree", "Согласовать", "primary"], ["cancel", "Отменить", "danger"]], AGREED: [["cancel", "Отменить", "danger"]],
    IN_REPAIR: [["markReady", "Автомобиль готов к выдаче", "ok"], ["cancel", "Отменить", "danger"]], READY: [["handOver", "Передать клиенту и завершить", "ok"], ["returnToRepair", "Вернуть в ремонт", ""]] }[o.status] || [];
  view.innerHTML = `<div class="topline"><div><a href="#/orders" class="small">← К списку</a><h1>${esc(o.number)} ${statusChip(o.status)}</h1></div>
    <div class="row">${acts.map(([ev, l, cls]) => `<button class="btn ${cls}" data-event="${ev}">${l}</button>`).join("")}</div></div>
  <div class="grid g3 mb"><div class="card"><h3>Клиент</h3><b>${esc(d.client.name)}</b><div class="muted">${esc(d.client.phone)}${d.client.email ? "<br>" + esc(d.client.email) : ""}</div></div>
    <div class="card"><h3>Автомобиль</h3><b>${esc(d.car.brand)} ${esc(d.car.model)}, ${d.car.year}</b><div class="muted">${esc(d.car.licensePlate)} · VIN ${esc(d.car.vin)}<br>Пробег ${fmtNum(o.mileageIn ?? d.car.mileage)} км</div></div>
    <div class="card"><h3>Заказ</h3>${esc(o.typeLabel)}<div class="muted">Принят ${fmtDateTime(o.createdAt)}, ${esc(o.adminName)}<br>Срок готовности: <b>${fmtDate(o.plannedEnd)}</b></div></div></div>
  <div class="card mb"><div class="grid g2"><div><h3>Жалоба клиента</h3>${esc(o.complaint) || "—"}</div><div><h3>Предварительный диагноз</h3>${esc(o.preliminaryDiagnosis) || "—"}</div></div></div>
  <div class="card"><div class="tabs">${tabs.map(([k, l]) => `<button class="tab ${orderTab === k ? "active" : ""}" data-tab="${k}">${l}</button>`).join("")}</div><div id="tab-body"></div></div>`;
  $("#tab-body").innerHTML = ({ estimate: tabEstimate, stages: tabStages, docs: tabDocs, links: tabLinks, history: tabHistory })[orderTab](d);
  view.onclick = async e => {
    const t = e.target.closest("[data-tab]"); if (t) { orderTab = t.dataset.tab; return drawOrder(d); }
    const ev = e.target.closest("[data-event]"); if (ev) return act(o.id, () => api("POST", `/api/admin/orders/${o.id}/status`, { event: ev.dataset.event }), "Состояние изменено");
    await tabActions(e, d);
  };
}
async function act(id, fn, msg) { const r = await guard(fn); if (r) { toast(msg); drawOrder(r.order ? r : await api("GET", `/api/admin/orders/${id}`)); } }

function tabEstimate(d) {
  const locked = !["REGISTERED", "AGREED", "IN_REPAIR"].includes(d.order.status), c = catalog;
  return `<div class="table-wrap"><table><thead><tr><th>Наименование</th><th>Тип</th><th class="right">Кол-во</th><th class="right">Цена</th><th class="right">Сумма</th><th></th></tr></thead><tbody>
  ${d.items.map(i => `<tr><td>${esc(i.name)}</td><td class="muted">${esc(i.kind)}</td><td class="right">${fmtNum(i.quantity)}</td><td class="right nowrap">${locked ? fmtMoney(i.unitPrice) : `<button class="btn link" data-price="${i.id}" data-val="${i.unitPrice}">${fmtMoney(i.unitPrice)} ✎</button>`}</td>
    <td class="right nowrap"><b>${fmtMoney(i.total)}</b></td><td>${locked ? "" : `<button class="btn link" data-del="${i.id}" title="Удалить">✕</button>`}</td></tr>`).join("") || `<tr><td colspan="6" class="muted">Смета пуста — добавьте работы и запчасти</td></tr>`}</tbody></table></div>
  <div class="row between mt"><div class="muted">Сумма позиций: ${fmtMoney(d.subtotal)}${o_disc(d)}</div><div style="font-size:20px"><b>Итого: ${fmtMoney(d.order.totalCost)}</b></div></div>
  ${locked ? `<p class="muted small">Смета закрыта для изменений.</p>` : `<hr style="border:none;border-top:1px solid var(--line);margin:16px 0"><div class="grid g3">
    <div><label>Работа из прайс-листа</label><div class="row" style="flex-wrap:nowrap"><select id="add-work">${c.services.map(s => `<option value="${s.id}">${esc(s.name)} — ${fmtMoney(s.price)}</option>`).join("")}</select><input id="add-work-q" type="number" min="1" value="1" style="width:70px"><button class="btn primary" data-addwork>+</button></div></div>
    <div><label>Запчасть</label><div class="row" style="flex-wrap:nowrap"><select id="add-part">${c.parts.map(p => `<option value="${p.id}">${esc(p.name)} (${esc(p.brand || "")}) — ${fmtMoney(p.price)}, на складе ${p.stock}</option>`).join("")}</select><input id="add-part-q" type="number" min="1" value="1" style="width:70px"><button class="btn primary" data-addpart>+</button></div></div>
    <div><label>Скидка на заказ, %</label><div class="row" style="flex-wrap:nowrap"><input id="disc" type="number" min="0" max="100" value="${d.order.discountPercent}"><button class="btn" data-disc>Применить</button></div></div></div>`}`;
}
const o_disc = d => d.order.discountPercent ? ` · скидка ${d.order.discountPercent}%` : "";

function tabStages(d) {
  const mech = catalog.mechanics, editable = !["COMPLETED", "CANCELED"].includes(d.order.status);
  const plan = !d.stages.length && editable ? `<div class="alert info row between"><span>Этапы не сформированы. Их можно создать автоматически по работам сметы.</span>
    <span class="row"><input id="plan-date" type="date" value="${today()}" style="width:150px"><button class="btn primary" data-plan>Сформировать этапы</button></span></div>` : "";
  return `${plan}<h3>Диаграмма Ганта</h3>${renderGantt(d.gantt)}
  <h3 class="mt">Производственные задания</h3><div class="table-wrap"><table><thead><tr><th>№</th><th>Этап</th><th>Механик</th><th>План</th><th>Факт</th><th>Приоритет</th><th>Состояние</th></tr></thead><tbody>
  ${d.stages.map(s => `<tr><td>${s.position}</td><td>${esc(s.name)}<div class="muted small">${s.normHours} н-ч${s.reworkReason ? " · доработка: " + esc(s.reworkReason) : ""}</div></td>
    <td>${editable && s.status !== "DONE" ? `<select data-assign="${s.id}"><option value="">— не назначен —</option>${mech.map(m => `<option value="${m.id}" ${m.id === s.mechanicId ? "selected" : ""}>${esc(m.fullName)}</option>`).join("")}</select>` : esc(s.mechanicName)}</td>
    <td class="nowrap">${editable && s.status !== "DONE" ? `<button class="btn link" data-resched="${s.id}" data-s="${s.plannedStart}" data-e="${s.plannedEnd}" data-p="${s.priority}">${fmtDate(s.plannedStart)} – ${fmtDate(s.plannedEnd)} ✎</button>` : `${fmtDate(s.plannedStart)} – ${fmtDate(s.plannedEnd)}`}</td>
    <td class="nowrap">${s.actualStart ? fmtDateTime(s.actualStart) + (s.actualEnd ? " – " + fmtDateTime(s.actualEnd) : "") : "—"}</td><td>${s.priority}</td>
    <td>${chip(s.overdue && s.status !== "DONE" ? "bad" : s.status, s.overdue && s.status !== "DONE" ? "Просрочен" : s.statusLabel)}</td></tr>
    ${s.comments.length ? `<tr><td></td><td colspan="6" class="small muted">${s.comments.map(c => `💬 ${esc(c.author)}: ${esc(c.text)} ${c.visibleToClient ? "(виден клиенту)" : "(внутренний)"}`).join("<br>")}</td></tr>` : ""}`).join("")}</tbody></table></div>`;
}

function tabDocs(d) {
  return `<div class="table-wrap"><table><thead><tr><th>Документ</th><th>Тип</th><th>Загружен</th><th>Виден клиенту</th></tr></thead><tbody>
  ${d.documents.map(x => `<tr><td><a href="/api/admin/documents/${x.id}/download">📎 ${esc(x.title)}</a><div class="muted small">${esc(x.fileName)}</div></td><td>${esc(x.docType)}</td><td class="nowrap">${fmtDateTime(x.uploadedAt)}<div class="muted small">${esc(x.uploader)}</div></td>
    <td><input type="checkbox" style="width:auto" data-vis="${x.id}" ${x.visibleToClient ? "checked" : ""}></td></tr>`).join("") || `<tr><td colspan="4" class="muted">Документов нет</td></tr>`}</tbody></table></div>
  <h3 class="mt">Загрузить документ</h3><div class="grid g4"><div><label>Файл (PDF, JPG, PNG, DOCX, TXT; до 10 МБ)</label><input type="file" id="doc-file"></div><div><label>Название</label><input id="doc-title"></div>
  <div><label>Тип</label><select id="doc-type">${["Фото повреждений", "Скан документа", "Диагностическая карта", "Спецификация", "Акт", "Другое"].map(t => `<option>${t}</option>`).join("")}</select></div>
  <div><label>&nbsp;</label><label class="row" style="font-weight:500"><input type="checkbox" id="doc-vis" style="width:auto"> Показывать клиенту</label></div></div><button class="btn primary mt" data-upload>Загрузить</button>`;
}

function tabLinks(d) {
  return `<p class="muted">Клиент открывает заказ по ссылке без регистрации. Ссылка показывается один раз при создании; хранится только её хеш. Любой, у кого есть ссылка, видит разрешённые сведения.</p>
  <div class="row mb"><label style="margin:0">Срок действия, дней</label><input id="link-days" type="number" min="1" max="90" value="14" style="width:90px"><button class="btn primary" data-newlink>Создать ссылку</button></div><div id="link-out"></div>
  <table><thead><tr><th>Создана</th><th>Действует до</th><th>Состояние</th><th></th></tr></thead><tbody>${d.links.map(l => `<tr><td>${fmtDateTime(l.createdAt)}</td><td>${fmtDateTime(l.expiresAt)}</td>
    <td>${l.revoked ? chip("bad", "Отозвана") : l.active ? chip("ok", "Действует") : chip("grey", "Истекла")}</td><td>${l.active ? `<button class="btn sm danger" data-revoke="${l.id}">Отозвать</button>` : ""}</td></tr>`).join("") || `<tr><td colspan="4" class="muted">Ссылок ещё нет</td></tr>`}</tbody></table>`;
}
function tabHistory(d) {
  return `<table><thead><tr><th>Время</th><th>Сотрудник</th><th>Изменение</th><th>Было</th><th>Стало</th></tr></thead><tbody>${d.history.map(h => `<tr><td class="nowrap">${fmtDateTime(h.changedAt)}</td><td>${esc(h.userName)}</td><td>${esc(h.changeType)}</td><td>${esc(h.oldValue ?? "")}</td><td>${esc(h.newValue ?? "")}</td></tr>`).join("")}</tbody></table>`;
}

async function tabActions(e, d) {
  const id = d.order.id, B = e.target.closest("button, input[data-vis], select[data-assign]"); if (!B) return;
  const reload = r => r && drawOrder(r);
  if (B.dataset.addwork !== undefined) reload(await guard(() => api("POST", `/api/admin/orders/${id}/items/work`, { serviceId: +$("#add-work").value, quantity: +$("#add-work-q").value })));
  else if (B.dataset.addpart !== undefined) { const r = await guard(() => api("POST", `/api/admin/orders/${id}/items/part`, { partId: +$("#add-part").value, quantity: +$("#add-part-q").value })); if (r) { catalog = null; await getCatalog(); drawOrder(r); } }
  else if (B.dataset.del) { const r = await guard(() => api("DELETE", `/api/admin/orders/${id}/items/${B.dataset.del}`)); if (r) { catalog = null; await getCatalog(); drawOrder(r); } }
  else if (B.dataset.price) { const v = prompt("Новая цена за единицу, ₽ (изменение сохранится в истории):", B.dataset.val); if (v !== null) reload(await guard(() => api("PATCH", `/api/admin/orders/${id}/items/${B.dataset.price}`, { unitPrice: v.replace(",", ".") }))); }
  else if (B.dataset.disc !== undefined) reload(await guard(() => api("POST", `/api/admin/orders/${id}/discount`, { percent: $("#disc").value })));
  else if (B.dataset.plan !== undefined) reload(await guard(() => api("POST", `/api/admin/orders/${id}/stages/plan`, { startDate: $("#plan-date").value })));
  else if (B.dataset.assign && e.type === "click") return;
  else if (B.dataset.resched) {
    const m = modal(`<h2>Сроки этапа</h2><div class="grid g3"><div class="field"><label>Начало</label><input id="r-s" type="date" value="${B.dataset.s}"></div><div class="field"><label>Окончание</label><input id="r-e" type="date" value="${B.dataset.e}"></div>
      <div class="field"><label>Приоритет (1 — высокий)</label><select id="r-p">${[1, 2, 3].map(p => `<option ${+B.dataset.p === p ? "selected" : ""}>${p}</option>`).join("")}</select></div></div><div class="row"><button class="btn primary" id="r-ok">Сохранить</button><button class="btn" id="r-c">Отмена</button></div>`);
    m.$("#r-c").onclick = m.close; m.$("#r-ok").onclick = async () => { const r = await guard(() => api("PATCH", `/api/admin/stages/${B.dataset.resched}`, { plannedStart: m.$("#r-s").value, plannedEnd: m.$("#r-e").value, priority: +m.$("#r-p").value })); if (r) { m.close(); drawOrder(r); } };
  }
  else if (B.dataset.upload !== undefined) {
    const f = $("#doc-file").files[0]; if (!f) return toast("Выберите файл", true);
    const fd = new FormData(); fd.append("file", f); fd.append("title", $("#doc-title").value || f.name); fd.append("docType", $("#doc-type").value); fd.append("visible", $("#doc-vis").checked ? "1" : "0");
    reload(await guard(() => api("POST", `/api/admin/orders/${id}/documents`, fd)));
  }
  else if (B.dataset.vis) { await guard(() => api("PATCH", `/api/admin/documents/${B.dataset.vis}`, { visible: B.checked })); toast(B.checked ? "Документ виден клиенту" : "Документ скрыт от клиента"); }
  else if (B.dataset.newlink !== undefined) {
    const r = await guard(() => api("POST", `/api/admin/orders/${id}/links`, { days: +$("#link-days").value })); if (!r) return;
    $("#link-out").innerHTML = `<div class="alert ok"><b>Ссылка создана</b> (действует до ${fmtDate(r.expiresAt)}). Скопируйте её сейчас — повторно она не отображается.<div class="row mt"><input readonly id="link-url" value="${esc(r.url)}" class="grow"><button class="btn" id="copy-link">Копировать</button></div></div>`;
    $("#copy-link").onclick = () => { navigator.clipboard?.writeText(r.url); toast("Ссылка скопирована"); };
    d.links.unshift({ id: 0, createdAt: "", expiresAt: r.expiresAt, revoked: false, active: true });
  }
  else if (B.dataset.revoke) { if (await guard(() => api("DELETE", `/api/admin/links/${B.dataset.revoke}`))) { toast("Ссылка отозвана"); drawOrder(await api("GET", `/api/admin/orders/${id}`)); } }
}
document.addEventListener("change", async e => {
  const s = e.target.closest("select[data-assign]"); if (!s || !s.value) return;
  const m = location.hash.match(/order\/(\d+)/); if (!m) return;
  const r = await guard(() => api("PATCH", `/api/admin/stages/${s.dataset.assign}`, { mechanicId: +s.value }));
  if (r) { toast("Механик назначен"); drawOrder(r); }
});

/* ---------- Клиенты, записи, отчёты, справочники ---------- */
async function pageClients() {
  setNav("clients");
  view.innerHTML = `<div class="topline"><h1>Клиенты и автомобили</h1><button class="btn primary" id="cl-new">➕ Новый клиент</button></div><div class="card"><div class="field"><input id="cl-q" placeholder="Поиск: ФИО, телефон, ГРЗ, VIN"></div><div class="table-wrap"><table><thead><tr><th>Клиент</th><th>Категория</th><th>Контакты</th><th>Автомобили</th></tr></thead><tbody id="cl-body"></tbody></table></div></div>`;
  const load = async () => { const r = await api("GET", "/api/admin/clients?q=" + encodeURIComponent($("#cl-q").value));
    $("#cl-body").innerHTML = r.clients.map(c => `<tr><td><b>${esc(c.name)}</b></td><td>${c.clientType === "COMPANY" ? "Юр. лицо" : "Физ. лицо"}</td><td>${esc(c.phone)}<div class="muted small">${esc(c.email || "")}</div></td>
      <td>${c.cars.map(a => `<div>🚗 ${esc(a.brand)} ${esc(a.model)} ${a.year} · <b>${esc(a.licensePlate)}</b> <span class="muted small">VIN ${esc(a.vin)}</span></div>`).join("")}<button class="btn link" data-addcar="${c.id}">+ автомобиль</button></td></tr>`).join(""); };
  let t; $("#cl-q").addEventListener("input", () => { clearTimeout(t); t = setTimeout(load, 250); });
  $("#cl-new").onclick = () => clientModal(load); $("#cl-body").addEventListener("click", e => { const b = e.target.closest("[data-addcar]"); if (b) clientModal(load, +b.dataset.addcar); });
  await load();
}
async function pageBookings() {
  setNav("bookings"); const r = await api("GET", `/api/admin/bookings?from=${today()}`);
  view.innerHTML = `<div class="topline"><h1>Онлайн-записи на сервис</h1></div><div class="card"><div class="table-wrap"><table><thead><tr><th>Дата и время</th><th>Пост</th><th>Клиент</th><th>Телефон</th><th>Автомобиль</th><th>Услуга</th><th>Состояние</th></tr></thead><tbody>
  ${r.bookings.filter(b => b.status === "ACTIVE").map(b => `<tr><td class="nowrap"><b>${fmtDate(b.slotStart)} ${b.slotStart ? b.slotStart.slice(11, 16) : ""}</b></td><td>${b.post ?? ""}</td><td>${esc(b.clientName)}</td><td class="nowrap">${esc(b.phone)}</td><td>${esc(b.carInfo)}</td><td>${esc(b.serviceType)}</td><td>${chip("ok", "Подтверждена")}</td></tr>`).join("") || `<tr><td colspan="7" class="muted">Предстоящих записей нет</td></tr>`}</tbody></table></div></div>`;
}
async function pageReports() {
  setNav("reports"); const first = today().slice(0, 8) + "01";
  view.innerHTML = `<div class="topline"><h1>Отчётность</h1><div class="row"><input type="date" id="rp-from" value="${first}" style="width:160px"><input type="date" id="rp-to" value="${today()}" style="width:160px"><button class="btn primary" id="rp-go">Показать</button></div></div><div id="rp-body"></div>`;
  const load = async () => { const r = await api("GET", `/api/admin/reports?from=${$("#rp-from").value}&to=${$("#rp-to").value}`), p = r.planVsFact, mx = Math.max(1, ...r.mechanicLoad.map(m => Math.max(m.plannedHours, m.doneHours)));
    $("#rp-body").innerHTML = `<div class="grid g4 mb"><div class="card kpi"><span class="v">${p.completed}</span><span class="l">Этапов завершено за период</span></div><div class="card kpi"><span class="v">${p.onTimePercent}%</span><span class="l">Завершено в срок</span></div>
    <div class="card kpi"><span class="v">${p.avgDeviationDays > 0 ? "+" : ""}${p.avgDeviationDays}</span><span class="l">Среднее отклонение от плана, дн.</span></div><div class="card kpi ${r.overdue.some(x => x.status !== "DONE") ? "warnk" : ""}"><span class="v">${r.overdue.filter(x => x.status !== "DONE").length}</span><span class="l">Просрочено сейчас</span></div></div>
    <div class="card mb"><h2>Загрузка механиков</h2><div class="table-wrap"><table><thead><tr><th>Механик</th><th>Специализация</th><th style="width:30%">Нормо-часы: план / выполнено</th><th>В работе</th><th>В очереди</th><th>Просрочено</th></tr></thead><tbody>${r.mechanicLoad.map(m => `<tr><td><b>${esc(m.fullName)}</b></td><td class="muted">${esc(m.specialization)}</td>
      <td><div class="bar-track" style="margin-bottom:4px"><div class="bar-fill" style="width:${m.plannedHours * 100 / mx}%;background:#b9c3d8"></div></div><div class="bar-track"><div class="bar-fill" style="width:${m.doneHours * 100 / mx}%;background:var(--ok)"></div></div><span class="small muted">${m.plannedHours} / ${m.doneHours} ч</span></td><td>${m.inProgress}</td><td>${m.queued}</td><td>${m.overdue ? chip("bad", m.overdue) : "0"}</td></tr>`).join("")}</tbody></table></div></div>
    <div class="grid g2" style="align-items:start"><div class="card"><h2>Просроченные работы</h2><table><thead><tr><th>Заказ</th><th>Этап</th><th>Механик</th><th>План</th><th>Дней</th></tr></thead><tbody>${r.overdue.slice(0, 15).map(x => `<tr><td><a href="#/order/${x.orderId}">${esc(x.orderNumber)}</a></td><td>${esc(x.name)}${x.status === "DONE" ? " " + chip("grey", "сдан") : ""}</td><td>${esc(x.mechanic || "—")}</td><td>${fmtDate(x.plannedEnd)}</td><td>${x.delayDays}</td></tr>`).join("") || `<tr><td colspan="5" class="muted">Нет</td></tr>`}</tbody></table></div>
    <div class="card"><h2>Завершённые работы</h2><table><thead><tr><th>Заказ</th><th>Этап</th><th>Механик</th><th>Факт</th><th>Откл.</th></tr></thead><tbody>${r.completed.slice(0, 15).map(x => `<tr><td>${esc(x.orderNumber)}</td><td>${esc(x.name)}</td><td>${esc(x.mechanic || "—")}</td><td>${fmtDate(x.actualEnd)}</td><td>${x.deviationDays > 0 ? chip("warn", "+" + x.deviationDays) : x.deviationDays}</td></tr>`).join("") || `<tr><td colspan="5" class="muted">Нет</td></tr>`}</tbody></table></div></div>`; };
  $("#rp-go").onclick = load; await load();
}
async function pageCatalog() {
  setNav("catalog"); const c = await getCatalog();
  view.innerHTML = `<div class="topline"><h1>Прайс-лист и склад</h1></div><div class="grid g2" style="align-items:start"><div class="card"><h2>Работы (${c.services.length})</h2><div class="table-wrap" style="max-height:640px;overflow:auto"><table><thead><tr><th>Код</th><th>Работа</th><th class="right">Цена</th><th class="right">Н-ч</th></tr></thead><tbody>${c.services.map(s => `<tr><td class="muted">${esc(s.code)}</td><td>${esc(s.name)}<div class="muted small">${esc(s.category)}</div></td><td class="right nowrap">${fmtMoney(s.price)}</td><td class="right">${s.normHours}</td></tr>`).join("")}</tbody></table></div></div>
  <div class="card"><h2>Запчасти (${c.parts.length})</h2><div class="table-wrap" style="max-height:640px;overflow:auto"><table><thead><tr><th>Артикул</th><th>Наименование</th><th class="right">Цена</th><th class="right">Остаток</th></tr></thead><tbody>${c.parts.map(p => `<tr><td class="muted">${esc(p.article)}</td><td>${esc(p.name)}<div class="muted small">${esc(p.brand || "")}</div></td><td class="right nowrap">${fmtMoney(p.price)}</td><td class="right">${p.stock <= 3 ? chip("warn", p.stock) : p.stock}</td></tr>`).join("")}</tbody></table></div></div></div>`;
}

/* ---------- маршрутизатор ---------- */
async function route() {
  const h = location.hash || "#/dashboard", parts = h.slice(2).split("/");
  try {
    if (parts[0] === "orders" && parts[1] === "new") await pageNewOrder();
    else if (parts[0] === "orders") await pageOrders();
    else if (parts[0] === "order") await pageOrder(+parts[1]);
    else if (parts[0] === "clients") await pageClients();
    else if (parts[0] === "bookings") await pageBookings();
    else if (parts[0] === "reports") await pageReports();
    else if (parts[0] === "catalog") await pageCatalog();
    else await pageDashboard();
  } catch (e) { if (e.message !== "unauthorized") view.innerHTML = `<div class="alert bad">${esc(e.message)}</div>`; }
}
$("#logout").addEventListener("click", logout);
window.addEventListener("hashchange", route);
(async () => { const u = await loadSession(); if (u.role !== "ADMIN") { location.href = "/mechanic"; return; }
  $("#who").innerHTML = `<b>${esc(u.fullName)}</b><div class="muted small" style="color:#9fb0d6">Мастер-приёмщик</div>`; route(); })();
