(function () {
  const form = document.getElementById("waitlist-form");
  const status = document.getElementById("waitlist-status");
  if (!form) return;

  const endpoint = (window.NHL_SITE && window.NHL_SITE.waitlistEndpoint) || "/api/waitlist";

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    status.textContent = "Отправляем заявку…";
    status.className = "note";

    const data = new FormData(form);
    const payload = Object.fromEntries(data.entries());
    payload.source = "landing";
    payload.created_at = new Date().toISOString();

    try {
      const response = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(payload),
      });
      if (!response.ok) throw new Error("bad status");
      window.location.href = "thanks.html";
    } catch (error) {
      status.innerHTML =
        "Локальный приём заявок не запущен. Запустите <code>python scripts/waitlist_server.py</code> или напишите в Telegram: <a href=\"https://t.me/DenisLll\">@DenisLll</a>.";
      status.className = "note warn";
    }
  });
})();
