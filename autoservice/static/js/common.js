/* Общие функции: запросы к API, форматирование, уведомления, диаграмма Ганта. */
window.CSRF = "";
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
const fmtMoney = v => new Intl.NumberFormat("ru-RU", { style: "currency", currency: "RUB", maximumFractionDigits: 2 }).format(+v || 0);
const fmtNum = v => new Intl.NumberFormat("ru-RU").format(+v || 0);
function fmtDate(s) { if (!s) return "—"; const [y, m, d] = s.slice(0, 10).split("-"); return `${d}.${m}.${y}`; }
function fmtDateTime(s) { return s ? `${fmtDate(s)} ${s.slice(11, 16)}` : "—"; }
const STATUS = { REGISTERED: "Зарегистрирован", AGREED: "Согласован", IN_REPAIR: "В ремонте", READY: "Готов к выдаче", COMPLETED: "Завершён", CANCELED: "Отменён" };
const STAGE = { NOT_STARTED: "Не начат", IN_PROGRESS: "Выполняется", DONE: "Завершён", REWORK: "Требует доработки" };
const chip = (cls, text) => `<span class="chip ${esc(cls)}">${esc(text)}</span>`;

async function api(method, url, data) {
  const opts = { method, headers: {}, credentials: "same-origin" };
  if (window.CSRF) opts.headers["X-CSRF-Token"] = window.CSRF;
  if (data instanceof FormData) opts.body = data;
  else if (data !== undefined) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(data); }
  const resp = await fetch(url, opts);
  let json = {};
  try { json = await resp.json(); } catch (e) { /* пустой ответ */ }
  if (resp.status === 401 && !url.includes("/api/login") && !url.startsWith("/api/public")) { location.href = "/login"; throw new Error("unauthorized"); }
  if (!resp.ok) { const err = new Error(json.error?.message || "Ошибка запроса"); err.code = json.error?.code; err.status = resp.status; throw err; }
  return json;
}

function toast(text, bad = false) {
  let box = $("#toast");
  if (!box) { box = document.createElement("div"); box.id = "toast"; document.body.appendChild(box); }
  const t = document.createElement("div"); t.className = "toast" + (bad ? " bad" : ""); t.textContent = text;
  box.appendChild(t); setTimeout(() => t.remove(), 4200);
}
async function guard(fn) { try { return await fn(); } catch (e) { if (e.message !== "unauthorized") toast(e.message, true); return null; } }

function modal(html, wide = false) {
  const back = document.createElement("div"); back.className = "modal-back";
  back.innerHTML = `<div class="modal ${wide ? "wide" : ""}">${html}</div>`;
  back.addEventListener("mousedown", e => { if (e.target === back) back.remove(); });
  document.body.appendChild(back);
  return { el: back, close: () => back.remove(), $: s => $(s, back) };
}

/* ---------- Диаграмма Ганта ---------- */
const DAY_MS = 86400000;
function parseDay(s) { const [y, m, d] = s.split("-").map(Number); return Date.UTC(y, m - 1, d); }
function renderGantt(g, opts = {}) {
  if (!g.stages.length) return `<div class="muted">Этапы работ ещё не сформированы.</div>`;
  const start = parseDay(g.start), end = parseDay(g.end), days = Math.round((end - start) / DAY_MS) + 1;
  const W = opts.dayWidth || 34, left = d => Math.round((parseDay(d) - start) / DAY_MS) * W;
  const width = (a, b) => (Math.round((parseDay(b) - parseDay(a)) / DAY_MS) + 1) * W - 3;
  const names = ["вс", "пн", "вт", "ср", "чт", "пт", "сб"];
  let head = "";
  for (let i = 0; i < days; i++) {
    const t = new Date(start + i * DAY_MS), iso = t.toISOString().slice(0, 10);
    const cls = (t.getUTCDay() === 0 ? " sun" : "") + (iso === g.today ? " today" : "");
    head += `<div class="g-day${cls}" style="width:${W}px">${String(t.getUTCDate()).padStart(2, "0")}<br>${names[t.getUTCDay()]}</div>`;
  }
  const todayX = left(g.today) + W / 2;
  const rows = g.stages.map(s => {
    const plan = `<div class="g-bar g-plan" style="left:${left(s.plannedStart)}px;width:${width(s.plannedStart, s.plannedEnd)}px" title="План: ${fmtDate(s.plannedStart)} – ${fmtDate(s.plannedEnd)}"></div>`;
    let fact = "";
    if (s.actualStart && s.actualEnd) {
      const a = s.actualStart, b = s.actualEnd < a ? a : s.actualEnd;
      fact = `<div class="g-bar g-fact ${s.visualState}" style="left:${left(a)}px;width:${width(a, b)}px" title="Факт: ${fmtDate(a)} – ${fmtDate(b)}${s.status === "IN_PROGRESS" ? " (выполняется)" : ""}"></div>`;
    }
    const who = s.mechanic ? `<div class="muted small">${esc(s.mechanic)}</div>` : "";
    const label = `<div class="g-label"><b>${s.position}. ${esc(s.name)}</b>${who}<div>${chip(s.overdue && s.status !== "DONE" ? "bad" : s.status, s.overdue && s.status !== "DONE" ? "Просрочен" : s.statusLabel)}${s.overdue && s.status === "DONE" ? " " + chip("warn", "Сдан позже плана") : ""}</div></div>`;
    return `<div class="g-row">${label}<div class="g-track" style="width:${days * W}px">${plan}${fact}<div class="g-todayline" style="left:${todayX}px"></div></div></div>`;
  }).join("");
  return `<div class="gantt"><div class="g-head"><div class="g-label">${esc(g.car)}</div><div class="g-days" style="width:${days * W}px">${head}</div></div>${rows}</div>
  <div class="legend"><span><i style="background:repeating-linear-gradient(135deg,#d4dbe9 0 4px,#e6ebf4 4px 8px);border:1px solid #b9c3d8"></i>План</span>
  <span><i style="background:var(--ok)"></i>Завершён</span><span><i style="background:var(--info)"></i>Выполняется</span>
  <span><i style="background:var(--bad)"></i>Просрочен</span><span><i style="background:var(--warn)"></i>Доработка</span><span><i style="background:var(--grey)"></i>Не начат</span>
  <span><i style="background:#ff8a00;width:3px"></i>Сегодня</span></div>`;
}

async function loadSession() {
  const me = await api("GET", "/api/me"); window.CSRF = me.csrf; return me.user;
}
async function logout() { await api("POST", "/api/logout"); location.href = "/login"; }
