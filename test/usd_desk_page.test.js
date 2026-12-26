"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const root = path.join(__dirname, "..");
const P = require(path.join(root, "usd_desk.js"));
const html = fs.readFileSync(path.join(root, "USD_Liquidity_Desk.html"), "utf8");
const js = fs.readFileSync(path.join(root, "usd_desk.js"), "utf8");
const D = JSON.parse(fs.readFileSync(path.join(root, "data", "usd_liquidity_desk.json"), "utf8"));

test("formats: units and minus sign", () => {
  assert.equal(P.usd(2919473), "$2.919T");
  assert.equal(P.usd(924399), "$924.4bn");
  assert.equal(P.usd(850), "$850M");
  assert.equal(P.dusd(-123437), "−$123.4bn");
  assert.equal(P.sgn(-0.04, 1), "0.0");
  assert.equal(P.usd(NaN), "—");
});
test("state is worked out live, so an engine that stops shows LATE", () => {
  const s = { due: "2026-12-28T21:30:00Z", late: "2026-12-30T04:59:00Z" };
  assert.equal(P.live(s, Date.parse("2026-12-26T12:00:00Z")), "FRESH");
  assert.equal(P.live(s, Date.parse("2026-12-29T12:00:00Z")), "DUE");
  assert.equal(P.live(s, Date.parse("2027-01-05T12:00:00Z")), "LATE");
});
test("reserves word", () => {
  assert.equal(P.reservesWord({ level: 2919473, d1: -123437 }).word, "FALLING");
  assert.equal(P.reservesWord({ level: 3000000, d1: 5000 }).word, "LITTLE CHANGED");
  assert.equal(P.reservesWord({ level: 3000000, d1: 50000 }).word, "RISING");
});
test("a high TGA that falls is not a drain", () => {
  const f = JSON.parse(JSON.stringify(D));
  f.attribution["1"].reserves = 40000;
  f.attribution["1"].rows.find((r) => r.key === "tga").effect = 50000;
  const by = (n) => P.conditions(f).find((s) => s.name.startsWith(n)).here.map((x) => x[1]);
  assert.equal(by("B")[0], false);
  assert.equal(by("D")[0], true);
});
test("page: English, no automatic direction, VOTE 0", () => {
  const all = html + js.replace(/\/\*[\s\S]*?\*\//g, "");
  assert.doesNotMatch(all, /[áéíóúñ¿¡]/i);
  assert.doesNotMatch(all, /bullish|bearish|RISK-ON|HEAVY DRAIN|HIGH DRAIN/i);
  assert.match(html, /VOTE 0/);
});
test("every id painted by the script exists in the page or is made by it", () => {
  const ids = new Set([...html.matchAll(/id="([\w]+)"/g)].map((m) => m[1]));
  for (const m of js.matchAll(/\$\("(\w+)"\)/g)) assert.ok(ids.has(m[1]), m[1]);
});
test("published file: schema and reserves add up", () => {
  assert.equal(D.schema, "usd-liquidity-desk-v1");
  assert.equal(D.vote, 0);
  for (const k of ["1", "4", "13"]) {
    const a = D.attribution[k];
    assert.ok(Math.abs(a.rows.reduce((s, r) => s + r.effect, 0) - a.reserves) <= 5);
  }
});
test("if the engine stops, the page stops saying NORMAL", () => {
  assert.equal(P.currentState(D, Date.parse(D.generated_at)), D.stress.state);
  assert.equal(P.currentState(D, Date.parse(D.generated_at) + 20 * 864e5), "INCOMPLETE");
});
