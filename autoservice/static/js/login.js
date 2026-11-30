async function doLogin() {
  const err = $("#err"); err.style.display = "none";
  try {
    const r = await api("POST", "/api/login", { login: $("#login").value, password: $("#password").value });
    location.href = r.redirect;
  } catch (e) { err.textContent = e.message; err.style.display = "block"; }
}
$("#go").addEventListener("click", doLogin);
$("#password").addEventListener("keydown", e => { if (e.key === "Enter") doLogin(); });
