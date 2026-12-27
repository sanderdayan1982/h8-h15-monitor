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
test("Astra B1: scenario D looks at loans to nonbank financials, not at all loans", () => {
  const f = copy(), R = Object.assign({}, P.reading(f, T0), { credit: "NORMAL", funding: "NORMAL", bridge: "DOLLARS IN" });
  const u = f.groups.find((g) => g.key === "F").cols;
  const s = (nf, ll, sec) => { u.CA.d4 = 1; u.NF.d4 = nf; u.LL.d4 = ll; u.SEC.d4 = sec; return P.conditions(f, R)[3].status; };
  assert.equal(s(2529, -4785, -3239), "OBSERVED HERE");   // 22 Jul 2026
  assert.equal(s(-3687, 17675, -9170), "PARTIAL MATCH");  // 25 Jan 2023
  assert.equal(s(-1, -1, 1), "OBSERVED HERE");
});
test("Astra B2: when loans fall in total, the sectors that grow are named", () => {
  const f = copy(), w = f.who["13"], R = Object.assign({}, P.reading(f, T0), { credit: "NORMAL" });
  const v = { CI: 65628, RE: 1928, CO: -79265, NF: -59313, OT: -35306 };   // 1 Jul 2020
  w.rows.forEach((r) => { r.change = v[r.key]; }); w.total = -106328; w.hf = -11709;
  assert.deepEqual(P.risers(w).map((r) => r.key), ["CI", "RE"]);
  assert.deepEqual(P.fallers(w).map((r) => r.key), ["CO", "NF", "OT"]);
  assert.match(P.headline(f, R), /Loans fell in total; the largest rise was in businesses\./);
  assert.equal(P.shares(w), false);
  assert.doesNotMatch(code, /Nobody|stop lending/);
  w.rows.forEach((r) => { r.change = -1; });
  assert.match(P.headline(f, R), /Loans fell in total, in every sector\./);
});
test("defining conditions say how far they are from the line", () => {
  const f = copy(), w = f.who["13"]; w.rows.forEach((r) => { r.change = 10; }); w.total = 50; w.hf = 25.9; w.jump = 0;
  const line = (g) => P.conditions(g, P.reading(g, T0)).map((s) => s.here[0][0]);
  assert.match(line(f)[0], /now 51\.8%, 1\.8 points above half\)/);
  w.hf = 24;
  assert.match(line(f)[0], /48\.0%, 2\.0 points below half/);
  w.jump = 5;
  assert.match(line(f)[0], /EST/);
  line(f).slice(1).forEach((t) => assert.match(t, /\(now /));
});
test("a notice that cannot be trusted is said at the top", () => {
  assert.deepEqual(P.doubts(D), { unread: [], review: [] });           // the unread one of 2018 is outside the 52 weeks
  const f = copy(); f.notices.items[0].items = null; f.notices.review = [{ date: f.notices.items[1].date, lost: 1 }];
  assert.deepEqual(P.doubts(f), { unread: [f.notices.items[0].date], review: [f.notices.items[1].date] });
});
test("Astra R11-04: XCCY helps, it does not prove", () => {
  assert.doesNotMatch(code, /tells them apart/);
  assert.match(code, /does not prove the reason/);
});
test("a share of the total is given only when every sector moves the same way", () => {
  const w = copy().who["13"];
  w.rows.forEach((r) => { r.change = 10; }); w.total = 50;
  assert.equal(P.shares(w), true);
  w.rows[0].change = -5; w.total = 35;
  assert.equal(P.shares(w), false);
});
test("Astra M5: growth of exactly zero is not called growth", () => {
  const f = copy(), R = Object.assign({}, P.reading(f, T0), { credit: "NORMAL" });
  f.momentum.find((m) => m.id === "CR").g13 = 0;
  assert.match(P.headline(f, R), /^Bank credit has not changed/);
});
test("Astra M4: a late GDP takes away the impulse only", () => {
  const f = copy(), g = f.status.find((s) => s.id === "GDP");
  g.due = g.late = "2020-01-01T00:00:00Z";
  assert.equal(P.reading(f, T0).gdpLate, true);
  assert.equal(P.reading(f, T0).credit, f.credit);
  assert.match(code, /R\.gdpLate/);
});
test("published file: the three groups add up to the borrowings of all banks", () => {
  const bo = D.momentum.find((m) => m.id === "BO");
  for (const k of [4, 13, 52]) {
    const sum = D.groups.reduce((s, g) => s + g.cols.BO["d" + k] + g.cols.BO["j" + k], 0);
    assert.ok(Math.abs(sum - bo["d" + k] - bo["j" + k]) < 4, k);
  }
  assert.deepEqual(D.notices.review, []);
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
test("Astra R12-03: B, C and D give the distance to their limit", () => {
  const f = copy(), w = f.who["13"], s = f.funding.gauges.find((x) => x.key === "DES"), nd = f.momentum.find((x) => x.id === "ND");
  const line = () => P.conditions(f, P.reading(f, T0)).map((x) => x.here[0][0].replace(/<[^>]+>/g, ""));
  w.rows.forEach((r) => { r.change = 10; }); w.total = 50; w.hf = 30; w.base = 2646; w.jump = 0;
  s.value = -0.41; s.pct3y = 40; nd.pct4 = 52; nd.d4 = 5;
  let t = line();
  assert.match(t[1], /\+1\.89%, 1\.89 points above zero\)/);
  assert.match(t[2], /\+0\.41%, 0\.91 points above the limit of −0\.50%; percentile 60\.0, it needs 5 or less\)/);
  assert.match(t[3], /percentile 52\.0, 28\.0 points below the limit of 80\)/);
  w.total = -50; s.value = 0.62; s.pct3y = 97; nd.pct4 = 84; nd.d4 = -5; t = line();
  assert.match(t[1], /−1\.89%, 1\.89 points below zero\)/);
  assert.match(t[2], /−0\.62%, 0\.12 points below the limit of −0\.50%; percentile 3\.0/);
  assert.match(t[3], /4\.0 points above the limit of 80; and it is not a rise\)/);
  s.pct3y = null; assert.doesNotMatch(line()[2], /percentile|NaN|undefined/);
});
test("scenario A keeps its distance when one sector falls", () => {
  const f = copy(), w = f.who["13"]; w.rows.forEach((r, i) => { r.change = i ? 10 : -5; }); w.total = 35000; w.hf = 15000; w.jump = 0;
  assert.match(P.conditions(f, P.reading(f, T0))[0].here[0][0], /\(now \+\$15\.0bn of \+\$35\.0bn; half is \+\$17\.5bn\)/);
});
test("the weekly table keeps the minus sign of a level", () => {
  assert.equal(P.level(-164829), "\u2212164.8");
  assert.equal(P.level(427079), "427.1");
  assert.equal(P.level(20259900), "20,259.9");
  assert.ok(D.weekly.cols.ND.filter((v) => v < 0).length > 90);
  assert.match(js, /td\(level\(C\[h\[0\]\]\[i\]\), 1\)/);
});
