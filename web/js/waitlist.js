(function () {
  const form = document.getElementById("waitlist-form");
  const status = document.getElementById("waitlist-status");
  const teamSelect = document.getElementById("team");
  const consent = form && form.querySelector('input[name="consent"]');
  const submit = document.getElementById("waitlist-submit");
  if (!form) return;

  function syncSubmit() {
    if (!submit || !consent) return;
    submit.disabled = !consent.checked;
  }
  syncSubmit();
  if (consent) consent.addEventListener("change", syncSubmit);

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

  function checkedValues(name) {
    return [...form.querySelectorAll('input[name="' + name + '"]:checked')].map(function (input) {
      return input.value;
    });
  }

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    status.hidden = false;
    status.className = "note";

    const follow = checkedValues("follow");
    const job = checkedValues("job");
    if (!follow.length || !job.length) {
      status.textContent = "Отметьте хотя бы один вариант в каждом блоке опроса.";
      status.className = "note warn";
      return;
    }
    if (!consent || !consent.checked) {
      status.textContent = "Нужно согласие на обработку персональных данных.";
      status.className = "note warn";
      return;
    }

    status.textContent = "Отправляем заявку…";

    const data = new FormData(form);
    const payload = Object.fromEntries(data.entries());
    payload.follow = follow.join("; ");
    payload.job = job.join("; ");
    payload.consent = "1";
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
