(function (root) {
  "use strict";

  const TIME_ZONE = "Europe/Helsinki";
  const STATUS_LABELS = {
    SCHEDULED: "Запланирован",
    TIMED: "Время подтверждено",
    IN_PLAY: "Идёт матч",
    PAUSED: "Перерыв",
    FINISHED: "Завершён",
    POSTPONED: "Перенесён",
    SUSPENDED: "Приостановлен",
    CANCELLED: "Отменён",
    AWARDED: "Технический результат"
  };

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, ch => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[ch]);
  }

  function dateKey(value, timeZone = TIME_ZONE) {
    if (!value) return "";
    const parts = new Intl.DateTimeFormat("en-CA", {
      year: "numeric", month: "2-digit", day: "2-digit", timeZone
    }).formatToParts(new Date(value));
    const part = type => parts.find(item => item.type === type)?.value || "";
    return part("year") + "-" + part("month") + "-" + part("day");
  }

  function formatDate(value, timeZone = TIME_ZONE) {
    if (!value || Number.isNaN(new Date(value).getTime())) return "Время неизвестно";
    return new Intl.DateTimeFormat("ru-RU", {
      day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", timeZone
    }).format(new Date(value));
  }

  function sourceFreshness(updatedAt, now = new Date()) {
    if (!updatedAt || Number.isNaN(new Date(updatedAt).getTime())) return "unavailable";
    const ageHours = (now.getTime() - new Date(updatedAt).getTime()) / 3600000;
    if (ageHours < -0.05) return "invalid";
    if (ageHours <= 8) return "fresh";
    if (ageHours <= 12) return "delayed";
    return "stale";
  }

  function statusLabel(status) {
    return STATUS_LABELS[status] || "Статус уточняется";
  }

  function getCompetitions(matches) {
    const unique = new Map();
    (Array.isArray(matches) ? matches : []).forEach(match => {
      const competition = match.competition || {};
      if (competition.code) {
        unique.set(competition.code, competition.name || competition.code);
      }
    });
    return Array.from(unique, ([code, name]) => ({ code, name }))
      .sort((a, b) => a.name.localeCompare(b.name, "ru"));
  }

  function filterMatches(matches, competitionCode = "all") {
    return (Array.isArray(matches) ? matches : [])
      .filter(match => competitionCode === "all" || match.competition?.code === competitionCode)
      .slice()
      .sort((a, b) => new Date(a.utcDate) - new Date(b.utcDate));
  }

  function countToday(matches, now = new Date(), timeZone = TIME_ZONE) {
    const today = dateKey(now.toISOString(), timeZone);
    return (Array.isArray(matches) ? matches : [])
      .filter(match => match.utcDate && dateKey(match.utcDate, timeZone) === today).length;
  }

  function renderMatches(matches) {
    if (!matches.length) {
      return '<div class="note">В выбранном временном окне матчей нет. Это не ошибка и не демонстрационные данные.</div>';
    }
    return matches.map(match => {
      const competition = match.competition || {};
      const home = match.homeTeam || {};
      const away = match.awayTeam || {};
      const status = match.status || "UNKNOWN";
      const score = (match.score || {}).fullTime || {};
      const hasScore = score.home !== null && score.home !== undefined &&
        score.away !== null && score.away !== undefined;
      const showScore = ["FINISHED", "IN_PLAY", "PAUSED", "AWARDED"].includes(status) && hasScore;
      const center = showScore ? escapeHtml(score.home + " : " + score.away) : "VS";
      return '<article class="match" data-code="' + escapeHtml(competition.code || "") + '">' +
        '<div class="meta"><span class="league">' + escapeHtml(competition.name || "Соревнование") +
        '</span><span>' + escapeHtml(formatDate(match.utcDate)) + '</span></div>' +
        '<div class="teams"><div class="team"><span class="crest">' +
        escapeHtml(String(home.name || "?").slice(0, 3).toUpperCase()) + '</span>' +
        escapeHtml(home.name || "Команда не указана") + '</div><div class="vs">' + center +
        '</div><div class="team">' + escapeHtml(away.name || "Команда не указана") +
        '<span class="crest">' + escapeHtml(String(away.name || "?").slice(0, 3).toUpperCase()) +
        '</span></div></div><div class="matchfoot"><span>' +
        escapeHtml(statusLabel(status)) + '</span><span>football-data.org</span></div></article>';
    }).join("");
  }

  function init(document, data, now = new Date()) {
    const matches = Array.isArray(data.matches) ? data.matches : [];
    const freshness = sourceFreshness(data.updatedAt, now);
    const systemStatus = document.getElementById("system-status");
    const updated = document.getElementById("data-updated");
    const competitionFilters = document.getElementById("competition-filters");
    const target = document.getElementById("matches");
    const freshnessLabels = {
      fresh: "● ДАННЫЕ АКТУАЛЬНЫ",
      delayed: "● ЗАДЕРЖКА ОБНОВЛЕНИЯ",
      stale: "● ДАННЫЕ УСТАРЕЛИ",
      invalid: "● НЕКОРРЕКТНОЕ ВРЕМЯ ОБНОВЛЕНИЯ",
      unavailable: "● ИСТОЧНИК НЕ НАСТРОЕН"
    };

    systemStatus.textContent = freshnessLabels[freshness];
    systemStatus.dataset.freshness = freshness;
    updated.textContent = data.updatedAt ? "Обновлено " + formatDate(data.updatedAt) : "Нет синхронизации";
    document.getElementById("stat-today").textContent = countToday(matches, now);
    document.getElementById("stat-loaded").textContent = matches.length;
    document.getElementById("today").textContent = new Intl.DateTimeFormat("ru-RU", {
      weekday: "long", day: "2-digit", month: "long", year: "numeric", timeZone: TIME_ZONE
    }).format(now).toUpperCase();

    const competitions = getCompetitions(matches);
    competitionFilters.innerHTML = '<button class="filter active" data-league="all">Все соревнования</button>' +
      competitions.map(item => '<button class="filter" data-league="' + escapeHtml(item.code) +
        '">' + escapeHtml(item.name) + '</button>').join("");

    function applyFilter(code) {
      target.innerHTML = renderMatches(filterMatches(matches, code));
      competitionFilters.querySelectorAll(".filter").forEach(button => {
        button.classList.toggle("active", button.dataset.league === code);
      });
    }

    competitionFilters.addEventListener("click", event => {
      const button = event.target.closest("button[data-league]");
      if (button) applyFilter(button.dataset.league);
    });
    applyFilter("all");
  }

  const api = { TIME_ZONE, dateKey, formatDate, sourceFreshness, statusLabel,
    getCompetitions, filterMatches, countToday, renderMatches, init };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.TotoAnalytics = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
