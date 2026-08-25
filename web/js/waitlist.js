(function () {
  const form = document.getElementById("waitlist-form");
  const status = document.getElementById("waitlist-status");
  const teamSelect = document.getElementById("team");
  if (!form) return;

  if (teamSelect && window.NHL_TEAMS) {
    const teams = [...window.NHL_TEAMS].sort((a, b) => a.name.localeCompare(b.name, "en"));
    for (const team of teams) {
      const option = document.createElement("option");
      option.value = team.abbrev;
      option.textContent = team.name;
      teamSelect.appendChild(option);
    }
  }

  const endpoint = (window.NHL_SITE && window.NHL_SITE.waitlistEndpoint) || "/api/waitlist";

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    status.hidden = false;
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
        "Не удалось отправить заявку. Напишите в Telegram: <a href=\"https://t.me/DenisLll\">@DenisLll</a>.";
      status.className = "note warn";
    }
  });
})();
