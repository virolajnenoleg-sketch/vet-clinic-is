/* Рабочее место механика: канбан-доска назначенных этапов. */
let tasks = [], mech = null, filter = "";

function card(t) {
  const over = t.overdue && t.status !== "DONE";
  const acts = [];
  if (t.status === "NOT_STARTED" || t.status === "REWORK") acts.push(`<button class="btn sm primary" data-act="start" data-id="${t.id}">▶ Начать</button>`);
  if (t.status === "IN_PROGRESS") acts.push(`<button class="btn sm ok" data-act="complete" data-id="${t.id}">✔ Завершить</button>`, `<button class="btn sm danger" data-act="rework" data-id="${t.id}">↩ На доработку</button>`);
  if (t.status !== "DONE") acts.push(`<button class="btn sm" data-act="comment" data-id="${t.id}">💬 Комментарий</button>`);
  const last = t.comments.length ? `<div class="small mt" style="background:#f6f8fc;padding:6px 8px;border-radius:8px">💬 ${esc(t.comments[t.comments.length - 1].text)}</div>` : "";
  return `<div class="kcard ${t.status}${over ? " overdue" : ""}"><div class="t">${esc(t.name)}</div>
  <div class="m"><a href="#" data-act="order" data-order="${t.orderId}">${esc(t.orderNumber)}</a> · ${esc(t.carTitle)}</div>
  <div class="m">План: ${fmtDate(t.plannedStart)} – ${fmtDate(t.plannedEnd)} · ${t.normHours} н-ч · приоритет ${t.priority}</div>
  <div class="mt">${over ? chip("bad", "Просрочен") + " " : ""}${t.status === "REWORK" ? chip("warn", "Доработка") + `<div class="small">${esc(t.reworkReason)}</div>` : ""}</div>${last}
  <div class="acts">${acts.join("")}</div></div>`;
}

function draw() {
  const shown = tasks.filter(t => !filter || (filter === "overdue" ? t.overdue && t.status !== "DONE" : t.status === filter));
  const cols = [["NOT_STARTED", "Ожидает"], ["IN_PROGRESS", "В работе"], ["REWORK", "Требует доработки"], ["DONE", "Завершено"]];
  const chips = [["", "Все"], ["IN_PROGRESS", "В работе"], ["NOT_STARTED", "Ожидает"], ["overdue", "Просроченные"]]
    .map(([v, l]) => `<button class="btn sm ${filter === v ? "primary" : ""}" data-filter="${v}">${l}</button>`).join(" ");
  $("#view").innerHTML = `<div class="row between mb"><div><h1>${esc(mech.fullName)}</h1><div class="muted">${esc(mech.specialization)} · назначено заданий: ${tasks.length}</div></div><div class="row">${chips}</div></div>
  <div class="kanban">${cols.map(([s, l]) => { const list = shown.filter(t => t.status === s);
    return `<div class="kcol"><h3>${l} <span class="muted">${list.length}</span></h3>${list.map(card).join("") || `<div class="muted small" style="padding:10px">Нет заданий</div>`}</div>`; }).join("")}</div>`;
}

async function reload() { const r = await api("GET", "/api/mechanic/tasks"); tasks = r.tasks; mech = r.mechanic; draw(); }

function ask(title, label, withVisible) {
  return new Promise(res => {
    const m = modal(`<h2>${title}</h2><div class="field"><label>${label}</label><textarea id="m-text"></textarea></div>
      ${withVisible ? `<label class="row" style="font-weight:500"><input type="checkbox" id="m-vis" style="width:auto"> Показывать клиенту (по умолчанию комментарий внутренний)</label>` : ""}
      <div class="row mt"><button class="btn primary" id="m-ok">Сохранить</button><button class="btn" id="m-cancel">Отмена</button></div>`);
    m.$("#m-cancel").onclick = () => { m.close(); res(null); };
    m.$("#m-ok").onclick = () => { const v = { text: m.$("#m-text").value, visible: withVisible && m.$("#m-vis").checked }; m.close(); res(v); };
  });
}

async function showOrder(id) {
  const o = await guard(() => api("GET", `/api/mechanic/orders/${id}`)); if (!o) return;
  modal(`<h2>${esc(o.number)} · ${esc(o.typeLabel)}</h2><p><b>${esc(o.car.brand)} ${esc(o.car.model)}</b>, ${o.car.year} г., ${esc(o.car.licensePlate)}<br><span class="muted">VIN ${esc(o.car.vin)} · пробег ${fmtNum(o.car.mileage)} км</span></p>
    <h3>Жалоба клиента</h3><p>${esc(o.complaint) || "—"}</p><h3>Предварительный диагноз</h3><p>${esc(o.diagnosis) || "—"}</p>
    <h3>Документы</h3>${o.documents.map(d => `<div><a href="/api/admin/documents/${d.id}/download">📎 ${esc(d.title)}</a> <span class="muted small">${esc(d.docType)}</span></div>`).join("") || `<div class="muted">Нет документов</div>`}`);
}

document.addEventListener("click", async e => {
  const f = e.target.closest("[data-filter]"); if (f) { filter = f.dataset.filter; return draw(); }
  const b = e.target.closest("[data-act]"); if (!b) return; e.preventDefault();
  const id = b.dataset.id, act = b.dataset.act;
  if (act === "order") return showOrder(b.dataset.order);
  if (act === "start") { if (await guard(() => api("POST", `/api/mechanic/stages/${id}/start`))) toast("Этап начат"); }
  if (act === "complete") { const r = await guard(() => api("POST", `/api/mechanic/stages/${id}/complete`)); if (r) toast(r.allDone ? "Все этапы заказа выполнены — администратор оформит выдачу" : "Этап завершён"); }
  if (act === "rework") { const v = await ask("Отправить на доработку", "Причина (обязательно)", false); if (!v) return; if (await guard(() => api("POST", `/api/mechanic/stages/${id}/rework`, { reason: v.text }))) toast("Этап отправлен на доработку"); }
  if (act === "comment") { const v = await ask("Комментарий к этапу", "Текст комментария", true); if (!v) return; if (await guard(() => api("POST", `/api/mechanic/stages/${id}/comments`, { text: v.text, visibleToClient: v.visible }))) toast("Комментарий добавлен"); }
  await guard(reload);
});
$("#logout").addEventListener("click", logout);
(async () => { const u = await loadSession(); $("#who").textContent = u.fullName; await guard(reload); setInterval(() => guard(reload), 30000); })();
