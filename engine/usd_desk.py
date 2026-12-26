#!/usr/bin/env python3
"""USD Liquidity Desk (H.4.1) engine v3.4.

Rules: docs/USD_LIQUIDITY_DESK_REGLAS.md. Standard library only. Context page: VOTE 0.

  python3 engine/usd_desk.py [--out data/usd_liquidity_desk.json] [--csv-dir DIR] [--now ISO]

Every sum or difference uses Wednesday levels. Weekly averages are only shown on their own.
Nothing is written if a source is missing, a date is lost or the balance sheet does not close.
"""
from __future__ import annotations

import argparse
import bisect
import csv
import io
import json
import os
import re
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

VERSION = "3.4"
SCHEMA = "usd-liquidity-desk-v1"
CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s&cosd=%s"
CAL_URL = "https://fred.stlouisfed.org/releases/calendar?rid=20&vs=%s&ve=%s&view=week"
NY = ZoneInfo("America/New_York")
UTC = timezone.utc
START = "2015-01-01"
ISO = "%Y-%m-%dT%H:%M:%SZ"

# id: (name, frequency, basis, multiplier to $ millions or None for rates, source)
S = {
    "WALCL": ("Fed total assets", "W", "Wednesday level", 1, "H.4.1"),
    "TREAST": ("Fed Treasuries", "W", "Wednesday level", 1, "H.4.1"),
    "WSHOMCB": ("Fed MBS", "W", "Wednesday level", 1, "H.4.1"),
    "WLCFLL": ("Fed loans", "W", "Wednesday level", 1, "H.4.1"),
    "WLCFLPCL": ("Primary credit", "W", "Wednesday level", 1, "H.4.1"),
    "WORAL": ("Fed repo", "W", "Wednesday level", 1, "H.4.1"),
    "SWPT": ("Dollar swap lines", "W", "Wednesday level", 1, "H.4.1"),
    "WLFN": ("Currency (Fed notes)", "W", "Wednesday level", 1, "H.4.1"),
    "WLRRAOL": ("Reverse repos, others", "W", "Wednesday level", 1, "H.4.1"),
    "WLRRAFOIAL": ("Foreign official repo pool", "W", "Wednesday level", 1, "H.4.1"),
    "WLRRAL": ("Reverse repo, total", "W", "Wednesday level", 1, "H.4.1"),
    "WLDLCL": ("Deposits, total", "W", "Wednesday level", 1, "H.4.1"),
    "WDTGAL": ("Treasury account (TGA)", "W", "Wednesday level", 1, "H.4.1"),
    "WLODL": ("Other deposits", "W", "Wednesday level", 1, "H.4.1"),
    "WRBWFRBL": ("Reserve balances", "W", "Wednesday level", 1, "H.4.1"),
    "WLODLL": ("Reserve balances, table 5", "W", "Wednesday level", 1, "H.4.1"),
    "WDFOL": ("Foreign official deposits", "W", "Wednesday level", 1, "H.4.1"),
    "WSHOSHO": ("Securities held outright", "W", "Wednesday level", 1, "H.4.1"),
    "WSHOFADSL": ("Federal agency debt", "W", "Wednesday level", 1, "H.4.1"),
    "WUPSHO": ("Unamortized premiums", "W", "Wednesday level", 1, "H.4.1"),
    "WUDSHO": ("Unamortized discounts", "W", "Wednesday level", 1, "H.4.1"),
    "WSRLL": ("Securities, repo and loans, total", "W", "Wednesday level", 1, "H.4.1"),
    "WLTLECL": ("Total liabilities", "W", "Wednesday level", 1, "H.4.1"),
    "WCTCL": ("Total capital", "W", "Wednesday level", 1, "H.4.1"),
    "WRESBAL": ("Reserve balances, weekly average", "W", "Weekly average", 1, "H.4.1"),
    "WTREGEN": ("TGA, weekly average", "W", "Weekly average", 1, "H.4.1"),
    "WMTSECL1": ("Foreign custody of Treasuries", "W", "Wednesday level", 1, "H.4.1"),
    "TLAACBW027SBOG": ("Commercial bank assets", "H8", "Wednesday level, SA", 1000, "H.8"),
    "DPSACBW027SBOG": ("Commercial bank deposits", "H8", "Wednesday level, SA", 1000, "H.8"),
    "GDP": ("Nominal GDP", "Q", "Quarterly, annual rate, SA", 1000, "BEA"),
    "RRPONTTLD": ("ON RRP facility", "O", "Daily operation", 1000, "NY Fed"),
    "RPONTTLD": ("Fed overnight repo operations", "O", "Daily operation", 1000, "NY Fed"),
    "SOFR": ("SOFR", "D", "Daily rate", None, "NY Fed"),
    "SOFR99": ("SOFR 99th percentile", "D", "Daily rate", None, "NY Fed"),
    "SOFR1": ("SOFR 1st percentile", "D", "Daily rate", None, "NY Fed"),
    "SOFRVOL": ("SOFR volume", "D", "Daily volume", 1000, "NY Fed"),
    "EFFR": ("Effective fed funds rate", "D", "Daily rate", None, "NY Fed"),
    "IORB": ("Interest on reserve balances", "P", "Policy rate", None, "Fed Board"),
    "DFEDTARU": ("Fed target range, top", "P", "Policy rate", None, "FOMC"),
}
# Day each quarter of GDP was first published (ALFRED vintages). Three came late: 2018 Q4, 2025 Q3 and 2025 Q4.
FIRST_GDP = {
    "2014-07-01": "2014-10-30", "2014-10-01": "2015-01-30", "2015-01-01": "2015-04-29", "2015-04-01": "2015-07-30",
    "2015-07-01": "2015-10-29", "2015-10-01": "2016-01-29", "2016-01-01": "2016-04-28", "2016-04-01": "2016-07-29",
    "2016-07-01": "2016-10-28", "2016-10-01": "2017-01-27", "2017-01-01": "2017-04-28", "2017-04-01": "2017-07-28",
    "2017-07-01": "2017-10-27", "2017-10-01": "2018-01-26", "2018-01-01": "2018-04-27", "2018-04-01": "2018-07-27",
    "2018-07-01": "2018-10-26", "2018-10-01": "2019-02-28", "2019-01-01": "2019-04-26", "2019-04-01": "2019-07-26",
    "2019-07-01": "2019-10-30", "2019-10-01": "2020-01-30", "2020-01-01": "2020-04-29", "2020-04-01": "2020-07-30",
    "2020-07-01": "2020-10-29", "2020-10-01": "2021-01-28", "2021-01-01": "2021-04-29", "2021-04-01": "2021-07-29",
    "2021-07-01": "2021-10-28", "2021-10-01": "2022-01-27", "2022-01-01": "2022-04-28", "2022-04-01": "2022-07-28",
    "2022-07-01": "2022-10-27", "2022-10-01": "2023-01-26", "2023-01-01": "2023-04-27", "2023-04-01": "2023-07-27",
    "2023-07-01": "2023-10-26", "2023-10-01": "2024-01-25", "2024-01-01": "2024-04-25", "2024-04-01": "2024-07-25",
    "2024-07-01": "2024-10-30", "2024-10-01": "2025-01-30", "2025-01-01": "2025-04-30", "2025-04-01": "2025-07-30",
    "2025-07-01": "2025-12-23", "2025-10-01": "2026-02-20", "2026-01-01": "2026-04-30", "2026-04-01": "2026-07-30",
    "2026-07-01": "2026-10-29",
}
IOER = "IOER"  # predecessor of IORB, ended 28-Jul-2021; history only


class DeskError(RuntimeError):
    pass


# ───────────── sources ─────────────
def curl(url, timeout=25):
    p = subprocess.run(["curl", "-sS", "--fail", "-m", str(timeout), url], capture_output=True)
    if p.returncode:
        raise DeskError("curl %s: %s" % (p.returncode, p.stderr.decode("utf-8", "replace").strip()[:160]))
    return p.stdout.decode("utf-8", "replace")


def parse_csv(text, sid):
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or len(rows[0]) != 2 or rows[0][1].strip() != sid:
        raise DeskError("%s: unexpected file" % sid)
    out = {}
    for r in rows[1:]:
        if len(r) != 2 or r[1].strip() in ("", "."):
            continue
        date.fromisoformat(r[0])
        out[r[0]] = float(r[1])
    if not out:
        raise DeskError("%s: no observations" % sid)
    return out


def fetch(sid, csv_dir=None):
    if csv_dir:
        with open(os.path.join(csv_dir, sid + ".csv"), encoding="utf-8") as fh:
            return parse_csv(fh.read(), sid)
    err = None
    for wait in (0, 4, 12):
        time.sleep(wait)
        try:
            return parse_csv(curl(CSV_URL % (sid, START)), sid)
        except (DeskError, ValueError) as e:
            err = e
    raise DeskError("%s: %s" % (sid, err))


def load(csv_dir=None):
    ids = list(S) + [IOER]
    with ThreadPoolExecutor(6) as ex:
        raw = dict(zip(ids, ex.map(lambda s: fetch(s, csv_dir), ids)))
    ioer = raw.pop(IOER)
    for sid, meta in S.items():
        if meta[3] not in (None, 1):
            raw[sid] = {d: v * meta[3] for d, v in raw[sid].items()}
    raw["IORB"] = {**ioer, **raw["IORB"]}
    return raw


# ───────────── calendar ─────────────
def nth(y, m, wd, n):
    d = date(y, m, 1)
    return d + timedelta((wd - d.weekday()) % 7 + 7 * (n - 1))


@lru_cache(None)
def holidays(y):
    last_may = date(y, 5, 31)
    raw = [date(y, 1, 1), date(y, 7, 4), date(y, 11, 11), date(y, 12, 25)]
    if y >= 2022:                                    # Juneteenth; its first year, 2021, fell on a Saturday
        raw.append(date(y, 6, 19))
    # Federal Reserve Banks: a Sunday holiday moves to Monday; a Saturday holiday does not move.
    h = {d + timedelta(1) if d.weekday() == 6 else d for d in raw}
    h |= {nth(y, 1, 0, 3), nth(y, 2, 0, 3), last_may - timedelta(last_may.weekday()), nth(y, 9, 0, 1),
          nth(y, 10, 0, 2), nth(y, 11, 3, 4)}
    return h


def is_bd(d):
    return d.weekday() < 5 and d not in holidays(d.year)


def easter(y):
    a, b, c = y % 19, y // 100, y % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    return date(y, (h + k - 7 * m + 114) // 31, (h + k - 7 * m + 114) % 31 + 1)


ONE_OFF = {date(2018, 12, 5)}  # national day of mourning, bond market closed


def may_close(d):
    """Business days on which the repo market can be shut: a value may be absent without being a gap."""
    sat = d + timedelta(1)
    return (d in ONE_OFF or d == easter(d.year) - timedelta(2)
            or (d.weekday() == 4 and (sat.month, sat.day) in ((7, 4), (12, 25), (6, 19))))


def gap(first, last, have, repo=True):
    """First session missing between two dates, both included; None if complete. Only repo has its own closures."""
    d = first
    while d <= last:
        if is_bd(d) and not (repo and may_close(d)) and d.isoformat() not in have:
            return d
        d += timedelta(1)
    return None


def add_bd(d, n):
    step = 1 if n > 0 else -1
    while n:
        d += timedelta(step)
        if is_bd(d):
            n -= step
    return d


def rule_release(wed):
    d = wed + timedelta(1)
    return d if is_bd(d) else add_bd(d, 1)


def parse_calendar(html):
    txt = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", html))
    out = set()
    for m in re.finditer(r"(?:Mon|Tues|Wednes|Thurs|Fri)day ([A-Z][a-z]+) (\d{1,2}), (20\d\d)", txt):
        try:
            out.add(datetime.strptime(" ".join(m.groups()), "%B %d %Y").date())
        except ValueError:
            pass
    return sorted(out)


def releases(as_of, today, fetcher=None):
    """Release date for each Wednesday after as_of: (wednesday, release day, True if official)."""
    official = []
    try:
        html = (fetcher or curl)(CAL_URL % (as_of, today + timedelta(28)))
        official = parse_calendar(html)
    except (DeskError, OSError):
        pass
    out, wed = [], as_of + timedelta(7)
    while wed <= today + timedelta(14):
        hit = [d for d in official if wed < d < wed + timedelta(7)]
        out.append((wed, hit[0] if hit else rule_release(wed), bool(hit)))
        wed += timedelta(7)
    return out


def at_ny(d, hh, mm):
    return datetime(d.year, d.month, d.day, hh, mm, tzinfo=NY)


def freshness(freq, last, now, rel):
    """(state now, when the next value is due, when it counts as late). The page works out the state live. DUE: expected and not here yet. LATE: over one business day behind."""
    today = now.astimezone(NY).date()
    if freq == "W":
        pend = [(w, r) for w, r, _ in rel if w > last]
        w, r = pend[0]
        due = at_ny(r, 16, 30)
        grace = at_ny(add_bd(r, 1), 23, 59)
    elif freq == "H8":
        w = last + timedelta(7)                      # H.8: Friday of the following week, 16:15 ET
        r = w + timedelta(9)
        r = r if is_bd(r) else add_bd(r, 1)
        due, grace = at_ny(r, 16, 15), at_ny(add_bd(r, 1), 23, 59)
    elif freq == "Q":
        q_end = (last.replace(day=1) + timedelta(100)).replace(day=1)
        r = (q_end + timedelta(93)).replace(day=1) + timedelta(29)
        r = r if is_bd(r) else add_bd(r, -1)         # estimate: BEA publishes around the 30th
        due, grace = at_ny(r, 8, 30), at_ny(r + timedelta(10), 8, 30)
    elif freq == "D":
        r = add_bd(add_bd(last, 1), 1)               # rate of day T is published on T+1
        due, grace = at_ny(r, 9, 30), at_ny(add_bd(r, 1), 9, 30)
    elif freq == "O":                                # Fed operations are published the same day
        r = add_bd(last, 1)
        due, grace = at_ny(r, 15, 0), at_ny(add_bd(r, 1), 15, 0)
    else:                                            # policy rates are published for every day
        r = last + timedelta(1)
        due, grace = at_ny(r, 23, 59), at_ny(add_bd(r, 2), 23, 59)
    state = "FRESH" if now < due else "DUE" if now <= grace else "LATE"
    return state, due.astimezone(UTC), grace.astimezone(UTC)


def calendar_note(d):
    """Dates when repo pressure is usual: month, quarter and year end, and tax days."""
    near = [d, add_bd(d, 1), add_bd(d, -1)]
    for x in near:
        last = add_bd((x.replace(day=28) + timedelta(4)).replace(day=1), -1)
        if x == last:
            return {12: "Year-end", 3: "Quarter-end", 6: "Quarter-end", 9: "Quarter-end"}.get(x.month, "Month-end")
    for x in near:
        for m in (4, 6, 9, 12):
            t = date(x.year, m, 15)
            t = t if is_bd(t) else add_bd(t, 1)
            if x == t:
                return "Tax date"
    return None


# ───────────── statistics ─────────────
def pct_rank(window, v):
    """Mid-rank percentile, 0-100: ties count half, so a value that never moves sits at 50."""
    return 100.0 * sum(1.0 if x < v else 0.5 if x == v else 0.0 for x in window) / len(window)


def momentum(dates, vals):
    """dates: consecutive Wednesdays."""
    i = len(vals) - 1
    d = lambda n, j=i: vals[j] - vals[j - n] if j - n >= 0 else None
    wk = [vals[j] - vals[j - 1] for j in range(1, len(vals))]
    base = wk[-53:-1]
    sd = statistics.pstdev(base) if len(base) >= 26 else 0
    streak = 0
    for x in reversed(wk):
        s = (x > 0) - (x < 0)
        if s == 0 or (streak and (streak > 0) != (s > 0)):
            break
        streak += s
    prev = vals[-157:-1]
    d4, d4p = d(4), d(4, i - 4)
    return {
        "as_of": dates[-1], "level": vals[-1], "d1": d(1), "d4": d4, "d13": d(13), "d52": d(52),
        "accel": None if d4 is None or d4p is None else d4 - d4p,
        "z52": None if not sd else (wk[-1] - statistics.fmean(base)) / sd,
        "pct3y": pct_rank(prev, vals[-1]) if len(prev) >= 52 else None, "streak": streak,
    }


# ───────────── reserve attribution ─────────────
PARTS = [
    ("tsy", "Fed Treasuries", "assets"), ("mbs", "Fed MBS", "assets"), ("loans", "Fed loans", "assets"),
    ("repo", "Fed repo", "assets"), ("swaps", "Dollar swap lines", "assets"), ("oa", "Other Fed assets", "assets"),
    ("cur", "Currency", "liabilities"), ("tga", "Treasury account (TGA)", "liabilities"),
    ("rrp", "Reverse repos, others", "liabilities"), ("frp", "Foreign official repo pool", "liabilities"),
    ("dep", "Other deposits", "liabilities"), ("ol", "Other liabilities and capital", "liabilities"),
]


def signed_parts(r, d):
    """Each item with the sign it has on reserves; they add up to reserve balances."""
    g = lambda s: r[s][d]
    dep_other = g("WLDLCL") - g("WRBWFRBL") - g("WDTGAL")
    named = g("TREAST") + g("WSHOMCB") + g("WLCFLL") + g("WORAL") + g("SWPT")
    return {
        "tsy": g("TREAST"), "mbs": g("WSHOMCB"), "loans": g("WLCFLL"), "repo": g("WORAL"), "swaps": g("SWPT"),
        "oa": g("WALCL") - named, "cur": -g("WLFN"), "tga": -g("WDTGAL"), "rrp": -g("WLRRAOL"),
        "frp": -g("WLRRAFOIAL"), "dep": -dep_other,
        "ol": -(g("WLTLECL") + g("WCTCL") - g("WLFN") - g("WLRRAOL") - g("WLRRAFOIAL") - g("WLDLCL")),
    }


CHECKS = [
    # name, lines compared, tolerance in $ millions, difference
    ("Assets = liabilities + capital", "Total assets against liabilities and capital", 5,
     lambda g: g("WALCL") - g("WLTLECL") - g("WCTCL")),
    ("Securities", "Treasuries, MBS and agency debt against securities held outright", 5,
     lambda g: g("TREAST") + g("WSHOMCB") + g("WSHOFADSL") - g("WSHOSHO")),
    ("Loans and repo", "Securities, premiums, discounts, repo and loans against their published total", 5,
     lambda g: g("WSHOSHO") + g("WUPSHO") + g("WUDSHO") + g("WORAL") + g("WLCFLL") - g("WSRLL")),
    ("Reverse repos", "Others and foreign official against the published total", 5,
     lambda g: g("WLRRAOL") + g("WLRRAFOIAL") - g("WLRRAL")),
    # the Fed's own tables differ by 79 (24-Feb-2021) and 92 (1-May-2024); 150 is 0.005 % of reserves
    ("Reserves", "Reserves in table 1 against reserves in table 5", 150,
     lambda g: g("WRBWFRBL") - g("WLODLL")),
    ("Deposits", "Reserves (table 5), TGA, foreign official and other deposits against total deposits", 5,
     lambda g: g("WLODLL") + g("WDTGAL") + g("WDFOL") + g("WLODL") - g("WLDLCL")),
]
TERM_DEPOSITS_END = "2019-09-04"  # until then banks also held term deposits, with no live series in FRED


def check_balance(r, wed):
    """Each line against another published line. Returns (summary, failures)."""
    out, bad = [], []
    for name, lines, tol, f in CHECKS:
        diffs = [(d, f(lambda s: r[s][d])) for d in wed if name != "Deposits" or d >= TERM_DEPOSITS_END]
        fails = [(name, d, v) for d, v in diffs if abs(v) > tol]
        if name == "Deposits":   # term deposits can only make the total larger
            fails += [(name, d, v) for d in wed if d < TERM_DEPOSITS_END for v in [f(lambda s: r[s][d])] if v > tol]
        out.append({"name": name, "lines": lines, "tolerance": tol, "weeks": len(diffs), "since": diffs[0][0],
                    "last": diffs[-1][1], "max": max(abs(v) for _, v in diffs)})
        bad += fails
    return out, bad


# ───────────── funding stress ─────────────
def confirmed(vals):
    """Second highest of the last three sessions: reached in at least two of them."""
    return sorted(vals[-3:])[1]


def gauge_state(kind, vals, anchor):
    """vals in date order. Returns value judged, percentile in the previous three years and state."""
    n, win, least = (3, 750, 250) if kind == "D" else (1, 156, 52)
    if len(vals) < n + least:
        return None, None, "NO DATA"
    v = confirmed(vals) if kind == "D" else vals[-1]
    hist = vals[-(n + win):-n]
    p = pct_rank(hist, v)
    ok = v >= anchor[1] if anchor[0] == ">=" else v > anchor[1]
    return v, p, ("EXTREME" if ok and p >= 99 else "UNUSUAL" if ok and p >= 95 else "NORMAL")


def stress_state(g):
    """g: list of (family, state)."""
    fam = lambda f: [s for x, s in g if x == f]
    if any(sum(s == "NO DATA" for s in fam(f)) > 1 for f in ("price", "facility")):
        return "INCOMPLETE"
    hot = lambda f: sum(s in ("UNUSUAL", "EXTREME") for s in fam(f))
    p, f = hot("price"), hot("facility")
    if "EXTREME" in fam("price") and "EXTREME" in fam("facility"):
        return "SEVERE STRESS"
    if p and f:
        return "FUNDING STRESS"
    return "TIGHTENING" if p + f >= 2 else "WATCH" if p + f else "NORMAL"


def spread(a, b):
    return {d: round((a[d] - b[d]) * 100, 2) for d in a if d in b}


GAUGES = [
    # key, name, family, kind, unit, anchor, series it needs
    ("sofr_iorb", "SOFR − IORB", "price", "D", "bp", (">", 0), ("SOFR", "IORB")),
    ("tail", "SOFR 99th pct − top of Fed range", "price", "D", "bp", (">", 0), ("SOFR99", "DFEDTARU")),
    ("effr_iorb", "EFFR − IORB", "price", "D", "bp", (">=", 0), ("EFFR", "IORB")),
    ("srf", "Fed overnight repo operations", "facility", "D", "usd", (">=", None), ("RPONTTLD",)),
    ("primary", "Primary credit", "facility", "W", "usd", (">=", None), ("WLCFLPCL",)),
    ("swaps", "Dollar swap lines", "facility", "W", "usd", (">=", None), ("SWPT",)),
]


def gauge_series(r):
    return {k: r[need[0]] if len(need) == 1 else spread(r[need[0]], r[need[1]]) for k, _, _, _, _, _, need in GAUGES}


def cut_day(ser, stale=frozenset()):
    """Common date of the reading: the last day that every price gauge still alive has reached."""
    alive = [max(ser[g[0]]) for g in GAUGES if g[2] == "price" and g[0] not in stale]
    return min(alive) if alive else max(max(ser[g[0]]) for g in GAUGES if g[2] == "price")


def stress_at(ser, reserves, day, stale=frozenset()):
    """State with only what was dated on or before `day`. A gauge needs its last three sessions with no gap."""
    wk = sorted(d for d in reserves if d <= day)
    floor = 0.001 * reserves[wk[-1]]
    rows = []
    for k, name, fam, kind, unit, (op, ref), need in GAUGES:
        s = ser[k]
        ds = sorted(s)
        ds = ds[:bisect.bisect_right(ds, day)][-(760 if kind == "D" else 160):]
        anchor = (op, floor if ref is None else ref)
        v, p, st = gauge_state(kind, [s[d] for d in ds], anchor)
        why = None
        if k in stale:
            why = "late data"
        elif st == "NO DATA":
            why = "short history"
        elif kind == "D":
            hole = gap(date.fromisoformat(ds[-3]), date.fromisoformat(day), s, repo="EFFR" not in need)
            if hole:
                why = "missing session, " + hole.isoformat()
        elif ds[-1] < wk[-1]:
            why = "missing week"
        if why:
            v, p, st = None, None, "NO DATA"
        rows.append({"key": k, "name": name, "family": fam, "unit": unit, "last": s[ds[-1]] if ds else None,
                     "as_of": ds[-1] if ds else None, "judged": v, "pct3y": p, "anchor": anchor[1], "anchor_op": op,
                     "state": st, "why": why, "needs": list(need)})
    return stress_state([(x["family"], x["state"]) for x in rows]), rows


# ───────────── build ─────────────
def wednesdays(r):
    ids = [s for s, m in S.items() if m[1] == "W"]
    common = set.intersection(*[set(r[s]) for s in ids])
    last = {s: max(r[s]) for s in ids}
    if len(set(last.values())) != 1:
        raise DeskError("H.4.1 series do not share the last Wednesday: %s" % sorted(set(last.values())))
    wed = sorted(common)
    if any(date.fromisoformat(b) - date.fromisoformat(a) != timedelta(7) for a, b in zip(wed, wed[1:])):
        raise DeskError("missing Wednesday in the H.4.1 history")
    return wed


def revisions(old, cols, dates):
    """Past values that changed against the previously published file."""
    out = []
    try:
        od, oc = old["weekly"]["dates"], old["weekly"]["cols"]
    except (KeyError, TypeError):
        return out
    pos = {d: i for i, d in enumerate(od)}
    for k, col in cols.items():
        for i, d in enumerate(dates):
            if d in pos and k in oc and oc[k][pos[d]] is not None and col[i] is not None \
                    and abs(oc[k][pos[d]] - col[i]) > 0.51:
                out.append({"series": k, "date": d, "old": oc[k][pos[d]], "new": col[i]})
    return out


DAILY = {"sofr_iorb": "SOFR − IORB", "tail": "SOFR 99th pct − top of Fed range", "effr_iorb": "EFFR − IORB",
         "srf": "Fed overnight repo operations", "rrp": "ON RRP facility"}


def revisions_daily(old, cols, dates, repo):
    """The same for the daily gauges, and for operations shown before they were judged."""
    if not old:
        return []
    new = {k: dict(zip(dates, cols[k])) for k in DAILY}
    was = [(k, d, v) for k in DAILY for d, v in zip(old["daily"]["dates"], old["daily"]["cols"][k])]
    was += [("srf", x["date"], x["value"]) for x in old["stress"]["later"]]
    now = lambda k, d: repo.get(d) if k == "srf" else new[k].get(d)
    return [{"series": DAILY[k], "date": d, "old": v, "new": now(k, d), "unit": "usd" if k in ("srf", "rrp") else "bp"}
            for k, d, v in was if v is not None and now(k, d) is not None and abs(now(k, d) - v) > (0.51 if k in ("srf", "rrp") else 0.05)]


def check_dates(r, now):
    """An observation must fall on a possible day and must already have been published."""
    today = now.astimezone(NY).date()
    for s, (_, freq, _, _, _) in S.items():
        for iso in r[s]:
            d = date.fromisoformat(iso)
            if freq == "D":                          # rates: next business day, SOFR at 8:00 and EFFR at 9:00 New York
                ok = is_bd(d) and now >= at_ny(add_bd(d, 1), 9 if s == "EFFR" else 8, 0)
            elif freq == "O":                        # operations: the same day, never before 8:00
                ok = is_bd(d) and now >= at_ny(d, 8, 0)
            elif freq == "W":                        # H.4.1: the next day at 16:30 at the earliest
                ok = d.weekday() == 2 and now >= at_ny(d + timedelta(1), 16, 0)
            elif freq == "H8":
                ok = d.weekday() == 2 and d + timedelta(8) <= today
            elif freq == "Q":
                ok = d.day == 1 and d.month % 3 == 1 and (d + timedelta(93)).replace(day=1) <= today
            else:                                    # announced rates are dated a few days ahead
                ok = d <= today + timedelta(7)
            if not ok:
                raise DeskError("%s has an impossible date: %s" % (s, iso))


def expected(freq, first, last):
    """Every day on which a series of this frequency has a value."""
    d, end = date.fromisoformat(first), date.fromisoformat(last)
    while d <= end:
        if freq not in "DO" or is_bd(d):
            yield d.isoformat()
        d = (d + timedelta(95)).replace(day=1) if freq == "Q" else d + timedelta(7 if freq in ("W", "H8") else 1)


def received(freq, values):
    """Compact record of every date received: first, last and the days without a value in between."""
    first, last = min(values), max(values)
    return {"first": first, "last": last, "holes": [d for d in expected(freq, first, last) if d not in values]}


def lost(old, r, now):
    """Every value the published file had received and the source no longer gives."""
    out = []
    if not old:
        return out
    today = now.astimezone(NY).date().isoformat()
    wk = old["weekly"]
    for x in old["status"]:
        s, holes = x["id"], set(x["holes"])
        for d in expected(x["freq"], x["first"], x["last"]) if s in r else ():
            # an announced policy rate may still change until its day comes, by the clock of this run
            if d in holes or d in r[s] or (x["freq"] == "P" and d > today):
                continue
            was = x["value"] if d == x["last"] else wk["cols"][s][wk["dates"].index(d)] if s in wk["cols"] and d in wk["dates"] else None
            out.append({"series": s, "date": d, "old": was})
    return out


def build(r, now, old=None, cal_fetcher=None, accept=None):
    check_dates(r, now)
    wed = wednesdays(r)
    checks, bad = check_balance(r, wed)
    if bad:
        raise DeskError("two published lines disagree: %s" % (bad[:3],))
    as_of = wed[-1]
    if old and old.get("as_of", "") > as_of:
        raise DeskError("source is older (%s) than the published file (%s)" % (as_of, old["as_of"]))
    gone = lost(old, r, now)
    if gone and not accept:
        raise DeskError("published values have disappeared (%d): %s" % (
            len(gone), ", ".join("%s %s" % (x["series"], x["date"]) for x in gone[:6])))
    today = now.astimezone(NY).date()
    rel = releases(date.fromisoformat(as_of), today, cal_fetcher)

    # weekly table
    col = {s: [r[s][d] for d in wed] for s, m in S.items() if m[1] == "W"}
    parts = [signed_parts(r, d) for d in wed]
    for d, p in zip(wed, parts):
        if abs(sum(p.values()) - r["WRBWFRBL"][d]) > 5:
            raise DeskError("reserve attribution does not close on %s" % d)
    nl = [r["WALCL"][d] - r["WDTGAL"][d] - r["WLRRAOL"][d] for d in wed]
    col["NETLIQ"] = nl

    def attribution(n):
        a, b = parts[-1 - n], parts[-1]
        rows = [{"key": k, "name": nm, "side": sd, "effect": b[k] - a[k]} for k, nm, sd in PARTS]
        return {"from": wed[-1 - n], "to": as_of, "rows": rows,
                "reserves": col["WRBWFRBL"][-1] - col["WRBWFRBL"][-1 - n],
                "check": sum(x["effect"] for x in rows) - (col["WRBWFRBL"][-1] - col["WRBWFRBL"][-1 - n]),
                "netliq": nl[-1] - nl[-1 - n]}

    opp = [(col["WRBWFRBL"][i] - col["WRBWFRBL"][i - 1]) * (nl[i] - nl[i - 1]) < 0 for i in range(1, len(wed))]

    # adequacy: only Wednesdays present in both releases
    # a quarter of GDP counts from the day it was first published. New quarters: the day this engine first sees them
    gdp_new = dict((old or {}).get("gdp_first", {}))
    for q in r["GDP"]:
        if q not in FIRST_GDP and q not in gdp_new:
            gdp_new[q] = today.isoformat()

    def gdp_at(d):
        return max((q for q in r["GDP"] if FIRST_GDP.get(q, gdp_new.get(q)) <= d), default=None)

    adq = {}
    for k, name, den in (("assets", "Reserves / bank assets", r["TLAACBW027SBOG"]),
                         ("deposits", "Reserves / bank deposits", r["DPSACBW027SBOG"]),
                         ("gdp", "Reserves / GDP", {d: r["GDP"][gdp_at(d)] for d in wed if gdp_at(d)})):
        ser = [(d, 100 * r["WRBWFRBL"][d] / den[d]) for d in wed if den.get(d)]
        v = dict(ser)
        lo = min(ser, key=lambda x: x[1])
        adq[k] = {"name": name, "as_of": ser[-1][0], "value": ser[-1][1], "pct_all": pct_rank([x for _, x in ser], ser[-1][1]),
                  "sep2019": v.get("2019-09-18"), "min": lo[1], "min_date": lo[0], "since": ser[0][0],
                  "col": [None if d not in v else round(v[d], 3) for d in wed]}
    adq["gdp"]["denominator_as_of"] = gdp_at(as_of)
    adq["gdp"]["est"] = True   # the quarter in progress uses the last published GDP

    # series status
    status, st_of = [], {}
    for s, (name, freq, basis, mult, src) in S.items():
        last = date.fromisoformat(max(r[s]))
        st, due, late = freshness(freq, last, now, rel)
        st_of[s] = st
        status.append({"id": s, "name": name, "freq": freq, "basis": basis, "source": src, **received(freq, r[s]),
                       "value": r[s][last.isoformat()], "unit": "pct" if mult is None else "usd",
                       "due": due.strftime(ISO), "late": late.strftime(ISO),
                       "est": freq == "Q" or (freq == "W" and not next(o for w, _, o in rel if w > last))})

    gs = gauge_series(r)
    stale = {g[0] for g in GAUGES if any(st_of[i] == "LATE" for i in g[6])}
    last_day = cut_day(gs, stale)
    state, gauges = stress_at(gs, r["WRBWFRBL"], last_day, stale)
    later = [{"name": S["RPONTTLD"][0], "date": d, "value": v} for d, v in sorted(r["RPONTTLD"].items()) if d > last_day]

    # state of the last 260 sessions, each one only with data dated up to that day
    recent = sorted(d for d in r["SOFR"] if d <= last_day)[-260:]
    past = [[d, stress_at(gs, r["WRBWFRBL"], d)[0]] for d in recent]

    # daily table from the first SOFR date
    dd = sorted(d for d in set(r["SOFR"]) | set(r["EFFR"]) if d >= min(r["SOFR"]))
    look = lambda m: [m.get(d) for d in dd]
    daily = {k: look(gs[k]) for k in ("sofr_iorb", "tail", "effr_iorb", "srf")}
    daily["rrp"] = look(r["RRPONTTLD"])
    daily["disp"] = look(spread(r["SOFR99"], r["SOFR1"]))
    daily["vol"] = look(r["SOFRVOL"])

    if old and old["stress"]["as_of"] > last_day and not gone:   # a gauge that was late comes back half way
        raise DeskError("the funding date goes back from %s to %s" % (old["stress"]["as_of"], last_day))
    accepted = [{**x, "seen": today.isoformat(), "reason": accept} for x in gone] + (old or {}).get("accepted_losses", [])

    mom_ids = ["WRBWFRBL", "WRESBAL", "NETLIQ", "WALCL", "TREAST", "WSHOMCB", "WLCFLPCL", "SWPT", "WDTGAL", "WTREGEN",
               "WLRRAOL", "WLRRAFOIAL", "WLFN", "WLODL", "WMTSECL1"]
    names = {s: m[0] for s, m in S.items()}
    names["NETLIQ"] = "Net liquidity (market proxy)"
    mom = [{"id": s, "name": names[s], "basis": "Weekly average" if s in ("WRESBAL", "WTREGEN") else "Wednesday level",
            **momentum(wed, col[s])} for s in mom_ids]

    rev = revisions(old, col, wed) + revisions_daily(old, daily, dd, r["RPONTTLD"])
    prev_log = (old or {}).get("revision_log", [])
    if rev:
        prev_log = ([{"seen": now.astimezone(UTC).strftime("%Y-%m-%d"), "n": len(rev), "items": rev[:20]}] + prev_log)[:30]
    nxt = next(((w, d, o) for w, d, o in rel if at_ny(d, 16, 30) > now), None)
    return {
        "schema": SCHEMA, "version": VERSION, "vote": 0, "as_of": as_of,
        "generated_at": now.astimezone(UTC).strftime(ISO),
        "next_release": None if not nxt else {"week": nxt[0].isoformat(), "at": at_ny(nxt[1], 16, 30).astimezone(UTC)
                                              .strftime(ISO), "official": nxt[2]},
        "checks": checks, "attribution": {str(n): attribution(n) for n in (1, 4, 13)},
        "divergence": {"weeks": len(opp), "opposite": sum(opp), "opposite_52w": sum(opp[-52:]), "now": opp[-1]},
        "adequacy": adq, "gdp_first": gdp_new, "stress": {"state": state, "gauges": gauges, "calendar": calendar_note(date.fromisoformat(last_day)),
                                    "as_of": last_day, "later": later, "history": past},
        "momentum": mom, "status": status, "revision_log": prev_log, "accepted_losses": accepted,
        "weekly": {"dates": wed, "cols": {k: [round(x) for x in v] for k, v in col.items()}},
        "daily": {"dates": dd, "cols": daily},
    }


def replay(r, since="2019-04-15", now=None):
    """State of every session since the facility gauges can be read. Descriptive, with revised data."""
    check_dates(r, now or datetime.now(UTC))
    _, bad = check_balance(r, wednesdays(r))
    if bad:
        raise DeskError("two published lines disagree: %s" % (bad[:3],))
    gs = gauge_series(r)
    out = ["date,state," + ",".join(g[0] for g in GAUGES)]
    for d in sorted(x for x in r["SOFR"] if x >= since and x <= cut_day(gs)):
        state, rows = stress_at(gs, r["WRBWFRBL"], d)
        out.append(",".join([d, state] + [x["state"] for x in rows]))
    return "\n".join(out) + "\n"


def substance(doc):
    return {k: v for k, v in (doc or {}).items() if k != "generated_at"}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "data", "usd_liquidity_desk.json"))
    ap.add_argument("--csv-dir")
    ap.add_argument("--now")
    ap.add_argument("--accept-loss", metavar="REASON", help="only when the source has officially withdrawn a value")
    ap.add_argument("--replay", help="write the state of every session to this file and stop")
    a = ap.parse_args(argv)
    now = datetime.fromisoformat(a.now) if a.now else datetime.now(UTC)
    if a.replay:
        try:
            txt = replay(load(a.csv_dir), now=now)
        except (DeskError, ValueError, OSError, KeyError) as e:
            print("NOT WRITTEN: %s: %s" % (type(e).__name__, e), file=sys.stderr)
            return 1
        with open(a.replay, "w", encoding="utf-8") as fh:
            fh.write(txt)
        return 0
    old = None
    if os.path.exists(a.out):
        with open(a.out, encoding="utf-8") as fh:
            old = json.load(fh)
    try:
        doc = build(load(a.csv_dir), now, old, accept=a.accept_loss)
    except (DeskError, ValueError, OSError, KeyError) as e:
        print("NOT WRITTEN: %s: %s" % (type(e).__name__, e), file=sys.stderr)
        return 1
    if substance(doc) == substance(old):
        print("no change, as_of=%s" % doc["as_of"])
        return 0
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    tmp = a.out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        fh.write("\n")
    os.replace(tmp, a.out)
    print("written, as_of=%s stress=%s" % (doc["as_of"], doc["stress"]["state"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
