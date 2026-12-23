const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const app = require("../../scripts/app.js");

test("data load failure is visible in every data-dependent portal section", () => {
  const ids = ["system-status", "data-updated", "stat-today", "stat-loaded", "stat-leagues", "stat-finished", "home-matches", "matches", "standings", "team-list"];
  const elements = Object.fromEntries(ids.map(id => [id, { textContent: "", innerHTML: "", dataset: {} }]));
  const document = { getElementById: id => elements[id] || null };

  app.showDataError(document);

  assert.equal(elements["system-status"].dataset.freshness, "unavailable");
  assert.match(elements["system-status"].textContent, /ДАННЫЕ НЕДОСТУПНЫ/);
  assert.match(elements["data-updated"].textContent, /Ошибка загрузки/);
  for (const id of ["stat-today", "stat-loaded", "stat-leagues", "stat-finished"]) {
    assert.equal(elements[id].textContent, "—");
  }
  for (const id of ["home-matches", "matches", "standings", "team-list"]) {
    assert.match(elements[id].innerHTML, /role="status"/);
    assert.match(elements[id].innerHTML, /Не удалось загрузить или обработать матчи/);
  }
});

test("data load failure handler tolerates optional or missing page elements", () => {
  assert.doesNotThrow(() => app.showDataError({ getElementById: () => null }));
});

test("portal includes viewport metadata and tablet/mobile responsive breakpoints", () => {
  const html = fs.readFileSync(path.join(__dirname, "../../index.html"), "utf8");
  assert.match(html, /name="viewport"[^>]*width=device-width/);
  assert.match(html, /@media\s*\(max-width:\s*850px\)/);
  assert.match(html, /@media\s*\(max-width:\s*560px\)/);
});

test("narrow screens keep navigation, standings and match content inside scrollable layouts", () => {
  const html = fs.readFileSync(path.join(__dirname, "../../index.html"), "utf8");
  assert.match(html, /\.nav\s*\{[^}]*overflow:auto/s);
  assert.match(html, /\.table-wrap\s*\{[^}]*overflow:auto/s);
  assert.match(html, /\.teams\s*\{[^}]*grid-template-columns:minmax\(0,1fr\)/s);
  assert.match(html, /\.team-name\s*\{[^}]*overflow-wrap:anywhere/s);
});
