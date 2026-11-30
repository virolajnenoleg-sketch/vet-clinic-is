/* Клиентская страница заказа по индивидуальной ссылке: только просмотр, автообновление раз в 10 секунд. */
const token = $("#pub").dataset.token;
let lastStamp = "";

function render(d) {
  const readyBanner = d.readyForPickup ? `<div class="banner ready">✅ Автомобиль готов к выдаче. Ждём вас в автосервисе!</div>` : "";
  const done = d.gantt.stages.filter(s => s.status === "DONE").length, total = d.gantt.stages.length;
  const pct = total ? Math.round(done * 100 / total) : 0;
  $("#view").innerHTML = `${readyBanner}
  <div class="card mb"><div class="row between"><div><h1>Заказ-наряд ${esc(d.number)}</h1><div class="muted">${esc(d.typeLabel)} · ${esc(d.car)} · гос. номер ${esc(d.plateMasked)}</div></div>
    <div>${chip(d.status, d.statusLabel)}</div></div>
    <div class="grid g4 mt"><div class="kpi"><span class="l">Принят</span><span class="v" style="font-size:18px">${fmtDate(d.createdAt)}</span></div>
    <div class="kpi"><span class="l">Согласованный срок</span><span class="v" style="font-size:18px">${fmtDate(d.plannedEnd)}</span></div>
    <div class="kpi"><span class="l">Выполнено этапов</span><span class="v" style="font-size:18px">${done} из ${total}</span><div class="progress"><i style="width:${pct}%"></i></div></div>
    <div class="kpi"><span class="l">Стоимость</span><span class="v" style="font-size:18px">${fmtMoney(d.totalCost)}</span></div></div></div>
  <div class="card mb"><h2>Ход ремонта</h2>${renderGantt(d.gantt)}</div>
  <div class="grid g2" style="align-items:start">
    <div class="card"><h2>Состав заказа</h2><div class="table-wrap"><table><thead><tr><th>Позиция</th><th>Тип</th><th class="right">Кол-во</th><th class="right">Сумма</th></tr></thead><tbody>
      ${d.items.map(i => `<tr><td>${esc(i.name)}</td><td class="muted">${esc(i.kind)}</td><td class="right">${fmtNum(i.quantity)}</td><td class="right nowrap">${fmtMoney(i.total)}</td></tr>`).join("") || `<tr><td colspan="4" class="muted">Смета ещё не сформирована</td></tr>`}
      </tbody></table></div>${d.discountPercent ? `<p class="muted small">Скидка: ${d.discountPercent}%</p>` : ""}<p class="right"><b>Итого: ${fmtMoney(d.totalCost)}</b></p></div>
    <div class="card"><h2>Комментарии мастеров</h2>${d.comments.length ? d.comments.map(c => `<div class="mb"><div class="small muted">${esc(c.stage)} · ${fmtDateTime(c.createdAt)}</div>${esc(c.text)}</div>`).join("") : `<div class="muted">Пока нет комментариев</div>`}
      <h2 class="mt">Документы</h2>${d.documents.length ? d.documents.map(x => `<div><a href="/api/public/order/${encodeURIComponent(token)}/documents/${x.id}">📎 ${esc(x.title)}</a> <span class="muted small">${esc(x.docType)} · ${fmtDate(x.uploadedAt)}</span></div>`).join("") : `<div class="muted">Нет доступных документов</div>`}</div>
  </div>
  <div class="card mt"><h2>История выполнения</h2>${d.history.map(h => `<div class="row" style="padding:5px 0;border-bottom:1px solid #eef1f6"><span class="muted small nowrap" style="width:120px">${fmtDateTime(h.changedAt)}</span><b>${esc(h.title)}</b><span class="muted">${esc(h.text)}</span></div>`).join("") || `<div class="muted">Записей нет</div>`}</div>
  <p class="muted small mt">Страница только для просмотра. Последнее изменение: ${fmtDateTime(d.lastChange)} · ссылка действует до ${fmtDate(d.linkExpiresAt)}. Любой, у кого есть ссылка, видит эти сведения — не публикуйте её.</p>`;
}

async function load() {
  try {
    const d = await api("GET", `/api/public/order/${encodeURIComponent(token)}`);
    const stamp = d.lastChange + d.status + d.gantt.today;
    if (stamp !== lastStamp) { lastStamp = stamp; render(d); }
  } catch (e) {
    $("#view").innerHTML = `<div class="card" style="max-width:520px;margin:60px auto;text-align:center"><div style="font-size:42px">🔒</div><h2>Доступ к заказу невозможен</h2>
      <p class="muted">Ссылка недействительна, просрочена или отозвана. Обратитесь в автосервис, чтобы получить новую.</p><a class="btn" href="/">На главную</a></div>`;
    clearInterval(timer);
  }
}
load(); const timer = setInterval(load, 10000);
