"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const root = path.join(__dirname, "..");
const P = require(path.join(root, "bank_desk.js"));
const html = fs.readFileSync(path.join(root, "US_Bank_Desk.html"), "utf8");
const js = fs.readFileSync(path.join(root, "bank_desk.js"), "utf8");
const D = JSON.parse(fs.readFileSync(path.join(root, "data", "us_bank_desk.json"), "utf8"));
const T0 = Date.parse(D.generated_at);
const copy = () => JSON.parse(JSON.stringify(D));
const code = js.replace(/\/\*[\s\S]*?\*\//g, "");

test("page: English, no dollar direction, VOTE 0, no traffic light", () => {
  assert.doesNotMatch(html + code, /[áéíóúñ¿¡]/i);
  assert.doesNotMatch(html + code, /bullish|bearish|RISK-ON|GREEN|traffic|strong dollar|weak dollar/i);
  assert.match(html, /VOTE 0/);
  assert.equal(D.vote, 0);
});
test("every id painted by the script exists in the page", () => {
  const ids = new Set([...html.matchAll(/id="([\w]+)"/g)].map((m) => m[1]));
  for (const m of js.matchAll(/(?:\$|chart)\("(\w+)"/g)) assert.ok(ids.has(m[1]) || /^[bd]_$/.test(m[1]), m[1]);
});
test("if the H.8 is late, no state survives", () => {
  assert.equal(P.reading(D, T0).funding, D.funding.state);
  const R = P.reading(D, T0 + 20 * 864e5);
  assert.deepEqual([R.credit, R.funding, R.bridge], ["INCOMPLETE", "INCOMPLETE", "INCOMPLETE"]);
  P.conditions(D, R).forEach((s) => assert.equal(s.status, "INCOMPLETE"));
  assert.match(P.headline(D, R), /no reading/);
  assert.equal(P.persistence(D, R, 2), null);
});
test("a late GDP does not stop the H.8", () => {
  const f = copy(), g = f.status.find((s) => s.id === "GDP");
  g.due = g.late = "2020-01-01T00:00:00Z";
  assert.equal(P.reading(f, T0).late, false);
});
test("states are painted from the live reading", () => {
  const body = js.slice(js.indexOf("function paint("), js.indexOf("function health("));
  assert.doesNotMatch(body, /D\.credit|D\.bridge\b|D\.funding\.state/);
});
test("every state of the engine has a colour", () => {
  const eng = fs.readFileSync(path.join(root, "engine", "bank_desk.py"), "utf8");
  for (const s of ["SHRINKING", "SLOW", "NORMAL", "FAST", "WATCH", "PRESSURE", "FUNDING STRESS", "SEVERE STRESS", "DOLLARS IN", "DOLLARS OUT", "LITTLE CHANGED"]) {
    assert.ok(eng.includes('"' + s + '"'), s);
    assert.match(js.slice(js.indexOf("var STRIP"), js.indexOf("var LEGEND")), new RegExp('"?' + s + '"?: "#'), s);
  }
});
test("a scenario needs the condition that defines it", () => {
  const f = copy(), R = P.reading(f, T0), w = f.who["13"];
  const by = (g, r) => Object.fromEntries(P.conditions(g, r || R).map((s) => [s.name[0], s]));
  w.total = 100; w.hf = 49;
  assert.equal(by(f).A.status, "NOT ACTIVE");
  w.hf = 50;
  assert.notEqual(by(f).A.status, "NOT ACTIVE");
  w.total = -10; w.hf = 5;
  assert.equal(by(f).A.status, "NOT ACTIVE");
  assert.notEqual(by(f).B.status, "NOT ACTIVE");
  f.funding.gauges.find((g) => g.key === "DES").state = "UNUSUAL";
  assert.notEqual(by(f).C.status, "NOT ACTIVE");
  assert.equal(by(f, Object.assign({}, R, { bridge: "DOLLARS IN" })).D.here[0][1], true);
});
test("what stands out: only rare changes, and marked if there is a jump", () => {
  const f = copy();
  f.momentum.forEach((m) => { m.pct4 = m.pct13 = 50; });
  assert.deepEqual(P.outliers(f), []);
  Object.assign(f.momentum.find((m) => m.id === "BO"), { pct13: 97, d13: 5000, j13: -6800 });
  Object.assign(f.momentum.find((m) => m.id === "CA"), { pct4: 1, d4: -9000, j4: 0 });
  assert.deepEqual(P.outliers(f).map((x) => [x.name, x.weeks, x.est]), [["Cash", 4, false], ["Borrowings", 13, true]]);
});
test("published file: sums, checks and states", () => {
  assert.equal(D.schema, "us-bank-desk-v1");
  for (const k of ["4", "13", "52"]) {
    const w = D.who[k];
    assert.ok(Math.abs(w.rows.reduce((s, r) => s + r.change, 0) + w.rest - w.total) < 1);
    assert.ok(Math.abs(w.total + w.securities - w.credit) < 5);
  }
  assert.equal(D.checks.length, 13);
  D.checks.forEach((c) => assert.ok(c.max <= c.tolerance, c.name));
  const m = D.momentum.find((x) => x.id === "CR");
  assert.equal(D.credit, m.g13 < 0 ? "SHRINKING" : m.pct13 < 20 ? "SLOW" : m.pct13 > 80 ? "FAST" : "NORMAL");
  assert.deepEqual(D.history[D.history.length - 1], [D.as_of, D.credit, D.funding.state, D.bridge]);
});
test("no notice of the last two years is left unread", () => {
  D.notices.items.filter((n) => n.date >= "2024-12-01").forEach((n) => assert.notEqual(n.items, null, n.date));
});
test("headline follows the live reading", () => {
  const R = Object.assign({}, P.reading(D, T0), { credit: "SHRINKING", funding: "SEVERE STRESS" });
  assert.match(P.headline(D, R), /shrinking.*severe funding stress.*no dollar direction/);
});
