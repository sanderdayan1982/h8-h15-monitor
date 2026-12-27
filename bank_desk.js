/* US Bank Credit & Funding Desk — page. The engine (engine/bank_desk.py) computes; this file only paints.
   Rules: docs/US_BANK_DESK_REGLAS.md */
(function (root) {
"use strict";
var RAW = "https://raw.githubusercontent.com/sanderdayan1982/h8-h15-monitor/main/data/us_bank_desk.json", OWN = "data/us_bank_desk.json", SCHEMA = "us-bank-desk-v1";
var BLUE = "#338ced", ORANGE = "#e76624", AQUA = "#00a888", MIN = "\u2212", EST = '<span class="est">EST</span>';
var STATE_CLASS = {NORMAL: "s0", WATCH: "s1", "PARTIAL MATCH": "s1", PRESSURE: "s2", "FUNDING STRESS": "s3", "SEVERE STRESS": "s3",
  UNUSUAL: "s1", EXTREME: "s3", FRESH: "s0", DUE: "s1", LATE: "s3", FAST: "neu", SLOW: "org", SHRINKING: "org", "NET LOAN CONTRACTION": "org", "DOLLARS IN": "neu", "DOLLARS OUT": "org", "NOT DISCOUNTED": "s1", "UNDER REVIEW": "s1"};
var STRIP = {
  funding: {NORMAL: "#1e3a2a", WATCH: "#fab219", PRESSURE: "#ec835a", "FUNDING STRESS": "#e5484d", "SEVERE STRESS": "#ff9ea0", INCOMPLETE: "#4a566a"},
  credit: {SHRINKING: "#e76624", SLOW: "#8a4a2a", NORMAL: "#2a3547", FAST: "#338ced", INCOMPLETE: "#4a566a"},
  bridge: {"DOLLARS OUT": "#e76624", "LITTLE CHANGED": "#2a3547", "DOLLARS IN": "#338ced", INCOMPLETE: "#4a566a"}};
var LEGEND = {H8: "Weekly", Q: "Quarterly"};

/* ── formats ── */
function ok(v) { return typeof v === "number" && isFinite(v); }
function f(v, d) { return Math.abs(v).toFixed(d).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return "&#" + c.charCodeAt(0) + ";"; }); }
function neg0(v, d) { return Number(Math.abs(v).toFixed(d)) === 0; }
function sgn(v, d, unit) { if (!ok(v)) return "—"; return (neg0(v, d) ? "" : v < 0 ? MIN : "+") + f(v, d) + (unit || ""); }
function bn(v, d) { return sgn(v / 1000, d == null ? 1 : d); }
function level(v) { return bn(v).replace("+", ""); }   // a level keeps its minus sign
function usd(v) {                       // level, input in $ millions
  if (!ok(v)) return "—";
  var a = Math.abs(v), s = v < 0 ? MIN : "";
  return s + "$" + (a >= 1e6 ? (a / 1e6).toFixed(3) + "T" : a >= 1e3 ? f(a / 1e3, 1) + "bn" : f(a, 0) + "M");
}
function dusd(v) { return !ok(v) ? "—" : (v < 0 ? MIN : v > 0 ? "+" : "") + usd(Math.abs(v)); }
function day(iso) { var p = iso.split("-"); return +p[2] + " " + "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ")[p[1] - 1] + " " + p[0]; }
function chip(s) { return '<span class="chip ' + (STATE_CLASS[s] || "sx") + '">' + s + "</span>"; }
function live(s, now) { return now < Date.parse(s.due) ? "FRESH" : now <= Date.parse(s.late) ? "DUE" : "LATE"; }

/* What still counts at this moment. One late H.8 series is enough: the release comes out as a whole. */
function reading(D, now) {
  var st = {}; D.status.forEach(function (s) { st[s.id] = live(s, now); });
  var late = D.status.some(function (s) { return s.freq === "H8" && st[s.id] === "LATE"; });
  return {status: st, late: late, gdpLate: st.GDP === "LATE", credit: late ? "INCOMPLETE" : D.credit, funding: late ? "INCOMPLETE" : D.funding.state,
    bridge: late ? "INCOMPLETE" : D.bridge, key: JSON.stringify([st, D.generated_at])};
}
function byId(list, k) { return list.find(function (x) { return (x.id || x.key) === k; }); }
/* Weeks that the present state has lasted, and the one before. */
function persistence(D, R, col) {
  var h = D.history, i = h.length - 1, s = [R.credit, R.funding, R.bridge][col - 1];
  if (!h.length || h[i][col] !== s) return null;
  while (i >= 0 && h[i][col] === s) i--;
  return {weeks: h.length - 1 - i, before: i >= 0 ? h[i][col] : null};
}
function lasted(p) { return p ? "For " + (p.before ? "" : "over ") + p.weeks + " week" + (p.weeks === 1 ? "" : "s") + (p.before ? "; before it, " + p.before : "") + "." : ""; }
/* Lines with a rare change over 4 or 13 weeks. Sums that repeat another line are left out. */
function outliers(D) {
  var o = [];
  D.momentum.forEach(function (m) {
    if (["HF", "OD", "TA", "CRE", "TS"].indexOf(m.id) >= 0) return;
    [4, 13].forEach(function (n) { var p = m["pct" + n]; if (ok(p) && (p >= 95 || p <= 5)) o.push({name: m.name, weeks: n, change: m["d" + n], pct: p, est: m["j" + n] !== 0}); });
  });
  return o.sort(function (a, b) { return Math.abs(b.pct - 50) - Math.abs(a.pct - 50); });
}
/* Each scenario has one condition that defines it. Without it, the scenario is not active, whatever else is true. */
function conditions(D, R) {
  var w = D.who["13"], g = {}, u = {};
  D.funding.gauges.forEach(function (x) { g[x.key] = x.state; }); D.groups.forEach(function (x) { u[x.key] = x.cols; });
  var now = function (t) { return " (now " + t + ")"; };
  var pc = w.total > 0 && !fallers(w).length ? now((100 * w.hf / w.total).toFixed(1) + "%, " + Math.abs(100 * w.hf / w.total - 50).toFixed(1) + " points " + (w.hf >= w.total / 2 ? "above" : "below") + " half" + (w.jump ? " " + EST : "")) : w.total > 0 ? now(dusd(w.hf) + " of " + dusd(w.total) + "; half is " + dusd(w.total / 2) + (w.jump ? " " + EST : "")) : "";
  /* distance from a number to its limit, taken from the rounded number that is on the screen */
  var gap = function (v, limit, n) { return Math.abs(+v.toFixed(n) - limit).toFixed(n) + " points " + (+v.toFixed(n) >= limit ? "above" : "below") + " "; };
  var des = D.funding.gauges.find(function (x) { return x.key === "DES"; }), nd = byId(D.momentum, "ND");
  var ci = w.rows.find(function (x) { return x.key === "CI"; }).change, cash = byId(D.momentum, "CA"), hot = function (k) { return g[k] === "UNUSUAL" || g[k] === "EXTREME"; };
  return [
    {name: "A · Credit reaches households and businesses", read: "Rising loans create deposits and spending power in the real economy. It supports activity. Whether that lifts rates or the dollar is for the suite to say.",
      here: [["Households and businesses take at least half of the rise in loans, 13 weeks" + pc, w.total > 0 && w.hf >= w.total / 2], ["Bank credit is NORMAL or FAST", R.credit === "NORMAL" || R.credit === "FAST"], ["Business loans rose", ci > 0]],
      suite: "POL and IYDT-2Y"},
    {name: "B · Net loan contraction", read: "Repayments, sales and write-offs are larger than the new loans. The H.8 does not say which, or whether banks refuse or borrowers do not ask. Some sectors can still grow: see section 02.",
      here: [["Loans fell over 13 weeks" + (w.base ? now(sgn(100 * w.total / w.base, 2, "%") + ", " + gap(100 * w.total / w.base, 0, 2) + "zero" + (w.jump ? " " + EST : "")) : ""), w.total < 0], ["Business loans fell", ci < 0], ["Securities or cash rose", w.securities > 0 || cash.d13 > 0]], suite: "RISK-G8, CRD and Curve"},
    {name: "C · Small banks lose deposits", read: "The deposits can move to another bank or to the Treasury, or disappear when loans are repaid. The banks may borrow more, use their cash or sell assets. This page does not see which bank or why.",
      here: [["The fall in small-bank deposits is unusual" + (ok(des.value) ? now(sgn(-des.value, 2, "%") + ", " + gap(-des.value, -des.anchor, 2) + "the limit of " + sgn(-des.anchor, 2, "%") + (ok(des.pct3y) ? "; percentile " + (100 - des.pct3y).toFixed(1) + ", it needs 5 or less" : "")) : ""), hot("DES")], ["Large-bank deposits rose, 4 weeks", u.L.DE.d4 > 0], ["Small-bank borrowings rose, 4 weeks", u.S.BO.d4 > 0]], suite: "BANKS and RISK-G8"},
    {name: "D · More funding from offices abroad", read: "It can be a need for cash, or just earning the interest the Fed pays on reserves. It is a net balance, not a measured flow of dollars. XCCY helps to judge whether it fits funding pressure. It does not prove the reason.",
      here: [["The state is DOLLARS IN" + (ok(nd.pct4) ? now("percentile " + nd.pct4.toFixed(1) + ", " + gap(nd.pct4, 80, 1) + "the limit of 80" + (nd.d4 > 0 ? "" : "; and it is not a rise")) : ""), R.bridge === "DOLLARS IN"], ["Cash of foreign banks in the US rose, 4 weeks", u.F.CA.d4 > 0], ["Their loans to nonbank financials, or their securities, rose, 4 weeks", u.F.NF.d4 > 0 || u.F.SEC.d4 > 0]], suite: "XCCY"}
  ].map(function (s) {
    s.met = s.here.filter(function (x) { return x[1]; }).length;
    s.status = R.late || [R.credit, R.funding, R.bridge].indexOf("INCOMPLETE") >= 0 ? "INCOMPLETE" : !s.here[0][1] ? "NOT ACTIVE" : s.met === s.here.length ? "OBSERVED HERE" : "PARTIAL MATCH";
    return s;
  });
}
/* Loans can fall in total while some sectors grow, and the other way round. Both sides are always shown. */
function risers(w) { return w.rows.filter(function (x) { return x.change > 0; }).sort(function (a, b) { return b.change - a.change; }); }
function fallers(w) { return w.rows.filter(function (x) { return x.change < 0; }).sort(function (a, b) { return a.change - b.change; }); }
/* A part of the total only makes sense if every sector moves the same way. */
function shares(w) { return w.total > 0 && !fallers(w).length; }
/* Notices of the last 52 weeks that the numbers of today cannot fully trust. */
function doubts(D) {
  var from = D.weekly.dates[Math.max(0, D.weekly.dates.length - 53)], old = function (x) { return x.date > from; };
  return {unread: D.notices.items.filter(function (x) { return x.items === null && old(x); }).map(function (x) { return x.date; }), review: D.notices.review.filter(old).map(function (x) { return x.date; })};
}
function flat(g) { return Math.abs(g) < 0.005; }
/* One sentence with what is known, and nothing else. */
function headline(D, R) {
  if (R.late || R.credit === "INCOMPLETE") return "There is no reading: the H.8 is late or incomplete. This page gives no dollar direction.";
  var w = D.who["13"], up = risers(w);
  return (flat(byId(D.momentum, "CR").g13) ? "Bank credit has not changed over 13 weeks." : {FAST: "Bank credit is growing fast for its last three years.", NORMAL: "Bank credit is growing at a normal pace.", SLOW: "Bank credit is growing slowly for its last three years.", SHRINKING: "Bank credit is shrinking."}[R.credit]) +
    (w.total > 0 ? " Loans rose" : w.total < 0 ? " Loans fell in total" : " Loans did not change in total") + (up.length ? "; the largest rise was in " + up[0].name.toLowerCase() : ", in every sector") + "." + " " +
    {NORMAL: "Bank funding is normal.", WATCH: "One bank funding gauge is unusual.", PRESSURE: "There is pressure in bank funding.", "FUNDING STRESS": "There is funding stress in one group of banks.", "SEVERE STRESS": "There is severe funding stress in one group of banks.", INCOMPLETE: "There is no funding reading."}[R.funding] +
    " This page gives no dollar direction.";
}
var API = {ok: ok, sgn: sgn, usd: usd, dusd: dusd, live: live, day: day, reading: reading, persistence: persistence, outliers: outliers, conditions: conditions, doubts: doubts, risers: risers, fallers: fallers, shares: shares, headline: headline, level: level};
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
  var W = D.weekly, C = W.cols, G = D.growth, dates = W.dates, n = dates.length, M = {}, w13 = D.who["13"];
  charts = [];
  D.momentum.forEach(function (m) { M[m.id] = m; });
  var e = function (j) { return j ? EST : ""; }, B = function (k) { return C[k].map(function (v) { return v / 1e3; }); }, T = function (k) { return C[k].map(function (v) { return v / 1e6; }); };
  var fB = function (v) { return usd(v * 1e3); }, fT = function (v) { return "$" + v.toFixed(3) + "T"; }, fp = function (v) { return sgn(v, 2, "%"); }, pc = function (v) { return ok(v) ? f(v, 0) : "—"; };
  var rare = function (p) { return ok(p) && (p >= 95 || p <= 5) ? "<b>" + f(p, 0) + "</b>" : pc(p); };
  $("asof").innerHTML = "Balance sheets as of Wednesday <b>" + day(D.as_of) + "</b>";

  /* 01 */
  var card = function (q, a, p) { return '<div class="card"><div class="q">' + q + '</div><div class="a">' + a + "</div>" + p + "</div>"; };
  var cr = M.CR, up = risers(w13), down = fallers(w13), hot = D.funding.gauges.filter(function (g) { return g.state === "UNUSUAL" || g.state === "EXTREME"; }), nd = M.ND, gr = {};
  D.groups.forEach(function (x) { gr[x.key] = x; });
  var share = function (v) { return shares(w13) ? " (" + f(100 * v / w13.total, 0) + "%)" : ""; };
  var sect = function (t, l) { return l.length ? "<p>" + (down.length ? t + ":<br>" : "") + l.map(function (x) { return x.name + ' <b class="num">' + dusd(x.change) + "</b>" + e(x.jump) + share(x.change); }).join(".<br>") + ".</p>" : ""; };
  $("headline").textContent = headline(D, R);
  $("answers").innerHTML =
    card("Is bank credit growing?", chip(R.credit), '<p><b class="num">' + dusd(cr.d13) + "</b>" + e(cr.j13) + " in 13 weeks, " + sgn(cr.g13, 2, "%") + ". That is more than in " + pc(cr.pct13) + "% of the last three years.</p><p>Loans <b class=\"num\">" + dusd(w13.total) + "</b>" + e(w13.jump) + ", securities <b class=\"num\">" + dusd(w13.securities) + "</b>.</p><p>" + lasted(persistence(D, R, 1)) + "</p><p>Then look at: <b>POL</b>, <b>IYDT-2Y</b>.</p>") +
    card("Where do loans grow?", w13.total < 0 ? chip("NET LOAN CONTRACTION") : up.length ? up[0].name : "No sector", (w13.total < 0 ? '<p>All loans <b class="num">' + dusd(w13.total) + "</b>" + e(w13.jump) + ".</p>" : "") + sect("Growing", w13.total < 0 || down.length ? up : up.slice(0, 3)) + sect("Falling", down) + "<p>Households and businesses together: <b class=\"num\">" + dusd(w13.hf) + "</b>" + e(w13.jump) + share(w13.hf) + ".</p><p>13 weeks. Then look at: <b>CRD</b>, <b>RISK-G8</b>.</p>") +
    card("Is bank funding under pressure?", chip(R.funding), "<p>" + (R.late ? "No reading." : hot.length ? hot.map(function (g) { return "<b>" + g.name + "</b> " + g.state.toLowerCase(); }).join(", ") + "." : "No gauge is unusual.") + '</p><p>Deposits in 4 weeks: large banks <b class="num">' + dusd(gr.L.cols.DE.d4) + '</b>, small banks <b class="num">' + dusd(gr.S.cols.DE.d4) + "</b>.</p><p>" + lasted(persistence(D, R, 2)) + "</p><p>Then look at: <b>BANKS</b>, <b>RISK-G8</b>.</p>") +
    card("More funding from offices abroad?", chip(R.bridge), '<p>Net debt to their own offices abroad: <b class="num">' + dusd(nd.d4) + "</b>" + e(nd.j4) + " in 4 weeks, <b class=\"num\">" + dusd(nd.d13) + "</b>" + e(nd.j13) + " in 13.</p><p>" + lasted(persistence(D, R, 3)) + "</p><p>Then look at: <b>XCCY</b>, which has the price.</p>");
  var q = doubts(D);
  $("doubt").hidden = !(q.unread.length + q.review.length);
  $("doubt").innerHTML = (q.unread.length ? "<p>" + chip("NOT DISCOUNTED") + " A Fed notice could not be used: " + q.unread.map(day).join(", ") + ". Changes that cross that week can include a jump that is not credit.</p>" : "") + (q.review.length ? "<p>" + chip("UNDER REVIEW") + " A Fed notice has changed: " + q.review.map(day).join(", ") + ". The numbers keep the earlier copy.</p>" : "") + "<p>See section 06.</p>";
  var out = outliers(D);
  $("outliers").innerHTML = out.length ? out.slice(0, 8).map(function (x) { return '<p style="padding:5px 0"><b>' + x.name + '</b>: <b class="num">' + dusd(x.change) + "</b>" + e(x.est) + " in " + x.weeks + " weeks. " + (x.pct >= 50 ? "Higher than " + f(x.pct, 0) : "Lower than " + f(100 - x.pct, 0)) + "% of the last three years.</p>"; }).join("") : "<p>Nothing is rare this week.</p>";

  /* 02 */
  function who(k) {
    var A = D.who[k], rows = A.rows.map(function (x) { return [x.name, x.change, x.jump]; });
    if (Math.abs(A.rest) > 5) rows.push(["Not itemised by the Fed", A.rest, 0]);
    var mx = Math.max.apply(0, rows.map(function (x) { return Math.abs(x[1]); }).concat(Math.abs(A.total), Math.abs(A.securities), Math.abs(A.credit)));
    var bar = function (name, v, j, c) { return '<div class="bar ' + (v < 0 ? "neg" : "pos") + (c || "") + '"><span>' + name + e(j) + '</span><span class="track"><span class="fill" style="width:' + (50 * Math.abs(v) / mx).toFixed(2) + '%"></span></span><span class="num">' + bn(v) + "</span></div>"; };
    $("who").innerHTML = "<h3>" + day(A.from) + " → " + day(A.to) + '</h3><div class="sub">Change without the reported jumps, $ billions</div><div style="margin-top:12px">' + rows.map(function (x) { return bar(x[0], x[1], x[2]); }).join("") + bar("All loans", A.total, A.jump, " sum") + bar("Securities", A.securities, 0) + bar("Bank credit", A.credit, A.jump, " sum") +
      '</div><p class="note">Balances: new loans minus repayments, sales and write-offs. ' + (A.base ? "Loans changed " + sgn(100 * A.total / A.base, 2, "%") + ". Points from each sector: " + rows.map(function (x) { return x[0].toLowerCase() + " " + sgn(100 * x[1] / A.base, 2); }).join(", ") + "." : "") + '</p><p class="note">Nonbank financials are private credit funds, brokers, mortgage lenders and similar firms. The loan can reach a business later, but this page cannot see it.</p>';
    [].forEach.call($("whoBtns").children, function (b) { b.setAttribute("aria-pressed", b.dataset.k === k); });
  }
  $("whoBtns").innerHTML = [["4", "4 weeks"], ["13", "13 weeks"], ["52", "52 weeks"]].map(function (x) { return '<button data-k="' + x[0] + '">' + x[1] + "</button>"; }).join("");
  $("whoBtns").onclick = function (ev) { if (ev.target.dataset.k) who(ev.target.dataset.k); }; who("13");
  chart("c_growth", {label: "Growth over 13 weeks", h: 330, dates: dates, fmt: fp, zero: 1, series: [{name: "Bank credit", color: BLUE, v: G.CR}, {name: "Loans", color: ORANGE, v: G.LL}, {name: "Deposits", color: AQUA, v: G.DE}]});
  var DS = [["CI", "Businesses", "Commercial and industrial loans"], ["RE", "Real estate", "Homes and commercial property"], ["CO", "Consumers", "Cards, cars and other"], ["NF", "Nonbank financials", "Funds, brokers and other lenders"], ["OT", "Other loans", "All that is not classified elsewhere"]];
  $("dest").innerHTML = DS.map(function (x) { var m = M[x[0]]; return '<div class="card"><h3>' + x[1] + '</h3><div class="sub">' + x[2] + '</div><p style="margin-top:6px"><b class="num" style="font-size:22px">' + usd(m.level) + "</b></p><p>13 weeks <b class=\"num\">" + dusd(m.d13) + "</b>" + e(m.j13) + ", " + sgn(m.g13, 1, "%") + ", percentile " + pc(m.pct13) + "</p><p>52 weeks <b class=\"num\">" + dusd(m.d52) + "</b>" + e(m.j52) + ", " + sgn(m.g52, 1, "%") + '</p><div id="d_' + x[0] + '"></div></div>'; }).join("") +
    '<div class="card"><h3>How to read these charts ' + EST + '</h3><p style="margin-top:6px">The line is today’s level carried back without the jumps the Fed reports. In January 2025 the Fed moved $245.1bn into nonbank financials in one week. It was a change of label, not new credit, so it does not show here.</p><p style="margin-top:8px">The published levels are in sections 08 and 10.</p></div>';
  DS.forEach(function (x) { chart("d_" + x[0], {label: x[1], h: 210, dates: dates, fmt: fT, series: [{name: x[1], color: BLUE, v: G["adj" + x[0]].map(function (v) { return v / 1e6; })}]}); });

  /* 03 */
  var near = D.funding.notices.length ? '<p style="margin-top:8px"><b>Careful:</b> a Fed notice (' + D.funding.notices.map(day).join(", ") + ") touches deposits or debt inside these 4 weeks. It does not say which group." + "</p>" : "";
  $("fund").innerHTML = '<h3>Bank funding state</h3><div class="sub">4 weeks to ' + day(D.as_of) + '</div><div class="a" style="margin:12px 0">' + chip(R.funding) + "</div><p>" + (R.late ? "The H.8 is late. No reading." : hot.length ? "Unusual now: " + hot.map(function (g) { return "<b>" + g.name + "</b>"; }).join(", ") + "." : "No gauge is unusual.") + " " + lasted(persistence(D, R, 2)) + '</p><p style="margin-top:8px">A fall in deposits alone proves nothing: people pay taxes, buy Treasury bills or repay loans. In March 2023 this rule gives SEVERE STRESS for three weeks. In 2020 it gives PRESSURE, when firms drew on their credit lines.</p>' + near;
  var strip = function (title, col, map) { var cnt = {}; D.history.forEach(function (h) { cnt[h[col]] = (cnt[h[col]] || 0) + 1; });
    return '<p style="margin-top:12px"><b>' + title + '</b></p><div class="strip" style="margin-top:4px;height:26px">' + D.history.map(function (h) { return '<span title="' + day(h[0]) + ": " + h[col] + '" style="background:' + map[h[col]] + '"></span>'; }).join("") + '</div><div class="key" style="font-size:15px;gap:12px;margin-top:4px">' + Object.keys(map).filter(function (k) { return cnt[k]; }).map(function (k) { return '<span><i style="height:12px;vertical-align:-1px;background:' + map[k] + '"></i>' + k + " " + cnt[k] + "</span>"; }).join("") + "</div>"; };
  $("strip").innerHTML = strip("Funding", 2, STRIP.funding) + strip("Credit", 1, STRIP.credit) + strip("Dollars from abroad", 3, STRIP.bridge) + '<div style="display:flex;justify-content:space-between;color:var(--t3);font-size:15.5px;margin-top:8px"><span>' + day(D.history[0][0]) + "</span><span>" + day(D.history[D.history.length - 1][0]) + "</span></div>";
  var fall = function (g) { return g.key.slice(0, 2) === "DE"; };
  $("gauges").innerHTML = "<thead>" + row([th("Gauge"), th("4-week change", 1), th("% of its deposits", 1), th("3-year percentile", 1), th("Counts from", 1), th("State")]) + "</thead><tbody>" + D.funding.gauges.map(function (g) { return row([td(g.name), td(dusd(g.usd), 1), td(sgn(fall(g) ? -g.value : g.value, 2, "%"), 1), td(pc(fall(g) ? 100 - g.pct3y : g.pct3y), 1), td(fall(g) ? MIN + g.anchor.toFixed(1) + "%, percentile 5" : "+" + g.anchor.toFixed(1) + "%, percentile 95", 1), td(chip(R.late ? "INCOMPLETE" : g.state))]); }).join("") + "</tbody>";
  var GL = [["DE", "Deposits"], ["LT", "of which large time deposits"], ["BO", "Borrowings"], ["CA", "Cash"], ["LL", "Loans"], ["NF", "of which to nonbank financials"], ["SEC", "Securities"], ["ND", "Net due to foreign offices"]];
  $("groups").innerHTML = "<thead>" + row([th("Line")].concat([th("Group"), th("Level", 1), th("1 week", 1), th("4 weeks", 1), th("13 weeks", 1), th("52 weeks", 1), th("4 weeks, %", 1), th("Percentile, 4 weeks", 1), th("Percentile, 13 weeks", 1)])) + "</thead><tbody>" + GL.map(function (l) { return D.groups.map(function (g, i) { var c = g.cols[l[0]]; return row([td(i ? "" : "<b>" + l[1] + "</b>"), td(g.name), td(bn(c.level).replace("+", ""), 1), td(bn(c.d1), 1), td(bn(c.d4) + e(c.j4), 1), td(bn(c.d13) + e(c.j13), 1), td(bn(c.d52) + e(c.j52), 1), td(sgn(c.g4, 2, "%"), 1), td(rare(c.pct4), 1), td(rare(c.pct13), 1)]); }).join(""); }).join("") + "</tbody>";
  /* Published changes, so that the three groups add up; the reported jumps go in their own line. */
  var bo = M.BO, raw = function (x, k) { return x["d" + k] + x["j" + k]; }, KS = [4, 13, 52], one = D.groups.every(function (x) { return raw(x.cols.BO, 13) * raw(bo, 13) >= 0; }) && raw(bo, 13);
  var bdr = byId(D.ratios, "bdr");
  $("debt").innerHTML = "<thead>" + row([th("$ billions"), th("4 weeks", 1), th("13 weeks", 1), th("52 weeks", 1), th("Part of the 13 weeks", 1), th("Borrowings / deposits", 1)]) + "</thead><tbody>" +
    D.groups.map(function (x) { return row([td(x.name)].concat(KS.map(function (k) { return td(bn(raw(x.cols.BO, k)), 1); }), [td(one ? f(100 * raw(x.cols.BO, 13) / raw(bo, 13), 0) + "%" : "—", 1), td(bdr.groups[x.key].toFixed(1) + "%", 1)])); }).join("") +
    '<tr class="sum">' + [td("All banks, as published")].concat(KS.map(function (k) { return td(bn(raw(bo, k)), 1); }), [td(one ? "100%" : "—", 1), td(bdr.value.toFixed(1) + "%", 1)]).join("") + "</tr>" +
    row([td("Jumps the Fed reports")].concat(KS.map(function (k) { return td(bn(bo["j" + k]), 1); }), [td("", 1), td("", 1)])) + row([td("All banks, without them")].concat(KS.map(function (k) { return td(bn(bo["d" + k]) + e(bo["j" + k]), 1); }), [td("", 1), td("", 1)])) + "</tbody>";
  chart("c_dep", {label: "Deposits by group, 4-week change", dates: dates, fmt: fp, zero: 1, series: [{name: "Large US banks", color: BLUE, v: G.DEL}, {name: "Small US banks", color: ORANGE, v: G.DES}]});
  chart("c_bor", {label: "Borrowings by group", dates: dates, fmt: fB, zero: 1, series: [{name: "Large US banks", color: BLUE, v: B("BOL")}, {name: "Small US banks", color: ORANGE, v: B("BOS")}]});

  /* 04 */
  $("gaps").innerHTML = "<thead>" + row([th("Gap"), th("4 weeks", 1), th("13 weeks", 1), th("52 weeks", 1), th("Percentile, 13 weeks", 1)]) + "</thead><tbody>" + D.gaps.map(function (g) { return row([td("<b>" + g.name + "</b>" + e(g.est) + '<br><span style="color:var(--t3);font-size:15.5px">' + g.note + "</span>"), td(sgn(g.g4, 2), 1), td(sgn(g.g13, 2), 1), td(sgn(g.g52, 2), 1), td(rare(g.pct13), 1)]); }).join("") + "</tbody>";
  $("ratios").innerHTML = "<thead>" + row([th("Ratio"), th("All banks", 1), th("13 weeks", 1), th("Percentile", 1), th("Large", 1), th("Small", 1), th("Foreign", 1)]) + "</thead><tbody>" + D.ratios.map(function (x) { var q = function (k) { return ok(x.groups[k]) ? x.groups[k].toFixed(1) : "—"; }; return row([td(x.name), td("<b>" + x.value.toFixed(2) + "</b>", 1), td(sgn(x.d13, 2), 1), td(rare(x.pct3y), 1), td(q("L"), 1), td(q("S"), 1), td(q("F"), 1)]); }).join("") + "</tbody>";
  $("impsub").innerHTML = "Change in bank credit over 13 weeks minus the 13 weeks before it, as % of one quarter of GDP. Above zero, credit speeds up. " + (R.gdpLate || !ok(D.impulse.value) ? "<b style=\"color:var(--t1)\">No reading now: GDP is late.</b>" : "Now <b class=\"num\" style=\"color:var(--t1)\">" + sgn(D.impulse.value, 2, "%") + "</b>, 13 weeks ago " + sgn(D.impulse.prev, 2, "%") + ". GDP of the quarter from " + day(D.impulse.gdp_quarter) + ".") + " A gap in the line: that week GDP was late.";
  chart("c_imp", {label: "Credit impulse", h: 250, dates: dates, fmt: fp, zero: 1, series: [{name: "Impulse", color: BLUE, v: G.impulse}]});

  /* 05 */
  var us = C.NDL.map(function (v, i) { return v + C.NDS[i]; }), dU = function (k) { return us[n - 1] - us[n - 1 - k]; }, F = gr.F.cols.ND;
  $("bridge").innerHTML = '<h3>State</h3><div class="sub">4 weeks to ' + day(D.as_of) + '</div><div class="a" style="margin:12px 0">' + chip(R.bridge) + "</div><p>" + lasted(persistence(D, R, 3)) + '</p><div class="scroll"><table style="margin-top:8px"><thead>' + row([th("$ billions"), th("Level", 1), th("1 week", 1), th("4 weeks", 1), th("13 weeks", 1), th("52 weeks", 1)]) + "</thead><tbody>" +
    row([td("Foreign banks in the US"), td(bn(F.level).replace("+", ""), 1), td(bn(F.d1), 1), td(bn(F.d4) + e(F.j4), 1), td(bn(F.d13) + e(F.j13), 1), td(bn(F.d52) + e(F.j52), 1)]) + row([td("US banks"), td(bn(us[n - 1]), 1), td(bn(dU(1)), 1), td(bn(dU(4)), 1), td(bn(dU(13)), 1), td(bn(dU(52)), 1)]) +
    '<tr class="sum">' + [td("All banks"), td(bn(nd.level).replace("+", ""), 1), td(bn(nd.d1), 1), td(bn(nd.d4) + e(nd.j4), 1), td(bn(nd.d13) + e(nd.j13), 1), td(bn(nd.d52) + e(nd.j52), 1)].join("") + '</tr></tbody></table></div><p class="note">The 4-week change of all banks is at percentile ' + pc(nd.pct4) + ". Cash of foreign banks in the US: " + usd(gr.F.cols.CA.level) + ", " + dusd(gr.F.cols.CA.d4) + " in 4 weeks.</p>";
  chart("c_net", {label: "Net due to related foreign offices", h: 330, dates: dates, fmt: fB, zero: 1, series: [{name: "Foreign banks in the US", color: BLUE, v: B("NDF")}, {name: "US banks", color: ORANGE, v: us.map(function (v) { return v / 1e3; })}]});

  /* 06 */
  var LN = {CI: "Business loans", RR: "Home loans", CRE: "Commercial real estate loans", CO: "Consumer loans", NF: "Loans to nonbank financials", OT: "Other loans", LX: "Loans, not itemised", TS: "Treasury and agency securities", OS: "Other securities", SX: "Securities, not itemised", CA: "Cash", LT: "Large time deposits", OD: "Other deposits", BO: "Borrowings", ND: "Net due to foreign offices"};
  var no = D.notices.items.filter(function (x) { return x.text && x.date > dates[n - 53]; });
  var rv = D.notices.review;
  $("notices").innerHTML = (rv.length ? '<div class="card" style="border-color:var(--warn);margin-bottom:16px"><p>' + chip("UNDER REVIEW") + " The Fed page no longer shows a notice this page had already used, or shows it with other lines: " + rv.map(function (x) { return day(x.date); }).join(", ") + ". The earlier copy stays in the numbers until the change is checked.</p></div>" : "") + (no.length ? '<div class="g g2">' + no.map(function (x) { var ks = x.items ? Object.keys(x.items) : [];
    return '<div class="card"><h3>' + day(x.date) + '</h3><div class="sub">' + (x.who === "F" ? "Foreign banks in the US" : "US banks") + "</div>" + (x.items ? (ks.length ? '<table style="margin-top:6px">' + ks.map(function (k) { return row([td(LN[k]), td(bn(x.items[k]), 1)]); }).join("") + "</table>" : "<p>No line of this page is affected.</p>") : '<p style="margin-top:8px">' + chip("NOT DISCOUNTED") + " The amounts could not be read. Read the text.</p>") + '<details style="margin-top:8px;color:var(--t2)"><summary style="cursor:pointer">Text of the Fed</summary><p class="fed">' + esc(x.text) + "</p></details></div>"; }).join("") + "</div>" : '<div class="card"><p>No notice in the last 52 weeks.</p></div>') +
    '<p class="note">Last 52 weeks, $ billions. Last reading of the Fed page: ' + tz(D.notices.read_at) + " Malabo. Rounded amounts, not seasonally adjusted. That is why the result carries EST.</p>";

  /* 07 */
  $("mom").innerHTML = "<thead>" + row([th("Line"), th("Level", 1), th("1 week", 1), th("4 weeks", 1), th("13 weeks", 1), th("52 weeks", 1), th("13 weeks, %", 1), th("52 weeks, %", 1), th("Acceleration", 1), th("Percentile, 4 weeks", 1), th("Percentile, 13 weeks", 1), th("Streak", 1)]) + "</thead><tbody>" + D.momentum.map(function (m) {
    return row([td(m.name), td(bn(m.level).replace("+", ""), 1), td(bn(m.d1) + e(m.j1), 1), td(bn(m.d4) + e(m.j4), 1), td(bn(m.d13) + e(m.j13), 1), td(bn(m.d52) + e(m.j52), 1), td(sgn(m.g13, 2, "%"), 1), td(sgn(m.g52, 2, "%"), 1), td(bn(m.accel) + e(m.jaccel), 1), td(rare(m.pct4), 1), td(rare(m.pct13), 1), td(m.streak ? Math.abs(m.streak) + (m.streak > 0 ? " up" : " down") : "0", 1)]); }).join("") + "</tbody>";

  /* 08 */
  var bs = [["CR", "Bank credit"], ["LL", "Loans and leases"], ["CI", "Commercial and industrial loans"], ["DE", "Deposits"], ["BO", "Borrowings"], ["SEC", "Securities"], ["CA", "Cash"], ["TA", "Total assets"]];
  $("bs").innerHTML = bs.map(function (b) { var c = C[b[0]], d = function (k) { return dusd(c[n - 1] - c[n - 1 - k]); }; return '<div class="card"><h3>' + b[1] + '</h3><div class="sub">Wednesday level, $ trillions</div><p style="margin-top:6px"><b class="num" style="font-size:22px">' + usd(c[n - 1]) + '</b> &nbsp;1 week <span class="num">' + d(1) + '</span> · 13 weeks <span class="num">' + d(13) + '</span></p><div id="b_' + b[0] + '"></div></div>'; }).join("");
  bs.forEach(function (b) { chart("b_" + b[0], {label: b[1], h: 220, dates: dates, fmt: fT, series: [{name: b[1], color: BLUE, v: T(b[0])}]}); });

  /* 09 */
  $("scen").innerHTML = conditions(D, R).map(function (s) {
    var on = s.status === "OBSERVED HERE" || s.status === "PARTIAL MATCH";
    return '<div class="card"' + (on ? ' style="border-color:var(--gold)"' : "") + "><h3>" + s.name + '</h3><div style="margin:8px 0">' + chip(s.status) + (on ? ' <span class="chip sx">EXTERNAL CONFIRMATION REQUIRED</span>' : "") + '</div><ul class="cond">' + s.here.map(function (x, i) { return '<li class="' + (x[1] ? "hit" : "miss") + '">' + (x[1] ? "✓ " : "✗ ") + x[0] + (i ? "" : " (defines the scenario)") + "</li>"; }).join("") + "</ul><p>Confirm in: <b>" + s.suite + '</b></p><p style="margin-top:6px">What it would mean: ' + s.read + "</p></div>"; }).join("");

  /* 10 */
  var HC = [["CR", "Bank credit"], ["LL", "Loans"], ["SEC", "Securities"], ["CI", "Business loans"], ["RE", "Real estate"], ["CO", "Consumer"], ["NF", "Nonbank financials"], ["DE", "Deposits"], ["DEL", "Deposits, large"], ["DES", "Deposits, small"], ["BO", "Borrowings"], ["ND", "Net due abroad"]], mark = {};
  D.notices.items.forEach(function (x) { mark[x.date] = 1; });
  var hist = function (lim) {
    var o = ""; for (var i = n - 1; i >= Math.max(0, n - lim); i--) { var g = function (k) { return i ? bn(C[k][i] - C[k][i - 1]) : "—"; };
      o += row([td(dates[i] + (mark[dates[i]] ? " <b>N</b>" : ""))].concat(HC.map(function (h) { return td(level(C[h[0]][i]), 1); }), [td(g("CR"), 1), td(g("LL"), 1), td(g("CI"), 1), td(g("DE"), 1), td(g("BO"), 1)])); }
    $("hist").innerHTML = "<thead>" + row([th("Wednesday")].concat(HC.map(function (h) { return th(h[1], 1); }), [th("Credit, change", 1), th("Loans, change", 1), th("Business loans, change", 1), th("Deposits, change", 1), th("Borrowings, change", 1)])) + "</thead><tbody>" + o + "</tbody>"; };
  hist(26); var full = false;
  $("more").onclick = function () { full = !full; hist(full ? 1e6 : 26); this.textContent = full ? "Show last 26 weeks" : "Show all weeks"; };
  $("csv").onclick = function () { var ks = Object.keys(C), t = "wednesday," + ks.join(",") + "\n" + dates.map(function (d, i) { return d + "," + ks.map(function (k) { return C[k][i]; }).join(","); }).join("\n"); var a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([t], {type: "text/csv"})); a.download = "us_bank_desk_" + D.as_of + ".csv"; a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000); };

  /* 11 */
  $("checks").innerHTML = "<thead>" + row([th("Line checked"), th("Against"), th("Weeks", 1), th("Largest difference ever", 1), th("This week", 1)]) + "</thead><tbody>" + D.checks.map(function (c) { return row([td(c.name), td(c.lines), td(f(c.weeks, 0), 1), td("$" + f(c.max, 1) + "M", 1), td("$" + f(c.last, 1) + "M", 1)]); }).join("") + "</tbody>";
  $("rev").innerHTML = '<p style="margin-top:6px">The H.8 corrects earlier weeks in almost every release. That is normal.</p>' + (D.revision_log.length ? D.revision_log.slice(0, 6).map(function (r) { var x = r.items[0]; return '<p style="margin-top:6px">Seen ' + day(r.seen) + ": <b>" + r.n + "</b> values in " + r.weeks + " week" + (r.weeks > 1 ? "s" : "") + " changed. Largest: " + (M[x.series] ? M[x.series].name : x.series) + " " + day(x.date) + ", " + usd(x.old) + " → " + usd(x.new) + ".</p>"; }).join("") : "<p>None since this file was first published.</p>");
  $("rev").innerHTML += D.accepted_losses.slice(0, 20).map(function (x) { return "<p>" + day(x.seen) + ", value withdrawn by its source: " + esc(x.series) + " " + day(x.date) + ". Reason: " + esc(x.reason) + ".</p>"; }).join("");
  $("rev").innerHTML += D.notices.log.slice(0, 20).map(function (x) { return "<p>" + day(x.seen) + ", the Fed changed its notice of " + day(x.date) + "." + (x.reason ? " Accepted: " + esc(x.reason) + "." : "") + "</p>"; }).join("");
  $("foot").textContent = "Engine v" + D.version + " · file built " + tz(D.generated_at) + " Malabo · sources: Federal Reserve H.8 and its notices, and BEA, through FRED · context only, VOTE 0.";
}
function tz(iso) { return new Date(iso).toLocaleString("en-GB", {timeZone: "Africa/Malabo", weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"}); }
function health(D, R, t) {
  var c = {FRESH: 0, DUE: 0, LATE: 0};
  $("stat").innerHTML = "<thead>" + row([th("Series"), th("FRED code"), th("Source"), th("Frequency"), th("Latest", 1), th("Date", 1), th("Next one due (Malabo)", 1), th("State")]) + "</thead><tbody>" + D.status.map(function (s) { var x = R.status[s.id]; c[x]++; return row([td(s.name), td(s.code), td(s.source), td(LEGEND[s.freq]), td(usd(s.value), 1), td(day(s.last), 1), td(s.est ? tz(s.due).replace(/,? \d\d:\d\d$/, "") + '<span class="est">EST</span>' : tz(s.due), 1), td(chip(x))]); }).join("") + "</tbody>";
  $("health").innerHTML = "Data: <b>" + c.FRESH + " fresh</b>" + (c.DUE ? " · <b class=\"s1\">" + c.DUE + " due</b>" : "") + (c.LATE ? " · <b class=\"s3\">" + c.LATE + " late</b>" : "");
  $("latebox").hidden = !R.late;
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
async function get(url) { var c = new AbortController(), t = setTimeout(function () { c.abort(); }, 15000); try { var r = await fetch(url, {signal: c.signal, cache: "no-cache"}); if (!r.ok) throw new Error("HTTP " + r.status); var d = await r.json(); if (d.schema !== SCHEMA) throw new Error("unexpected file"); return d; } finally { clearTimeout(t); } }
var DATA = null, painted = "";
/* Every minute the reading is worked out again with the clock. If anything changed, the whole page is painted again. */
function tick() {
  var now = Date.now(), R = reading(DATA, now);
  if (R.key !== painted) { paint(DATA, R); painted = R.key; }
  health(DATA, R, now);
}
async function load() {
  var local = /^(localhost|127\.0\.0\.1)$/.test(location.hostname), own = OWN;
  if (root.BANK_DESK_DATA) return root.BANK_DESK_DATA;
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
