/* Публичная страница: онлайн-запись на сервис (новая функция), открытие заказа по ссылке, отмена записи. */
const types = JSON.parse($("#pub").dataset.types);
$("#f-type").innerHTML = types.map(t => `<option>${esc(t)}</option>`).join("");
const state = { date: null, time: null };
const WD = ["вс", "пн", "вт", "ср", "чт", "пт", "сб"];

function buildDates() {
  const box = $("#dates"); let html = "";
  const now = new Date();
  for (let i = 0; i < 14; i++) {
    const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() + i);
    const iso = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    html += `<button class="dbtn" data-date="${iso}" ${d.getDay() === 0 ? "disabled" : ""}><small>${WD[d.getDay()]}</small><b>${d.getDate()}</b><small>${d.toLocaleString("ru-RU", { month: "short" })}</small></button>`;
  }
  box.innerHTML = html;
  box.addEventListener("click", e => { const b = e.target.closest(".dbtn"); if (b && !b.disabled) selectDate(b.dataset.date); });
  const first = $(".dbtn:not(:disabled)", box); if (first) selectDate(first.dataset.date);
}

async function selectDate(date) {
  state.date = date; state.time = null; updateChosen();
  $$(".dbtn").forEach(b => b.classList.toggle("active", b.dataset.date === date));
  const r = await guard(() => api("GET", `/api/public/slots?date=${date}`)); if (!r) return;
  const free = r.slots.filter(s => s.free > 0).length;
  $("#slotHint").textContent = free ? `— свободно ${free} из ${r.slots.length}` : "— на эту дату свободного времени нет";
  $("#slots").innerHTML = r.slots.map(s => s.free > 0
    ? `<button class="slot" data-time="${s.time}">${s.time}<small>свободно: ${s.free}</small></button>`
    : `<button class="slot busy" disabled>${s.time}<small>занято</small></button>`).join("");
}
$("#slots").addEventListener("click", e => {
  const b = e.target.closest(".slot"); if (!b || b.disabled) return;
  state.time = b.dataset.time; $$(".slot").forEach(x => x.classList.toggle("active", x === b)); updateChosen();
});
function updateChosen() {
  const ok = state.date && state.time;
  $("#book").disabled = !ok;
  $("#chosen").textContent = ok ? `Выбрано: ${state.date.split("-").reverse().join(".")} в ${state.time}` : "Выберите дату и время";
}
$("#book").addEventListener("click", async () => {
  const err = $("#formErr"); err.style.display = "none";
  try {
    const r = await api("POST", "/api/public/book", { date: state.date, time: state.time, name: $("#f-name").value, phone: $("#f-phone").value,
      car: $("#f-car").value, serviceType: $("#f-type").value, comment: $("#f-comment").value });
    $("#formCard").style.display = "none";
    const done = $("#doneCard"); done.style.display = "block";
    done.innerHTML = `<div class="alert ok"><b>Вы записаны!</b></div>
      <p><b>${fmtDate(r.slotStart)}</b> в <b>${r.slotStart.slice(11, 16)}</b>, пост № ${r.post}<br>${esc(r.booking.carInfo)} · ${esc(r.booking.serviceType)}</p>
      <p class="muted small">Мы позвоним по номеру ${esc(r.booking.phone)} для подтверждения. Сохраните код отмены записи:</p>
      <div class="field"><input readonly value="${esc(r.cancelToken)}" id="codeOut"></div><button class="btn" id="again">Новая запись</button>`;
    $("#again").addEventListener("click", () => location.reload());
  } catch (e) { err.textContent = e.message; err.style.display = "block"; if (e.code === "slot-taken") selectDate(state.date); }
});
$("#openLink").addEventListener("click", () => {
  const v = $("#linkInput").value.trim(); const m = v.match(/\/o\/([^/?#\s]+)/); const token = m ? m[1] : v;
  if (!token) return toast("Вставьте ссылку на заказ", true); location.href = "/o/" + encodeURIComponent(token);
});
$("#cancelBtn").addEventListener("click", async () => {
  const r = await guard(() => api("POST", "/api/public/cancel", { cancelToken: $("#cancelCode").value.trim() }));
  if (r) { toast("Запись отменена, время освобождено"); $("#cancelCode").value = ""; if (state.date) selectDate(state.date); }
});
buildDates();
