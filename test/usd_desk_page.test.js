"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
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
  const R = P.reading(f, Date.parse(f.generated_at));
  const by = (n) => P.conditions(f, R).find((s) => s.name.startsWith(n)).here.map((x) => x[1]);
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
  assert.equal(P.reading(D, Date.parse(D.generated_at)).state, D.stress.state);
  assert.equal(P.reading(D, Date.parse(D.generated_at) + 20 * 864e5).state, "INCOMPLETE");
});

/* One test for each fault reproduced in the independent audit of 26 December 2026. */
const copy = () => JSON.parse(JSON.stringify(D));
const T0 = Date.parse(D.generated_at);
test("page and engine give the same state in all 4096 combinations", () => {
  const S = ["NORMAL", "UNUSUAL", "EXTREME", "NO DATA"], F = ["price", "price", "price", "facility", "facility", "facility"], js = [];
  for (let i = 0; i < 4096; i++) js.push(P.stressState(F.map((f, k) => [f, S[(i >> (2 * k)) & 3]])));
  const code = "import sys,itertools\nsys.path.insert(0,sys.argv[1])\nimport usd_desk as U\nS=['NORMAL','UNUSUAL','EXTREME','NO DATA']\nF=['price']*3+['facility']*3\nprint('\\n'.join(U.stress_state([(f,S[(i>>(2*k))&3]) for k,f in enumerate(F)]) for i in range(4096)))";
  const r = spawnSync("python3", ["-B", "-c", code, path.join(root, "engine")], { encoding: "utf8" });
  assert.equal(r.status, 0, r.stderr);
  assert.deepEqual(js, r.stdout.trim().split("\n"));
});
test("B3: a late gauge stops counting at once", () => {
  const f = copy(), g = Object.fromEntries(f.stress.gauges.map((x) => [x.key, x]));
  g.sofr_iorb.state = "UNUSUAL"; g.srf.state = "EXTREME"; f.stress.state = "FUNDING STRESS";
  assert.equal(P.reading(f, T0).state, "FUNDING STRESS");
  f.status.find((s) => s.id === "RPONTTLD").due = f.status.find((s) => s.id === "RPONTTLD").late = "2026-01-01T00:00:00Z";
  const R = P.reading(f, T0);
  assert.equal(R.state, "WATCH");
  assert.equal(R.gauges.find((x) => x.key === "srf").why, "late data");
  assert.notEqual(R.key, P.reading(copy(), T0).key);
});
test("B3: everything that depends on the state is painted from the live reading", () => {
  const body = js.slice(js.indexOf("function paint("), js.indexOf("function health("));
  assert.doesNotMatch(body, /st\.state|st\.gauges|D\.stress\.state|D\.stress\.gauges/);
  assert.match(js, /setInterval\(tick, 6e4\)/);
});
test("B7: a scenario needs the condition that defines it, and nothing outside is claimed", () => {
  const C = P.conditions(D, P.reading(D, T0));
  const f = copy(), srf = f.stress.gauges.find((x) => x.key === "srf");
  assert.deepEqual(C.map((s) => s.status), C.map((s) => (s.here[0][1] ? (s.met === s.here.length ? "OBSERVED HERE" : "PARTIAL MATCH") : "NOT ACTIVE")));
  f.attribution["1"].rows.forEach((r) => { if (r.side === "assets") r.effect = 5000; });
  srf.state = "NORMAL";
  assert.equal(P.conditions(f, P.reading(f, T0))[2].status, "NOT ACTIVE");
  srf.state = "EXTREME";
  assert.equal(P.conditions(f, P.reading(f, T0))[2].status === "NOT ACTIVE", false);
  assert.match(C[3].name, /fiscal confirmation pending/);
  assert.doesNotMatch(js, /veto/i);
  P.conditions(D, P.reading(D, T0 + 40 * 864e5)).forEach((s) => assert.equal(s.status, "INCOMPLETE"));
});
test("published checks: six, all inside tolerance", () => {
  assert.equal(D.checks.length, 6);
  D.checks.forEach((c) => assert.ok(c.max <= c.tolerance, c.name));
});
test("coverage and persistence", () => {
  const f = copy(), R = P.reading(f, T0);
  assert.deepEqual(P.coverage(R), { price: "3 of 3", facility: "3 of 3", full: true });
  f.stress.history = [["a", "WATCH"], ["b", R.state], ["c", R.state]];
  assert.deepEqual(P.persistence(f, R), { sessions: 2, before: "WATCH" });
  f.status.find((s) => s.id === "EFFR").late = f.status.find((s) => s.id === "EFFR").due = "2026-01-01T00:00:00Z";
  const L = P.reading(f, T0);
  assert.equal(P.coverage(L).price, "2 of 3");
  assert.match(P.headline(f, L, D.momentum.find((m) => m.id === "WRBWFRBL")), /Not all gauges have data/);
  f.stress.history = [["a", "WATCH"]];
  assert.equal(P.persistence(f, R), null);
});
test("the repo series is not called Standing Repo Facility before July 2021", () => {
  assert.doesNotMatch(html, /<h3>Standing Repo Facility/);
  assert.doesNotMatch(js, /Standing Repo Facility/);
});
