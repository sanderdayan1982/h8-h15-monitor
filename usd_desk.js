/* USD Liquidity Desk — page. The engine (engine/usd_desk.py) computes; this file only paints.
   Rules: docs/USD_LIQUIDITY_DESK_REGLAS.md */
(function (root) {
"use strict";
var RAW = "https://raw.githubusercontent.com/sanderdayan1982/h8-h15-monitor/main/data/usd_liquidity_desk.json";
var BLUE = "#338ced", ORANGE = "#e76624", AQUA = "#00a888", MIN = "\u2212";
var STATE_CLASS = {NORMAL: "s0", WATCH: "s1", "PARTIAL MATCH": "s1", TIGHTENING: "s2", "FUNDING STRESS": "s3", "SEVERE STRESS": "s3",
  UNUSUAL: "s1", EXTREME: "s3", FRESH: "s0", DUE: "s1", LATE: "s3"};
var STRIP = {NORMAL: "#1e3a2a", WATCH: "#fab219", TIGHTENING: "#ec835a", "FUNDING STRESS": "#e5484d", "SEVERE STRESS": "#ff9ea0", INCOMPLETE: "#4a566a"};
var LEGEND = {O: "Daily", W: "Weekly", H8: "Weekly", Q: "Quarterly", D: "Daily", P: "Policy"};

/* ── formats ── */
function ok(v) { return typeof v === "number" && isFinite(v); }
function f(v, d) { return Math.abs(v).toFixed(d).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return "&#" + c.charCodeAt(0) + ";"; }); }
function neg0(v, d) { return Number(Math.abs(v).toFixed(d)) === 0; }
function sgn(v, d, unit) { if (!ok(v)) return "—"; return (neg0(v, d) ? "" : v < 0 ? MIN : "+") + f(v, d) + (unit || ""); }
function bn(v, d) { return sgn(v / 1000, d == null ? 1 : d); }
function usd(v) {                       // level, input in $ millions
  if (!ok(v)) return "—";
  var a = Math.abs(v), s = v < 0 ? MIN : "";
  return s + "$" + (a >= 1e6 ? (a / 1e6).toFixed(3) + "T" : a >= 1e3 ? f(a / 1e3, 1) + "bn" : f(a, 0) + "M");
}
function dusd(v) { return !ok(v) ? "—" : (v < 0 ? MIN : v > 0 ? "+" : "") + usd(Math.abs(v)); }
function day(iso) { var p = iso.split("-"); return +p[2] + " " + "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ")[p[1] - 1] + " " + p[0]; }
function chip(s) { return '<span class="chip ' + (STATE_CLASS[s] || "sx") + '">' + s + "</span>"; }
function live(s, now) { return now < Date.parse(s.due) ? "FRESH" : now <= Date.parse(s.late) ? "DUE" : "LATE"; }

/* ── the four answers: words from numbers ── */
function reservesWord(m) {
  var p = 100 * m.d1 / (m.level - m.d1);
  return {pct: p, word: Math.abs(p) < 0.5 ? "LITTLE CHANGED" : p > 0 ? "RISING" : "FALLING"};
}
function movers(att, n) {
  return att.rows.slice().sort(function (a, b) { return Math.abs(b.effect) - Math.abs(a.effect); }).slice(0, n);
}
function moverText(x) {
  var amount = usd(Math.abs(x.effect));
  return "<b>" + x.name + "</b> " + (x.effect < 0 ? "took out " : "added ") + '<b class="num">' + amount + "</b>";
}
/* Stress state from (family, state) pairs. Same table as stress_state() in the engine; a test compares both. */
function stressState(g) {
  var fam = function (f) { return g.filter(function (x) { return x[0] === f; }).map(function (x) { return x[1]; }); };
  var count = function (f, list) { return fam(f).filter(function (s) { return list.indexOf(s) >= 0; }).length; };
  if (count("price", ["NO DATA"]) > 1 || count("facility", ["NO DATA"]) > 1) return "INCOMPLETE";
  if (count("price", ["EXTREME"]) && count("facility", ["EXTREME"])) return "SEVERE STRESS";
  var p = count("price", ["UNUSUAL", "EXTREME"]), q = count("facility", ["UNUSUAL", "EXTREME"]);
  return p && q ? "FUNDING STRESS" : p + q >= 2 ? "TIGHTENING" : p + q ? "WATCH" : "NORMAL";
}
/* What still counts at this moment. A late series stops taking part: its gauge leaves and the state is worked out again. */
function reading(D, now) {
  var st = {}; D.status.forEach(function (s) { st[s.id] = live(s, now); });
  var late = function (id) { return st[id] === "LATE"; };
  var g = D.stress.gauges.map(function (x) {
    return x.needs.some(late) ? Object.assign({}, x, {state: "NO DATA", judged: null, pct3y: null, why: "late data"}) : x;
  });
  var balance = !["WRBWFRBL", "WALCL", "WDTGAL"].some(late);
  return {status: st, gauges: g, state: stressState(g.map(function (x) { return [x.family, x.state]; })), balance: balance,
    key: JSON.stringify([st, D.generated_at])};
}
/* Each scenario has one condition that defines it. Without it, the scenario is not active, whatever else is true. */
function conditions(D, R) {
  var a = D.attribution["1"], e = {}, st = {};
  a.rows.forEach(function (r) { e[r.key] = r.effect; });
  R.gauges.forEach(function (g) { st[g.key] = g.state; });
  var hot = function (k) { return st[k] === "UNUSUAL" || st[k] === "EXTREME"; };
  var fac = ["srf", "primary", "swaps"], price = ["sofr_iorb", "tail", "effr_iorb"];
  var assets = a.rows.filter(function (r) { return r.side === "assets"; }).reduce(function (s, r) { return s + r.effect; }, 0);
  var res = a.reserves, normal = R.state === "NORMAL";
  return [
    {name: "A · Potential dollar funding shortage", read: "If confirmed outside, a stronger dollar would fit demand for cash, not better fundamentals.",
      here: [["A price gauge is unusual", price.some(hot)], ["A Fed facility is unusual", fac.some(hot)], ["Reserves fell", res < 0]],
      suite: "XCCY in STRESS and RISK-G8 in RISK-OFF"},
    {name: "B · Treasury reserve drain without confirmed stress", read: "The Treasury account absorbed reserves while funding stayed calm. An accounting drain, not a dollar thesis.",
      here: [["TGA rose", e.tga < 0], ["Reserves fell", res < 0], ["Funding state is NORMAL", normal]], suite: "XCCY without stress. DTS Tracker says how much was taxes, spending or debt"},
    {name: "C · Possible emergency liquidity expansion", read: "More reserves would be a response to trouble, not good news. Whether there is a crisis is for RISK-G8 to say.",
      here: [["A Fed facility is EXTREME", fac.some(function (k) { return st[k] === "EXTREME"; })], ["Fed assets rose", assets > 0], ["Reserves rose", res > 0]], suite: "RISK-G8 state and XCCY"},
    {name: "D · Treasury reserve injection, fiscal confirmation pending", read: "A lower TGA can be spending or debt being repaid. Only spending adds net financial assets. If the economy absorbs it, growth and rates can support the dollar: an injection is not a weak currency.",
      here: [["TGA fell", e.tga > 0], ["Reserves rose", res > 0], ["Funding state is NORMAL", normal]], suite: "DTS Tracker net fiscal flow, then POL and IYDT-2Y"}
  ].map(function (s) {
    var n = s.here.filter(function (x) { return x[1]; }).length;
    s.met = n; s.status = !R.balance || R.state === "INCOMPLETE" ? "INCOMPLETE" : !s.here[0][1] ? "NOT ACTIVE" : n === s.here.length ? "OBSERVED HERE" : "PARTIAL MATCH";
    return s;
  });
}
/* How many gauges take part in each family, and how long the published state has lasted. */
function coverage(R) {
  var n = function (f) { var g = R.gauges.filter(function (x) { return x.family === f; }); return g.filter(function (x) { return x.state !== "NO DATA"; }).length + " of " + g.length; };
  return {price: n("price"), facility: n("facility"), full: R.gauges.every(function (x) { return x.state !== "NO DATA"; })};
}
function persistence(D, R) {
  var h = D.stress.history, i = h.length - 1;
  if (!h.length || h[i][1] !== R.state) return null;
  while (i >= 0 && h[i][1] === R.state) i--;
  return {sessions: h.length - 1 - i, before: i >= 0 ? h[i][1] : null};
}
/* One sentence with what is known, and nothing else. */
function headline(D, R, m) {
  var a = D.attribution["1"], w = reservesWord(m), t = movers(a, 1)[0];
  var first = !R.balance ? "The balance sheet is out of date." : w.word === "LITTLE CHANGED" ? "Reserves barely changed in the week." :
    "Reserves " + (w.word === "FALLING" ? "fell" : "rose") + " in the week" + (t.effect * a.reserves > 0 ? ". Main driver: " + t.name + "." : ".");
  var second = {NORMAL: "Dollar funding is normal.", WATCH: "One funding gauge is unusual.", TIGHTENING: "Dollar funding is tightening.",
    "FUNDING STRESS": "There is dollar funding stress.", "SEVERE STRESS": "There is severe dollar funding stress.", INCOMPLETE: "There is no funding reading: data is missing."}[R.state];
  if (R.state !== "INCOMPLETE" && !coverage(R).full) second += " Not all gauges have data.";
  return first + " " + second + " Offshore dollars are read in XCCY. This page gives no dollar direction.";
}
var API = {stressState: stressState, reading: reading, headline: headline, coverage: coverage, persistence: persistence, ok: ok, sgn: sgn, usd: usd, dusd: dusd, live: live, reservesWord: reservesWord, movers: movers, conditions: conditions, day: day};
if (typeof module === "object" && module.exports) { module.exports = API; return; }

/* ── chart ── */
var charts = [], range = 3;
function $(id) { return document.getElementById(id); }
function ticks(lo, hi, n) {
  var raw = (hi - lo) / n, p = Math.pow(10, Math.floor(Math.log10(raw))), s = [1, 2, 2.5, 5, 10].map(function (m) { return m * p; }).find(function (x) { return x >= raw; });
  var o = [], v = Math.ceil(lo / s - 1e-9) * s; for (; v <= hi + s * 1e-9; v += s) o.push(+v.toPrecision(12)); return {v: o, s: s};
}
function chart(id, spec) { charts.push([id, spec]); draw(id, spec); }
function draw(id, spec) {
  var el = $(id), W = Math.max(280, el.clientWidth || 600), H = spec.h || 270, L = 52, R = 14, T = 12, B = 30;
  var last = spec.dates[spec.dates.length - 1], from = range ? (last.slice(0, 4) - range) + last.slice(4) : "0000", i0 = 0;
  while (spec.dates[i0] < from) i0++;
  var ds = spec.dates.slice(i0), S = spec.series.map(function (s) { return {name: s.name, color: s.color, v: s.v.slice(i0)}; });
  var all = [].concat.apply([], S.map(function (s) { return s.v; })).filter(ok); if (spec.ref) all.push(spec.ref.y);
  if (spec.zero) all.push(0);
  var lo = Math.min.apply(0, all), hi = Math.max.apply(0, all), pad = (hi - lo || 1) * 0.07; if (!(spec.zero && lo === 0)) lo -= pad; hi += pad;
  var t0 = Date.parse(ds[0]), t1 = Date.parse(ds[ds.length - 1]), X = function (d) { return L + (Date.parse(d) - t0) / (t1 - t0) * (W - L - R); };
  var Y = function (v) { return T + (hi - v) / (hi - lo) * (H - T - B); }, tk = ticks(lo, hi, 5), dec = [0, 1, 2, 3].find(function (k) { return tk.v.every(function (v) { return Math.abs(+v.toFixed(k) - v) < 1e-9; }); }); if (dec == null) dec = 3;
  var g = tk.v.map(function (v) { return '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(v) + '" y2="' + Y(v) + '" stroke="' + (v === 0 ? "#5b6c86" : "#1d2839") + '"/><text x="' + (L - 9) + '" y="' + (Y(v) + 5) + '" text-anchor="end">' + (v < 0 ? MIN : "") + f(v, dec) + "</text>"; }).join("");
  var months = (t1 - t0) / 2.63e9, room = (W - L - R) / 76, step = [3, 6, 12, 24, 48].find(function (k) { return months / k <= room; }) || 48, x = "", lastX = -99, d = new Date(ds[0].slice(0, 7) + "-01T00:00:00Z");
  for (; +d <= t1; d.setUTCMonth(d.getUTCMonth() + 1)) { var m = d.getUTCFullYear() * 12 + d.getUTCMonth(); if (m % step || +d < t0) continue; var px = X(d.toISOString().slice(0, 10)); if (px > W - 34 || px - lastX < 74) continue; lastX = px;
    x += '<text x="' + px + '" y="' + (H - 7) + '" text-anchor="' + (px < L + 20 ? "start" : "middle") + '">' + (step >= 12 ? d.getUTCFullYear() : day(d.toISOString().slice(0, 10)).slice(2)) + "</text>"; }
  var gap = spec.gap || 12 * 864e5;
  var p = S.map(function (s) { var o = "", pen = 0, prev = 0; s.v.forEach(function (v, i) { if (!ok(v)) return; var t = Date.parse(ds[i]); if (t - prev > gap) pen = 0; o += (pen ? "L" : "M") + X(ds[i]).toFixed(1) + " " + Y(v).toFixed(1); pen = 1; prev = t; }); return '<path d="' + o + '" fill="none" stroke="' + s.color + '" stroke-width="2" stroke-linejoin="round"/>'; }).join("");
  var ref = spec.ref ? '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + Y(spec.ref.y) + '" y2="' + Y(spec.ref.y) + '" stroke="#fdb813" stroke-dasharray="6 5"/><text x="' + (W - R) + '" y="' + (Y(spec.ref.y) - 7) + '" text-anchor="end" style="fill:#fdb813">' + spec.ref.label + "</text>" : "";
  el.className = "chart";
  el.innerHTML = '<svg role="img" aria-label="' + spec.label + '" viewBox="0 0 ' + W + " " + H + '" height="' + H + '">' + g + x + ref + p + '<line class="x" y1="' + T + '" y2="' + (H - B) + '" stroke="#8495a9" visibility="hidden"/></svg><div class="tip"></div>' +
    (S.length > 1 ? '<div class="key">' + S.map(function (s) { return "<span><i style=\"background:" + s.color + '"></i>' + s.name + "</span>"; }).join("") + "</div>" : "");
  var svg = el.querySelector("svg"), line = el.querySelector(".x"), tip = el.querySelector(".tip");
  svg.onpointermove = function (e) {
    var b = svg.getBoundingClientRect(), t = t0 + ((e.clientX - b.left) * W / b.width - L) / (W - L - R) * (t1 - t0), a = 0, z = ds.length - 1;
    while (z - a > 1) { var k = (a + z) >> 1; if (Date.parse(ds[k]) < t) a = k; else z = k; }
    var i = Math.abs(Date.parse(ds[a]) - t) < Math.abs(Date.parse(ds[z]) - t) ? a : z, cx = X(ds[i]);
    line.setAttribute("x1", cx); line.setAttribute("x2", cx); line.setAttribute("visibility", "visible");
    tip.innerHTML = day(ds[i]) + S.map(function (s) { return '<br><i style="background:' + s.color + '"></i>' + s.name + " <b>" + (ok(s.v[i]) ? spec.fmt(s.v[i]) : "—") + "</b>"; }).join("");
    tip.style.display = "block"; var w = tip.offsetWidth, l = cx * b.width / W; tip.style.left = Math.max(0, l + w + 14 > b.width ? l - w - 12 : l + 12) + "px"; tip.style.top = "8px";
  };
  svg.onpointerleave = function () { line.setAttribute("visibility", "hidden"); tip.style.display = "none"; };
}

/* ── paint ── */
function row(c) { return "<tr>" + c.join("") + "</tr>"; }
function td(v, n) { return "<td" + (n ? ' class="n"' : "") + ">" + v + "</td>"; }
function th(v, n) { return "<th" + (n ? ' class="n"' : "") + ">" + v + "</th>"; }
function paint(D, R) {
  var W = D.weekly, C = W.cols, dates = W.dates, n = dates.length, M = {}, DY = D.daily, st = D.stress;
  charts = [];
  D.momentum.forEach(function (m) { M[m.id] = m; });
  var res = M.WRBWFRBL, avg = M.WRESBAL, nl = M.NETLIQ, a1 = D.attribution["1"], rw = reservesWord(res), inc = R.state === "INCOMPLETE";
  var hot = R.gauges.filter(function (g) { return g.state === "UNUSUAL" || g.state === "EXTREME"; });
  var off = R.gauges.filter(function (g) { return g.state === "NO DATA"; });
  var near = R.gauges.filter(function (g) { return g.state === "NORMAL" && g.pct3y >= 90; });
  var offText = off.length ? " Without data: " + off.map(function (g) { return "<b>" + g.name + "</b> (" + g.why + ")"; }).join(", ") + "." : "";
  $("asof").innerHTML = "Balance sheet as of <b>" + day(D.as_of) + "</b> · funding rates as of <b>" + day(st.as_of) + "</b>";

  /* 01 */
  var top = movers(a1, 3), sofr = R.gauges[0], calm = R.state === "NORMAL";
  var card = function (q, a, p) { return '<div class="card"><div class="q">' + q + '</div><div class="a">' + a + "</div>" + p + "</div>"; };
  var share = function (x) { return x.effect * a1.reserves > 0 && Math.abs(a1.reserves) > 5000 ? " (" + f(100 * x.effect / a1.reserves, 0) + "% of the " + (a1.reserves < 0 ? "fall" : "rise") + ")" : ""; };
  $("headline").textContent = headline(D, R, res);
  $("answers").innerHTML =
    card("Are bank reserves rising or falling?", R.balance ? rw.word : "OUT OF DATE", '<p><b class="num">' + usd(res.level) + "</b> on " + day(res.as_of) + ', <b class="num">' + dusd(res.d1) + "</b> in the week (" + sgn(rw.pct, 1, "%") + ").</p><p>4 weeks: <b class=\"num\">" + dusd(res.d4) + "</b>. 13 weeks: <b class=\"num\">" + dusd(res.d13) + "</b>.</p><p>Weekly average: <b class=\"num\">" + usd(avg.level) + "</b>, " + dusd(avg.d1) + ".</p>") +
    card("What moved them?", R.balance ? top[0].name : "OUT OF DATE", "<p>" + top.map(function (x) { return moverText(x) + share(x); }).join(".<br>") + ".</p>") +
    card("Is there a dollar funding squeeze?", chip(R.state), "<p>" + (inc ? "Current data is missing. No reading." : hot.length ? hot.map(function (g) { return "<b>" + g.name + "</b> " + g.state.toLowerCase(); }).join(", ") + "." : "No gauge is unusual.") + offText + "</p><p>SOFR is <b class=\"num\">" + sgn(sofr.last, 0) + " bp</b> from IORB (" + day(sofr.as_of) + ").</p>" + (st.calendar ? "<p>" + st.calendar + ": pressure around this date is usual.</p>" : "")) +
    card("If the dollar moves, where do I look?", inc ? "No reading yet" : calm ? "Not funding" : "Check funding first", "<p>" + (inc ? "Wait for the missing series." : calm ? "This page shows no squeeze that explains a dollar move. Look at rates in <b>POL</b> and <b>IYDT-2Y</b>, risk in <b>RISK-G8</b> and offshore dollars in <b>XCCY</b>." : "There is pressure here. See whether <b>XCCY</b> and <b>RISK-G8</b> confirm it before you credit rates in <b>POL</b> or <b>IYDT-2Y</b>.") + "</p>");

  /* 02 */
  function att(k) {
    var A = D.attribution[k], mx = Math.max.apply(0, A.rows.map(function (r) { return Math.abs(r.effect); }).concat(Math.abs(A.reserves)));
    var bar = function (name, v, c) { return '<div class="bar ' + (v < 0 ? "neg" : "pos") + (c || "") + '"><span>' + name + '</span><span class="track"><span class="fill" style="width:' + (50 * Math.abs(v) / mx).toFixed(2) + '%"></span></span><span class="num">' + bn(v) + "</span></div>"; };
    $("att").innerHTML = "<h3>" + day(A.from) + " → " + day(A.to) + '</h3><div class="sub">Effect on reserves, $ billions. Orange takes reserves out, blue adds them</div><div style="margin-top:12px">' +
      A.rows.map(function (r) { return bar(r.name, r.effect); }).join("") + bar("Change in reserves", A.reserves, " sum") + '</div><p class="note">The items add up to the published change' + (Math.abs(A.check) <= 5 ? " (difference: $" + f(A.check, 0) + "M, rounding)" : "") + ". A high TGA is not a drain by itself: only its change moves reserves. A rise means the Treasury took in more cash than it paid out.</p>";
    [].forEach.call($("attBtns").children, function (b) { b.setAttribute("aria-pressed", b.dataset.k === k); });
  }
  $("attBtns").innerHTML = [["1", "1 week"], ["4", "4 weeks"], ["13", "13 weeks"]].map(function (x) { return '<button data-k="' + x[0] + '">' + x[1] + "</button>"; }).join("");
  $("attBtns").onclick = function (e) { if (e.target.dataset.k) att(e.target.dataset.k); }; att("1");

  /* 03 */
  var T = function (k) { return C[k].map(function (v) { return v / 1e6; }); }, B = function (k) { return C[k].map(function (v) { return v / 1e3; }); };
  var fT = function (v) { return "$" + v.toFixed(3) + "T"; }, fB = function (v) { return "$" + f(v, 1) + "bn"; }, fbp = function (v) { return sgn(v, 0, " bp"); }, fp = function (v) { return v.toFixed(2) + "%"; };
  chart("c_res", {label: "Reserve balances and net liquidity", h: 320, dates: dates, fmt: fT, series: [{name: "Reserves", color: BLUE, v: T("WRBWFRBL")}, {name: "Net liquidity", color: ORANGE, v: T("NETLIQ")}]});
  var dv = D.divergence, other = res.d1 - nl.d1;
  $("div").innerHTML = "<h3>Do they agree this week?</h3><div class=\"sub\">Wednesday to Wednesday</div><div class=\"a\" style=\"margin-top:10px\">" + (dv.now ? "No: opposite signs" : "Yes: same direction") + "</div><table>" +
    row([th(""), th("Level", 1), th("1 week", 1), th("13 weeks", 1)]) + row([td("Reserves"), td(usd(res.level), 1), td(dusd(res.d1), 1), td(dusd(res.d13), 1)]) + row([td("Net liquidity"), td(usd(nl.level), 1), td(dusd(nl.d1), 1), td(dusd(nl.d13), 1)]) + row([td("Difference: currency, foreign repo pool and other items"), td("", 1), td(dusd(other), 1), td(dusd(res.d13 - nl.d13), 1)]) +
    '</table><p class="note">They moved in opposite directions in <b>' + dv.opposite_52w + "</b> of the last 52 weeks and in " + dv.opposite + " of " + dv.weeks + " since 2015. Over 13 weeks they " + (res.d13 * nl.d13 < 0 ? "<b>disagree</b> now" : "agree now") + ". When they disagree, trust reserves.</p>";

  /* 04 */
  $("adq").innerHTML = ["assets", "deposits", "gdp"].map(function (k) { var a = D.adequacy[k]; return '<div class="card"><h3>' + a.name + (a.est ? '<span class="est">EST</span>' : "") + '</h3><div class="sub">' + day(a.as_of) + (a.est ? " · GDP of the quarter from " + day(a.denominator_as_of) : "") + " · revised data" + '</div><div class="big num">' + fp(a.value) + '</div><p><b class="num">' + sgn(a.value - a.sep2019, 1) + '</b> points against 18 Sep 2019. Higher than ' + f(a.pct_all, 0) + "% of the weeks since 2015.</p><div id=\"c_" + k + '"></div></div>'; }).join("");
  ["assets", "deposits", "gdp"].forEach(function (k) { var a = D.adequacy[k]; chart("c_" + k, {label: a.name, h: 230, dates: dates, fmt: fp, ref: {y: a.sep2019, label: "18 Sep 2019"}, series: [{name: "Ratio, %", color: BLUE, v: a.col}]}); });

  /* 05 */
  var dl = DY.dates.length - 1;
  while (dl > 0 && !ok(DY.cols.disp[dl])) dl--;
  var cov = coverage(R), per = persistence(D, R);
  $("stress").innerHTML = "<h3>Funding state</h3><div class=\"sub\">Common date of the reading: " + day(st.as_of) + '</div><div class="a" style="margin:12px 0">' + chip(R.state) + "</div><p>" + (inc ? "Current data is missing. No reading." : hot.length ? "Unusual now: " + hot.map(function (g) { return "<b>" + g.name + "</b>"; }).join(", ") + "." : "No gauge is unusual.") + offText + near.map(function (g) { return " <b>" + g.name + "</b> is high for its three years (percentile " + f(g.pct3y, 0) + ")."; }).join("") + (st.calendar ? " " + st.calendar + ": pressure around this date is usual." : "") + "</p>" +
    st.later.map(function (x) { return '<p style="margin-top:8px">After that date, not judged yet: <b>' + x.name + "</b> " + day(x.date) + ', <b class="num">' + usd(x.value) + "</b>.</p>"; }).join("") +
    '<p style="margin-top:8px">Gauges with data: prices <b class="num">' + cov.price + '</b>, facilities <b class="num">' + cov.facility + "</b>." + (per ? " This state has lasted <b class=\"num\">" + (per.before ? "" : "over ") + per.sessions + " session" + (per.sessions === 1 ? "" : "s") + "</b>" + (per.before ? "; before it, " + per.before : "") + "." : "") + "</p>" +
    '<p style="margin-top:8px">SOFR volume <b class="num">' + usd(DY.cols.vol[dl]) + '</b>. Spread between the dearest and cheapest 1% of trades <b class="num">' + f(DY.cols.disp[dl], 0) + " bp</b>.</p>";
  var cnt = {}; st.history.forEach(function (h) { cnt[h[1]] = (cnt[h[1]] || 0) + 1; });
  $("strip").innerHTML = '<div class="strip">' + st.history.map(function (h) { return '<span title="' + day(h[0]) + ": " + h[1] + '" style="background:' + STRIP[h[1]] + '"></span>'; }).join("") + '</div><div style="display:flex;justify-content:space-between;color:var(--t3);font-size:15.5px;margin-top:5px"><span>' + day(st.history[0][0]) + "</span><span>" + day(st.history[st.history.length - 1][0]) + '</span></div><div class="key">' + Object.keys(STRIP).filter(function (k) { return cnt[k]; }).map(function (k) { return '<span><i style="height:12px;vertical-align:-1px;background:' + STRIP[k] + '"></i>' + k + " " + cnt[k] + "</span>"; }).join("") + "</div>";
  var val = function (g, v) { return !ok(v) ? "—" : g.unit === "bp" ? sgn(v, 0, " bp") : usd(v); };
  $("gauges").innerHTML = "<thead>" + row([th("Gauge"), th("Family"), th("Latest", 1), th("Date", 1), th("Value judged", 1), th("3-year percentile", 1), th("Stress side starts", 1), th("State")]) + "</thead><tbody>" + R.gauges.map(function (g) {
    return row([td(g.name), td(g.family === "price" ? "Price" : "Facility"), td(val(g, g.last), 1), td(g.as_of ? day(g.as_of) : "—", 1), td(val(g, g.judged), 1), td(ok(g.pct3y) ? f(g.pct3y, 0) : "—", 1), td((g.anchor_op === ">" ? "above " : "from ") + (g.unit === "bp" ? "0 bp" : usd(g.anchor)), 1), td(chip(g.state) + (g.why ? " " + g.why : ""))]); }).join("") + "</tbody>";
  $("gnote").textContent = "A high percentile alone is not stress: the gauge must also be on the stress side of its anchor. For facilities the anchor is 0.1% of reserves, so a jump from a tiny base does not count.";
  var dc = DY.cols, dB = function (k) { return dc[k].map(function (v) { return ok(v) ? v / 1e3 : v; }); };
  chart("c_sofr", {label: "SOFR and EFFR against IORB", dates: DY.dates, fmt: fbp, zero: 1, series: [{name: "SOFR − IORB", color: BLUE, v: dc.sofr_iorb}, {name: "EFFR − IORB", color: ORANGE, v: dc.effr_iorb}]});
  chart("c_tail", {label: "Repo tail", dates: DY.dates, fmt: fbp, zero: 1, series: [{name: "Tail", color: BLUE, v: dc.tail}]});
  chart("c_srf", {label: "Fed overnight repo operations", dates: DY.dates, fmt: fB, zero: 1, series: [{name: "Take-up", color: BLUE, v: dB("srf")}]});
  chart("c_fac", {label: "Primary credit and swap lines", dates: dates, fmt: fB, zero: 1, series: [{name: "Primary credit", color: BLUE, v: B("WLCFLPCL")}, {name: "Dollar swap lines", color: ORANGE, v: B("SWPT")}]});

  /* 06 */
  $("mom").innerHTML = "<thead>" + row([th("Series"), th("Level", 1), th("1 week", 1), th("4 weeks", 1), th("13 weeks", 1), th("52 weeks", 1), th("Acceleration", 1), th("Z, 52 weeks", 1), th("3-year percentile", 1), th("Streak", 1)]) + "</thead><tbody>" + D.momentum.map(function (m) {
    return row([td(m.name), td(f(m.level / 1000, 1), 1)].concat(["d1", "d4", "d13", "d52", "accel"].map(function (k) { return td(ok(m[k]) ? bn(m[k]) : "—", 1); }), [td(sgn(m.z52, 1), 1), td(ok(m.pct3y) ? f(m.pct3y, 0) : "—", 1), td(m.streak ? Math.abs(m.streak) + (m.streak > 0 ? " up" : " down") : "0", 1)])); }).join("") + "</tbody>";

  /* 07 */
  var bs = [["WALCL", "Fed total assets", "$ trillions", T, fT], ["TREAST", "Treasuries held by the Fed", "$ trillions", T, fT], ["WSHOMCB", "Mortgage-backed securities held by the Fed", "$ trillions", T, fT], ["WDTGAL", "Treasury account (TGA)", "$ billions", B, fB], ["WLRRAOL", "Reverse repos, others", "$ billions", B, fB], ["WLRRAFOIAL", "Foreign official repo pool", "$ billions", B, fB]];
  $("bs").innerHTML = bs.map(function (b) { var m = M[b[0]]; return '<div class="card"><h3>' + b[1] + '</h3><div class="sub">Wednesday level, ' + b[2] + '</div><p style="margin-top:6px"><b class="num" style="font-size:22px">' + usd(m.level) + "</b> &nbsp;1 week " + dusd(m.d1) + " · 13 weeks " + dusd(m.d13) + "</p>" + (b[0] === "WLRRAOL" ? "<p>Of which the ON RRP facility, latest operation " + day(D.status.find(function (s) { return s.id === "RRPONTTLD"; }).last) + ": <b class=\"num\">" + usd(D.status.find(function (s) { return s.id === "RRPONTTLD"; }).value) + "</b></p>" : b[0] === "WDTGAL" ? "<p>Weekly average: <b class=\"num\">" + usd(M.WTREGEN.level) + "</b>, " + dusd(M.WTREGEN.d1) + " in the week</p>" : "") + '<div id="b_' + b[0] + '"></div></div>'; }).join("");
  bs.forEach(function (b) { chart("b_" + b[0], {label: b[1], h: 220, dates: dates, fmt: b[4], series: [{name: b[1], color: BLUE, v: b[3](b[0])}]}); });

  /* 08 */
  var cu = M.WMTSECL1;
  chart("c_cus", {label: "Foreign custody", h: 290, dates: dates, fmt: fT, series: [{name: "Custody", color: BLUE, v: T("WMTSECL1")}]});
  $("cus").innerHTML = "<h3>Movement</h3><div class=\"sub\">" + day(cu.as_of) + '</div><div class="big num">' + usd(cu.level) + "</div><table>" + [["1 week", cu.d1], ["4 weeks", cu.d4], ["13 weeks", cu.d13], ["52 weeks", cu.d52]].map(function (x) { return row([td(x[0]), td(dusd(x[1]), 1)]); }).join("") + row([td("Z of this week’s move"), td(sgn(cu.z52, 1), 1)]) + row([td("3-year percentile"), td(f(cu.pct3y, 0), 1)]) + "</table><p class=\"note\">" + (cu.d4 < 0 && cu.d13 < 0 ? "Falling over 4 and 13 weeks." : cu.d4 > 0 && cu.d13 > 0 ? "Rising over 4 and 13 weeks." : "4 and 13 weeks disagree: no clear trend.") + " TIC data from the Treasury is the later check.</p>";

  /* 09 */
  $("scen").innerHTML = conditions(D, R).map(function (s) {
    var on = s.status === "OBSERVED HERE" || s.status === "PARTIAL MATCH";
    return '<div class="card"' + (on ? ' style="border-color:var(--gold)"' : "") + "><h3>" + s.name + '</h3><div style="margin:8px 0">' + chip(s.status) + (on ? ' <span class="chip sx">EXTERNAL CONFIRMATION REQUIRED</span>' : "") + '</div><ul class="cond">' + s.here.map(function (x, i) { return '<li class="' + (x[1] ? "hit" : "miss") + '">' + (x[1] ? "✓ " : "✗ ") + x[0] + (i ? "" : " (defines the scenario)") + "</li>"; }).join("") + "</ul><p>Confirm in: <b>" + s.suite + '</b></p><p style="margin-top:6px">What it would mean: ' + s.read + "</p></div>"; }).join("");

  /* 10 */
  var HC = [["WALCL", "Fed assets"], ["TREAST", "Treasuries"], ["WSHOMCB", "MBS"], ["WLCFLPCL", "Primary credit"], ["WLFN", "Currency"], ["WDTGAL", "TGA"], ["WLRRAOL", "Reverse repos, others"], ["WLRRAFOIAL", "Foreign repo pool"], ["WRBWFRBL", "Reserves"], ["NETLIQ", "Net liquidity"]];
  var hist = function (lim) {
    var o = ""; for (var i = n - 1; i >= Math.max(0, n - lim); i--) { var g = function (k) { return i ? (C[k][i] - C[k][i - 1]) : null; };
      o += row([td(dates[i])].concat(HC.map(function (h) { return td(f(C[h[0]][i] / 1000, 1), 1); }), [td(i ? bn(g("WRBWFRBL")) : "—", 1), td(i ? bn(g("NETLIQ")) : "—", 1), td(i ? sgn(100 * g("NETLIQ") / C.NETLIQ[i - 1], 2, "%") : "—", 1)])); }
    $("hist").innerHTML = "<thead>" + row([th("Wednesday")].concat(HC.map(function (h) { return th(h[1], 1); }), [th("Reserves, change", 1), th("Net liquidity, change", 1), th("Net liquidity, %", 1)])) + "</thead><tbody>" + o + "</tbody>"; };
  hist(26); var full = false;
  $("more").onclick = function () { full = !full; hist(full ? 1e6 : 26); this.textContent = full ? "Show last 26 weeks" : "Show all weeks"; };
  $("csv").onclick = function () { var ks = Object.keys(C), t = "wednesday," + ks.join(",") + "\n" + dates.map(function (d, i) { return d + "," + ks.map(function (k) { return C[k][i]; }).join(","); }).join("\n"); var a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([t], {type: "text/csv"})); a.download = "usd_liquidity_desk_" + D.as_of + ".csv"; a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000); };

  /* 11 */
  $("checks").innerHTML = "<thead>" + row([th("Line checked"), th("Against"), th("Weeks", 1), th("Largest difference ever", 1), th("This week", 1)]) + "</thead><tbody>" + D.checks.map(function (c) { return row([td(c.name), td(c.lines), td(f(c.weeks, 0), 1), td("$" + f(c.max, 0) + "M", 1), td("$" + f(c.last, 0) + "M", 1)]); }).join("") + "</tbody>";
  $("rev").innerHTML = D.revision_log.length ? D.revision_log.slice(0, 6).map(function (r) { var x = r.items[0]; return "<p>Seen " + day(r.seen) + ": <b>" + r.n + "</b> past value" + (r.n > 1 ? "s" : "") + " changed. " + x.series + " " + day(x.date) + ": " + (x.unit === "bp" ? sgn(x.old, 0, " bp") + " → " + sgn(x.new, 0, " bp") : "$" + f(x.old, 0) + "M → $" + f(x.new, 0) + "M") + ".</p>"; }).join("") : '<p style="margin-top:6px">None since this file was first published. When the Fed changes a past value, it is listed here.</p>';
  $("rev").innerHTML += D.accepted_losses.map(function (x) { return "<p>" + day(x.seen) + ", value withdrawn by its source: " + x.series + " " + day(x.date) + (x.old == null ? "" : ", was " + f(x.old, 2).replace(/\.00$/, "")) + ". Reason: " + esc(x.reason) + ".</p>"; }).join("");
  $("foot").textContent = "Engine v" + D.version + " · file built " + tz(D.generated_at) + " Malabo · sources: Federal Reserve H.4.1 and H.8, New York Fed and BEA, through FRED · context only, VOTE 0.";
}
function tz(iso) { return new Date(iso).toLocaleString("en-GB", {timeZone: "Africa/Malabo", weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"}); }
function health(D, R, t) {
  var c = {FRESH: 0, DUE: 0, LATE: 0};
  $("stat").innerHTML = "<thead>" + row([th("Series"), th("FRED code"), th("Source"), th("Frequency"), th("Basis"), th("Latest", 1), th("Date", 1), th("Next one due (Malabo)", 1), th("State")]) + "</thead><tbody>" + D.status.map(function (s) { var x = R.status[s.id]; c[x]++; return row([td(s.name), td(s.id), td(s.source), td(LEGEND[s.freq]), td(s.basis), td(s.unit === "pct" ? s.value.toFixed(2) + "%" : usd(s.value), 1), td(day(s.last), 1), td(s.est ? tz(s.due).replace(/,? \d\d:\d\d$/, "") + '<span class="est">EST</span>' : tz(s.due), 1), td(chip(x))]); }).join("") + "</tbody>";
  $("health").innerHTML = "Data: <b>" + c.FRESH + " fresh</b>" + (c.DUE ? " · <b class=\"s1\">" + c.DUE + " due</b>" : "") + (c.LATE ? " · <b class=\"s3\">" + c.LATE + " late</b>" : "");
  $("latebox").hidden = !c.LATE;
  var nx = D.next_release; if (nx) { var ms = Date.parse(nx.at) - t, h = Math.floor(ms / 36e5); $("next").innerHTML = tz(nx.at) + " Malabo" + (ms > 0 ? " (in " + (h >= 48 ? Math.floor(h / 24) + " days" : h + "h " + Math.floor(ms % 36e5 / 6e4) + "m") + ")" : " (time passed, waiting for the file)") + (nx.official ? "" : '<span class="est">EST</span>'); }
}
function ranges() {
  [].forEach.call(document.querySelectorAll(".rng"), function (el) {
    el.innerHTML = "Charts: " + [[1, "1Y"], [3, "3Y"], [5, "5Y"], [0, "Since 2015"]].map(function (x) { return '<button data-r="' + x[0] + '" aria-pressed="' + (x[0] === range) + '">' + x[1] + "</button>"; }).join("");
    el.onclick = function (e) { if (e.target.dataset.r == null) return; var y = el.getBoundingClientRect().top; range = +e.target.dataset.r; ranges(); redraw(); scrollBy(0, el.getBoundingClientRect().top - y); };
  });
}
function redraw() { charts.forEach(function (c) { draw(c[0], c[1]); }); }
function clock() { var o = function (z) { return new Date().toLocaleTimeString("en-GB", {timeZone: z, hour: "2-digit", minute: "2-digit"}); }; $("clock").textContent = o("Africa/Malabo") + " Malabo · " + o("America/New_York") + " New York"; }
async function get(url) { var c = new AbortController(), t = setTimeout(function () { c.abort(); }, 15000); try { var r = await fetch(url, {signal: c.signal, cache: "no-cache"}); if (!r.ok) throw new Error("HTTP " + r.status); var d = await r.json(); if (d.schema !== "usd-liquidity-desk-v1") throw new Error("unexpected file"); return d; } finally { clearTimeout(t); } }
var DATA = null, painted = "";
/* Every minute the reading is worked out again with the clock. If anything changed, the whole page is painted again. */
function tick() {
  var now = Date.now(), R = reading(DATA, now);
  if (R.key !== painted) { paint(DATA, R); painted = R.key; }
  health(DATA, R, now);
}
async function load() {
  var local = /^(localhost|127\.0\.0\.1)$/.test(location.hostname), own = "data/usd_liquidity_desk.json";
  if (root.USD_DESK_DATA) return root.USD_DESK_DATA;
  try { return await get(local ? own : RAW); } catch (e) { return await get(own); }
}
(async function () {
  clock(); setInterval(clock, 1e4);
  try { DATA = await load(); } catch (e) { $("asof").textContent = "No data"; $("fail").textContent = "The data file could not be read (" + e.message + "). No numbers are shown. Reload in a few minutes."; $("fail").style.display = "block"; return; }
  $("body").hidden = false; ranges(); tick(); setInterval(tick, 6e4);
  /* A page left open picks up new files by itself; an older copy never replaces a newer one. */
  setInterval(async function () { try { var d = await load(); if (d.generated_at > DATA.generated_at) { DATA = d; tick(); } } catch (e) { /* keep the current file; its dates tell its age */ } }, 6e5);
  var w = innerWidth, t; addEventListener("resize", function () { if (innerWidth === w) return; w = innerWidth; clearTimeout(t); t = setTimeout(redraw, 150); });
  if (location.hash) { var s = document.querySelector(location.hash); if (s) s.scrollIntoView(); }
})();
})(typeof globalThis !== "undefined" ? globalThis : this);
