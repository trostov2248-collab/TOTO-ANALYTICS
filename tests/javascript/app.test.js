const test = require("node:test");
const assert = require("node:assert/strict");
const app = require("../../scripts/app.js");

test("competition filters are built from all competitions in the data", () => {
  const items = app.getCompetitions([
    { competition: { code: "PL", name: "Premier League" } },
    { competition: { code: "DED", name: "Eredivisie" } },
    { competition: { code: "PL", name: "Premier League" } }
  ]);
  assert.equal(items.length, 2);
  assert.deepEqual(items.map(item => item.code), ["DED", "PL"]);
});

test("filtering returns only the selected competition", () => {
  const matches = [
    { id: 1, competition: { code: "PL" }, utcDate: "2026-12-22T12:00:00Z" },
    { id: 2, competition: { code: "SA" }, utcDate: "2026-12-22T13:00:00Z" }
  ];
  assert.deepEqual(app.filterMatches(matches, "SA").map(match => match.id), [2]);
});

test("freshness thresholds distinguish fresh, delayed, and stale data", () => {
  const now = new Date("2026-12-21T12:00:00Z");
  assert.equal(app.sourceFreshness("2026-12-21T08:00:00Z", now), "fresh");
  assert.equal(app.sourceFreshness("2026-12-21T02:00:00Z", now), "delayed");
  assert.equal(app.sourceFreshness("2026-12-20T20:00:00Z", now), "stale");
});

test("invalid or missing update timestamp is unavailable", () => {
  assert.equal(app.sourceFreshness(null), "unavailable");
  assert.equal(app.sourceFreshness("not-a-date"), "unavailable");
});

test("match status labels are localized and unknown states are safe", () => {
  assert.equal(app.statusLabel("FINISHED"), "Завершён");
  assert.equal(app.statusLabel("UNRECOGNIZED"), "Статус уточняется");
});

test("matches are grouped by the configured display timezone", () => {
  const lateUtc = "2026-12-21T23:30:00Z";
  assert.equal(app.dateKey(lateUtc, "Europe/Helsinki"), "2026-12-22");
});

test("today counter uses the same timezone as the interface", () => {
  const now = new Date("2026-12-21T23:30:00Z");
  const matches = [{ utcDate: "2026-12-21T22:30:00Z" }];
  assert.equal(app.countToday(matches, now, "Europe/Helsinki"), 1);
});
