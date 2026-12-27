#!/usr/bin/env python3
"""US Bank Credit & Funding Desk (H.8) engine v1.3.

Rules: docs/US_BANK_DESK_REGLAS.md. Standard library only. Context page: VOTE 0.

  python3 engine/bank_desk.py [--out data/us_bank_desk.json] [--csv-dir DIR] [--notes FILE] [--now ISO]

Levels are the published ones. Every change leaves out the jumps the Fed reports in its notices.
Nothing is written if a source is missing, a date is lost or the balance sheet does not close.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import tempfile
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import usd_desk as U  # noqa: E402  calendar, CSV, GDP dates, percentiles and loss control, already audited
from usd_desk import DeskError, ISO, NY, UTC, add_bd, at_ny, is_bd, pct_rank  # noqa: E402

VERSION = "1.3"
SCHEMA = "us-bank-desk-v1"
START = "2015-01-07"
NOTES_URL = "https://www.federalreserve.gov/releases/h8/h8notes.htm"
CAL_URL = "https://fred.stlouisfed.org/releases/calendar?rid=22&vs=%s&ve=%s&view=week"
GROUPS = [("L", "Large US banks"), ("S", "Small US banks"), ("F", "Foreign banks in the US")]

# key: (FRED id, name, multiplier to $ millions)
S = {
    "CR": ("TOTBKCR", "Bank credit", 1000), "LL": ("TOTLL", "Loans and leases", 1000),
    "SEC": ("SBCACBW027SBOG", "Securities", 1000), "TS": ("TASACBW027SBOG", "Treasury and agency securities", 1000),
    "CI": ("TOTCI", "Commercial and industrial loans", 1000), "RE": ("RELACBW027SBOG", "Real estate loans", 1000),
    "CRE": ("CREACBW027SBOG", "Commercial real estate loans", 1000), "CO": ("CLSACBW027SBOG", "Consumer loans", 1000),
    "AO": ("AOLACBW027SBOG", "All other loans", 1000), "NF": ("LNFACBW027SBOG", "Loans to nonbank financials", 1000),
    "DE": ("DPSACBW027SBOG", "Deposits", 1000), "LT": ("LTDACBW027SBOG", "Large time deposits", 1000),
    "OD": ("ODSACBW027SBOG", "Other deposits", 1000), "BO": ("H8B3094NCBA", "Borrowings", 1),
    "ND": ("NDFACBW027SBOG", "Net due to related foreign offices", 1000), "OL": ("H8B3095NCBA", "Other liabilities", 1),
    "LI": ("TLBACBW027SBOG", "Total liabilities", 1000), "TA": ("TLAACBW027SBOG", "Total assets", 1000),
    "RS": ("RALACBW027SBOG", "Assets less liabilities", 1000), "CA": ("CASACBW027SBOG", "Cash", 1000),
}
BY_GROUP = {"DE": "DPS", "LL": "LLB", "SEC": "SBC", "CA": "CAS", "ND": "NDF", "LT": "LTD", "NF": "LNF"}
for _k, _p in BY_GROUP.items():
    for _g, _c in (("L", "LCB"), ("S", "SCB"), ("F", "FRI")):
        S[_k + _g] = ("%s%sW027SBOG" % (_p, _c), "%s, %s" % (S[_k][1], dict(GROUPS)[_g].lower().replace("us ", "US ").replace(" us", " US")), 1000)
for _g, _c in (("L", "LGA"), ("S", "SMA"), ("F", "FRA")):
    S["BO" + _g] = ("H8B3094N" + _c, "Borrowings, " + dict(GROUPS)[_g].lower().replace("us ", "US ").replace(" us", " US"), 1)
GDP = "GDP"


# ───────────── sources ─────────────
def load(csv_dir=None):
    ids = {k: v[0] for k, v in S.items()}
    ids[GDP] = "GDP"
    with ThreadPoolExecutor(6) as ex:
        raw = dict(zip(ids, ex.map(lambda i: U.fetch(i, csv_dir), ids.values())))
    out = {k: {d: raw[k][d] * v[2] for d in raw[k] if d >= START} for k, v in S.items()}
    out[GDP] = {d: v * 1000 for d, v in raw[GDP].items() if d >= "2015-01-01"}
    return out


def fetch_notes(path=None):
    if path:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    return U.curl(NOTES_URL, 40)


# ───────────── notices ─────────────
def item_key(name):
    """Line of this page to which an item of a notice belongs. None: a line this page does not use."""
    n = name.lower().strip(" ,;:")
    n = re.sub(r"^(and|billion)\b[ ,;]*", "", n)
    n = re.sub(r"^and\b\s*", "", n)
    if "loans to commercial banks" in n or "allowance" in n or "federal funds" in n:
        return None
    if "nondepository" in n:
        return "NF"
    if "not elsewhere classified" in n:
        return "OT"
    if n.startswith("commercial and industrial"):
        return "CI"
    if n.startswith("real estate"):
        return "CRE" if "commercial real estate" in n else "RR"
    if n.startswith("consumer"):
        return "CO"
    if n.startswith("deposits, large time"):
        return "LT"
    if n.startswith("deposits"):
        return "OD"
    if n.startswith("borrowings"):
        return "BO"
    if n.startswith("net due"):
        return "ND"
    if n.startswith("cash"):
        return "CA"
    if n == "loans":
        return "LX"
    if n == "securities":
        return "SX"
    if n.startswith("treasury and agency"):
        return "TS"
    if n.startswith("other securities"):
        return "OS"
    if n.startswith("other asset") or n.startswith("other liabilit"):
        return None
    raise ValueError("unknown item: %s" % n)


def plain(p):
    """Text of a notice with one way of writing a fall: -$5.4. The Fed's own text is kept apart for the page."""
    p = "".join("-" if unicodedata.category(c) == "Pd" or c in "\u2212\u207b\u2043" else "" if unicodedata.category(c) == "Cf" else c for c in p)
    p = re.sub(r"(?:\bminus|\bnegative|(?<=[\s,])-)\s+\$", "-$", p)
    p = re.sub(r"(?:\bplus|(?<=[\s,])\+)\s+\$", "+$", p)
    return re.sub(r"\$\s*([+-])\s*(?=\d)", r"\1$", p)


NUM = r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?: (billion|million))?(?![\w,.]*\d)"
ITEM = re.compile(r"[;,\s]*(?:and )?([A-Za-z][A-Za-z ,'()&-]*?),?\s*([+-]?)\$" + NUM + r"(?=\s*(?:[;,.]| and |$))")
LEFT = re.compile(r"[;,\s]*(?:and )?\$" + NUM + r" ([A-Za-z][A-Za-z ,'()&-]*?)(?=\s*;|\s*,? and \$|$)")
OFF = 0.35                                                         # $ billions: the notices round each amount to 0.1
SLIPS = {"8e82ccd4245f": "2026-09-30: assets +0.9, no liabilities, and the Fed wrote that the residual decreased"}   # read by hand


def billions(amount, unit):
    return float(amount.replace(",", "")) / (1000 if unit == "million" else 1)


def read_list(text, rx=ITEM):
    """Every item of a list. The whole list must be understood: what is left over is never skipped."""
    out, i, text = [], 0, text.strip().rstrip(" ;.,")
    while i < len(text):
        m = rx.match(text, i)
        if not m:
            raise ValueError("not understood: %s" % text[i:i + 60])
        if rx is LEFT:
            out.append((m[3], -billions(m[1], m[2])))
        else:
            if m[1].endswith("-"):
                raise ValueError("doubtful sign: %s" % m[0])
            out.append((m[1], billions(m[3], m[4]) * (-1 if m[2] == "-" else 1)))
        i = m.end()
    if not out:
        raise ValueError("empty list")
    return out


def squares(p, assets, debts, slip=False):
    """The notice against itself: assets less liabilities must give the residual the Fed states, with its direction."""
    total = sum(-a if "allowance" in n.lower() else a for n, a in assets) - sum(a for _, a in debts)
    m = re.search(r"residual \(assets less liabilities\) (increased|decreased) \$" + NUM, p)
    if m:
        want = billions(m[2], m[3])
        if want <= OFF:                                            # as small as the rounding: its direction says nothing
            return abs(abs(total) - want) <= OFF
        return abs(total - want * (1 if (m[1] == "increased") != slip else -1)) <= OFF
    if abs(total) <= OFF:
        return True
    m = re.search(r"(acquired|divested|increased) \$" + NUM, p)    # no residual: only a list with one side, against the size and direction of the operation
    if not m or (assets and debts):
        return False
    size = billions(m[2], m[3])
    return abs((total if assets else -total) - size * (-1 if m[1] == "divested" else 1)) <= 0.15 * size


def read_paragraph(p):
    """Items of one paragraph of the Fed, in $ millions and with sign. None if there is any doubt."""
    slip = mark(p) in SLIPS
    p = re.sub(r"\([^()]*\$[^()]*\)", "", plain(p))               # details in brackets repeat an amount already given
    out = {}

    def add(items):
        for name, amount in items:
            k = item_key(name)
            if k:
                out[k] = round(out.get(k, 0) + amount * 1000, 1)
        return out

    m = re.search(r"reclassified (\S*\$.*?) to ((?:all )?other .*|commercial .*|consumer .*|real estate .*)", p)
    if m:
        moved = read_list(m[1], LEFT) + read_list(re.split(r"\.\s+The residual|\.\s+These|\.\s*$", m[2])[0])
        if any(a < 0 for _, a in moved[len(read_list(m[1], LEFT)):]) or not squares(p, moved, [], slip):
            return None
        return add(moved)
    side = {}
    for kind, part in re.findall(r"major (asset|liability) items? affected (?:were|was) the following: (.*?)(?=\.\s+The (?:major|residual)|\.\s*$|$)", p):
        side.setdefault(kind, []).extend(read_list(part))
    if side:
        assets, debts = side.get("asset", []), side.get("liability", [])
        if "divested" in p and not any(a < 0 for _, a in assets + debts):
            assets, debts = [(n, -a) for n, a in assets], [(n, -a) for n, a in debts]
        return add(assets + debts) if squares(p, assets, debts, slip) else None
    m = re.search(r"(acquired|divested) \$" + NUM + r" in loans \(([^)]*)\)", p)
    if m:
        return add([(m[4], billions(m[2], m[3]) * (1 if m[1] == "acquired" else -1))])
    moved = [(re.sub(r"^.*\d{4}, ", "", n), billions(a, u) * (1 if w == "increased" else -1)) for n, w, a, u in
             re.findall(r"(?:, | and |^)([A-Za-z][^$]*?) (?:are|is) estimated to have (increased|decreased) \$" + NUM, p)]
    return add(moved) if moved and squares(p, moved, [], slip) else None


def written(p):
    """Amounts as written, without their sign: a real correction changes them, a new way of printing does not."""
    return " ".join("%g" % billions(a, u) for a, u in re.findall(r"\$" + NUM, plain(p)))


def mark(p):
    """Mark of the text. Signs, amounts and decimals count; spaces and other punctuation do not."""
    return hashlib.sha256(re.sub(r"[^\w$+.-]|\.(?!\d)|(?<!\s)-(?!\$)", "", re.sub(r"\s+", " ", plain(p))).encode()).hexdigest()[:12]


def parse_notes(page, since=START):
    """Every notice since the start of the series: date, who, text and items."""
    out, seen = [], set()
    blocks = re.findall(r'<a name="notes_(\d{8})">.*?</h3></center>(.*?)</div>', page, re.S)
    if len(blocks) != len(re.findall(r"""name\s*=\s*["']?notes_\d""", page)):
        raise DeskError("the page of notices has dates that cannot be read")
    for d, body in blocks:
        iso = "%s-%s-%s" % (d[:4], d[4:6], d[6:])
        date.fromisoformat(iso)
        if iso < since:
            continue
        for raw in re.split(r"</p>", body):
            p = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw))).strip()
            if not re.search(r"\$|billion|million", p):
                continue
            same = (iso, mark(p))
            if same in seen:                                       # the page repeats one paragraph word for word
                continue
            seen.add(same)
            who = "F" if re.search(r"(?:^|, |of some |the )foreign-related institutions", p, re.I) else "US"
            try:
                items = read_paragraph(p)
            except ValueError:
                items = None
            out.append({"date": iso, "who": who, "id": same[1], "written": written(p), "text": p, "items": items})
    if not out:
        raise DeskError("the page of notices has no notices")
    return sorted(out, key=lambda x: x["date"], reverse=True)


def set_twins_aside(notes, previous, *, strict=False):
    """Two notices of one date, from the same banks, with the same lines and signs: two operations, or one written twice?
    Nobody can tell from the page, so neither is used, unless both (date, id) are already in the published file."""
    known = {(n["date"], n.get("id")) for n in previous if n["items"]}
    kind = lambda n: (n["date"], n["who"], tuple(sorted((k, v > 0) for k, v in n["items"].items())))
    groups = {}
    for n in notes:
        if n["items"]:
            groups.setdefault(kind(n), []).append(n)
    for g in groups.values():
        if len(g) > 1 and any((n["date"], n["id"]) not in known for n in g):
            if strict:
                raise DeskError("ambiguous notices on %s: review before replay" % g[0]["date"])
            for n in g:
                n["items"] = None
    return notes


def merge_notices(prev, new):
    """(notices to use, dates under review, corrections). A notice already published never goes away on its own.

    New notices enter. The same notice with other amounts written, on the same lines and with the same signs, is an official correction:
    it enters and is recorded. Anything else (missing, unreadable, other lines, other signs, or read differently with the same amounts
    written) keeps the published copy of that date until somebody accepts the change.
    """
    use, review, fixed = [], [], []
    for d in sorted({n["date"] for n in prev + new}, reverse=True):
        was, now, lost, here = [n for n in prev if n["date"] == d], [n for n in new if n["date"] == d], [], []
        left = list(now)
        signs = lambda n: {k: v > 0 for k, v in n["items"].items()}
        for same in (lambda a, b: a.get("id") == b["id"] and a["items"] == b["items"],
                     lambda a, b: a["who"] == b["who"] and a["items"] == b["items"],
                     lambda a, b: a["who"] == b["who"] and b["items"] is not None and (
                         a["items"] is None or (signs(a) == signs(b) and a.get("written", b["written"]) != b["written"]))):
            lost = []
            for a in was:
                b = next((x for x in left if same(a, x)), None)
                if b is None:
                    lost.append(a)
                    continue
                left.remove(b)
                if a["items"] != b["items"]:
                    here.append({"date": d, "old": a["items"], "new": b["items"]})
            was = lost
        if lost:
            review.append({"date": d, "lost": len(lost)})
            use += [n for n in prev if n["date"] == d]
        else:
            use += now
            fixed += here
    return use, review, fixed


# what each line of the page takes from the notices. RR homes, OS other securities; LX and SX: loans and securities with no detail
PARTS = {"RE": ("RR", "CRE"), "SEC": ("TS", "OS", "SX"), "HF": ("CI", "RR", "CRE", "CO"), "AO": ("NF", "OT"), "DE": ("LT", "OD")}
PARTS["LL"] = PARTS["HF"] + ("NF", "OT", "LX")
PARTS["CR"] = PARTS["LL"] + PARTS["SEC"]


def jumps(notes, key, who=None):
    """Jump per week of one line, in $ millions."""
    out = {}
    for n in notes:
        if n["items"] and (who is None or n["who"] == who):
            v = sum(n["items"].get(k, 0) for k in PARTS.get(key, (key,)))
            if v:
                out[n["date"]] = out.get(n["date"], 0) + v
    return out


# ───────────── balance sheet ─────────────
def checks():
    g = lambda *ks: lambda r, d: sum(r[k][d] for k in ks)
    rows = [("Bank credit", "Loans and securities", "CR", g("LL", "SEC")),
            ("Loans", "Business, real estate, consumer and all other loans", "LL", g("CI", "RE", "CO", "AO")),
            ("Deposits", "Large time deposits and other deposits", "DE", g("LT", "OD")),
            ("Liabilities", "Deposits, borrowings, net due to foreign offices and other liabilities", "LI", g("DE", "BO", "ND", "OL")),
            ("Assets", "Liabilities and the published residual", "TA", g("LI", "RS"))]
    for k in ("DE", "LL", "SEC", "CA", "BO", "ND", "LT", "NF"):
        rows.append((S[k][1] + " by group", "Large, small and foreign banks", k, g(k + "L", k + "S", k + "F")))
    return rows


TOL = 2


def check_balance(r, wed):
    out, bad = [], []
    for name, lines, k, f in checks():
        diffs = [(d, r[k][d] - f(r, d)) for d in wed]
        bad += [(name, d, round(v, 1)) for d, v in diffs if abs(v) > TOL]
        out.append({"name": name, "lines": lines, "tolerance": TOL, "weeks": len(diffs), "last": round(diffs[-1][1], 1),
                    "max": round(max(abs(v) for _, v in diffs), 1)})
    return out, bad


def wednesdays(r):
    last = {max(r[k]) for k in S}
    if len(last) != 1:
        raise DeskError("H.8 series do not share the last Wednesday: %s" % sorted(last))
    wed = sorted(set.intersection(*[set(r[k]) for k in S]))
    if any(date.fromisoformat(b) - date.fromisoformat(a) != timedelta(7) for a, b in zip(wed, wed[1:])) \
            or any(len(r[k]) != len(wed) for k in S):
        raise DeskError("missing Wednesday in the H.8 history")
    return wed


# ───────────── calendar ─────────────
def rule_release(wed):
    """Friday of the following week; Thursday if that Friday is a federal holiday (Fed, About the H.8)."""
    d = wed + timedelta(9)
    return d if is_bd(d) else add_bd(d, -1)


def release_week(d):
    """Wednesday that a release day belongs to: each week owns seven days, from its second Thursday to the Wednesday after."""
    return d - timedelta(8 + (d.weekday() - 3) % 7)


def official_days(today, saved, fetcher=None):
    """Official release days, week by week: the new answer first, and what was already known for the weeks it leaves out."""
    try:
        days = U.parse_calendar((fetcher or U.curl)(CAL_URL % (today - timedelta(14), today + timedelta(28))))
    except (DeskError, OSError):
        days = []
    have = {release_week(d) for d in days}
    kept = [d for d in map(date.fromisoformat, saved) if release_week(d) not in have and d >= today - timedelta(21)]
    return sorted(days + kept)


def releases(as_of, today, fetcher=None, saved=(), official=None):
    if official is None:
        official = official_days(today, saved, fetcher)
    out, wed = [], as_of + timedelta(7)
    while wed <= today + timedelta(14):
        hit = [d for d in official if release_week(d) == wed]
        out.append((wed, hit[0] if hit else rule_release(wed), bool(hit)))
        wed += timedelta(7)
    return out


def freshness(day, now):
    due, late = at_ny(day, 16, 30), at_ny(add_bd(day, 1), 23, 59)
    return ("FRESH" if now < due else "DUE" if now <= late else "LATE"), due.astimezone(UTC), late.astimezone(UTC)


def check_dates(r, now):
    today = now.astimezone(NY).date()
    for k in r:
        for iso in r[k]:
            d = date.fromisoformat(iso)
            if k == GDP:
                ok = d.day == 1 and d.month % 3 == 1 and (d + timedelta(93)).replace(day=1) <= today
            else:
                ok = d.weekday() == 2 and d + timedelta(8) <= today
            if not ok:
                raise DeskError("%s has an impossible date: %s" % (k, iso))


# ───────────── statistics ─────────────
WIN, LEAST = 156, 52


class Line:
    """One line of the balance sheet, with and without the jumps of the notices."""

    def __init__(self, wed, vals, jump):
        self.wed, self.raw, self.jump, acc, self.adj = wed, vals, jump, 0.0, []
        for d, v in zip(wed, vals):
            acc += jump.get(d, 0)
            self.adj.append(v - acc)

    def change(self, n, i=None):
        i = len(self.raw) - 1 if i is None else i
        return self.adj[i] - self.adj[i - n] if i >= n else None

    def jumped(self, n, i=None):
        """Weeks with a jump inside the window."""
        i = len(self.raw) - 1 if i is None else i
        return sum(self.jump.get(d, 0) for d in self.wed[max(0, i - n + 1):i + 1])

    def growth(self, n, i=None):
        i = len(self.raw) - 1 if i is None else i
        return 100 * self.change(n, i) / self.raw[i - n] if i >= n and self.raw[i - n] > 0 else None


def rank(f, i):
    """Percentile of f(i) against the 156 weeks before it."""
    v, hist = f(i), [x for x in (f(j) for j in range(max(0, i - WIN), i)) if x is not None]
    return None if v is None or len(hist) < LEAST else pct_rank(hist, v)


def streak(line):
    n, wk = 0, [line.change(1, i) for i in range(1, len(line.raw))]
    for x in reversed(wk):
        s = (x > 0) - (x < 0)
        if s == 0 or (n and (n > 0) != (s > 0)):
            break
        n += s
    return n


def summary(key, line):
    i = len(line.raw) - 1
    d4, p4 = line.change(4), line.change(4, i - 4)
    pc = (lambda n: line.growth(n)) if key != "ND" else (lambda n: None)     # a net balance has no meaningful % change
    move = lambda n: (lambda j: line.growth(n, j)) if key != "ND" else (lambda j: line.change(n, j))
    return {"id": key, "name": S[key][1] if key in S else key, "level": line.raw[-1],
            **{"d%d" % n: line.change(n) for n in (1, 4, 13, 52)}, **{"j%d" % n: line.jumped(n) for n in (1, 4, 13, 52)},
            "g4": pc(4), "g13": pc(13), "g52": pc(52),
            "pct4": rank(move(4), i), "pct13": rank(move(13), i),
            "accel": d4 - p4, "jaccel": abs(line.jumped(4)) + abs(line.jumped(4, i - 4)), "streak": streak(line)}


def credit_state(g, p):
    if g is None or p is None:
        return "INCOMPLETE"
    return "SHRINKING" if g < 0 else "SLOW" if p < 20 else "FAST" if p > 80 else "NORMAL"


ANCHOR = 0.5   # % of the group's deposits


def gauge(line, base, sign, i):
    """Four-week move against the group's deposits. sign -1: a fall is the bad side."""
    f = lambda j: sign * 100 * line.change(4, j) / base[j - 4] if j >= 4 else None
    v, p = f(i), rank(f, i)
    if v is None or p is None:
        return v, p, "NO DATA"
    ok = v >= ANCHOR
    return v, p, "EXTREME" if ok and p >= 99 else "UNUSUAL" if ok and p >= 95 else "NORMAL"


def funding_state(g):
    """g: list of (group, state), two gauges per group."""
    if any(s == "NO DATA" for _, s in g):
        return "INCOMPLETE"
    by = {}
    for grp, s in g:
        by.setdefault(grp, []).append(s)
    if any(all(s == "EXTREME" for s in v) for v in by.values()):
        return "SEVERE STRESS"
    if any(all(s != "NORMAL" for s in v) for v in by.values()):
        return "FUNDING STRESS"
    n = sum(s != "NORMAL" for _, s in g)
    return "PRESSURE" if n >= 2 else "WATCH" if n else "NORMAL"


def bridge_state(d4, p):
    if d4 is None or p is None:
        return "INCOMPLETE"
    return "DOLLARS IN" if d4 > 0 and p >= 80 else "DOLLARS OUT" if d4 < 0 and p <= 20 else "LITTLE CHANGED"


# ───────────── build ─────────────
def lines(r, wed, notes):
    """Group lines have no correction except the foreign ones: the notices do not separate large from small."""
    ln = {}
    for k in S:
        base, grp = (k[:-1], k[-1]) if k[-1] in "LSF" and k[:-1] in S and k not in ("LL",) else (k, None)
        if grp in ("L", "S") or base in ("LI", "TA", "RS", "OL"):
            j = {}
        else:
            j = jumps(notes, base, "F" if grp == "F" else None)
        ln[k] = Line(wed, [r[k][d] for d in wed], j)
    ot = {d: r["AO"][d] - r["NF"][d] for d in wed}
    ln["OT"] = Line(wed, [ot[d] for d in wed], jumps(notes, "OT"))
    ln["HF"] = Line(wed, [r["CI"][d] + r["RE"][d] + r["CO"][d] for d in wed], jumps(notes, "HF"))
    return ln


def gauges_at(ln, i):
    out = []
    for g, name in GROUPS[:2]:
        for key, label, sign in (("DE", "Deposits falling", -1), ("BO", "Borrowing more", 1)):
            v, p, st = gauge(ln[key + g], ln["DE" + g].raw, sign, i)
            out.append({"key": key + g, "group": g, "name": "%s: %s" % (name, label.lower()), "value": v, "pct3y": p,
                        "usd": ln[key + g].change(4, i), "anchor": ANCHOR, "state": st})
    return out


def states_at(ln, i):
    g = gauges_at(ln, i)
    c = ln["CR"]
    return (credit_state(c.growth(13, i), rank(lambda j: c.growth(13, j), i)),
            funding_state([(x["group"], x["state"]) for x in g]),
            bridge_state(ln["ND"].change(4, i), rank(lambda j: ln["ND"].change(4, j), i)), g)


def build(r, page, now, old=None, cal_fetcher=None, accept=None):
    """page: text of the notices, or None if it did not answer."""
    check_dates(r, now)
    wed = wednesdays(r)
    chk, bad = check_balance(r, wed)
    if bad:
        raise DeskError("two published lines disagree: %s" % (bad[:3],))
    as_of = wed[-1]
    if old and old.get("as_of", "") > as_of:
        raise DeskError("source is older (%s) than the published file (%s)" % (as_of, old["as_of"]))
    today = now.astimezone(NY).date()
    saved = (old or {}).get("calendar")
    if saved is None:                                              # a file from before v1.2 only kept the next release
        nxt = (old or {}).get("next_release") or {}
        saved = [datetime.fromisoformat(nxt["at"].replace("Z", "+00:00")).astimezone(NY).date().isoformat()] if nxt.get("official") else []
    official = official_days(today, saved, cal_fetcher)
    (_, out_on, confirmed), *rel = releases(date.fromisoformat(as_of) - timedelta(7), today, official=official)
    if now < at_ny(out_on, 16, 15):
        raise DeskError("the week of %s is not released until %s 16:15 New York" % (as_of, out_on))
    if not old and (not confirmed or not rel[0][2]):
        raise DeskError("first build requires official H.8 dates for this week and the next")
    gone = U.lost(old, r, now)
    if gone and not accept:
        raise DeskError("published values have disappeared (%d): %s" % (len(gone), ", ".join("%s %s" % (x["series"], x["date"]) for x in gone[:6])))
    if not old and wed[0] != START:                                # later runs are covered by the loss control above
        raise DeskError("the history does not start on %s" % START)

    prev = (old or {}).get("notices", {})
    try:
        notes, read_at = parse_notes(page) if page else None, now.astimezone(UTC).strftime(ISO)
        if notes and not accept:                                   # accepting says that both are real
            set_twins_aside(notes, prev.get("items", []))
    except (DeskError, ValueError):
        notes = None
    review, notice_log = prev.get("review", []), prev.get("log", [])
    if not notes:
        if not prev:
            raise DeskError("the Fed's notices cannot be read and there is no earlier copy")
        notes, read_at = prev["items"], prev["read_at"]
    elif prev:
        merged, review, fixed = merge_notices(prev["items"], notes)
        if accept:
            fixed += [{"date": x["date"], "old": [n["items"] for n in prev["items"] if n["date"] == x["date"]],
                       "new": [n["items"] for n in notes if n["date"] == x["date"]], "reason": accept} for x in review]
            review = []
        else:
            notes = merged
        notice_log = [{"seen": today.isoformat(), **x} for x in fixed] + notice_log

    ln = lines(r, wed, notes)
    i = len(wed) - 1
    credit, funding, bridge, gauges = states_at(ln, i)

    # a recent notice about deposits or debt cannot be split between large and small banks: say it beside the gauges
    since = wed[i - 3]
    near = [n["date"] for n in notes if n["date"] >= since and n["who"] == "US" and (n["items"] is None or {"LT", "OD", "BO"} & set(n["items"]))]

    # destination of the new loans
    dest = [("CI", "Businesses"), ("RE", "Real estate"), ("CO", "Consumers"), ("NF", "Nonbank financials"), ("OT", "Other loans")]
    names = {"OT": "Other loans", "HF": "Households and businesses", "TA": "Total assets, as published"}
    who = {}
    for n in (4, 13, 52):
        tot = ln["LL"].change(n)
        rows = [{"key": k, "name": nm, "change": ln[k].change(n), "jump": ln[k].jumped(n)} for k, nm in dest]
        rest = tot - sum(x["change"] for x in rows)
        who[str(n)] = {"from": wed[-1 - n], "to": as_of, "total": tot, "base": ln["LL"].raw[-1 - n], "jump": sum(abs(x["jump"]) for x in rows), "rows": rows,
                       "hf": ln["HF"].change(n), "securities": ln["SEC"].change(n), "credit": ln["CR"].change(n), "rest": rest}

    # credit impulse, in % of one quarter of GDP. A quarter counts from the day it was first published
    gdp_new = dict((old or {}).get("gdp_first", {}))
    for q in r[GDP]:
        if q not in U.FIRST_GDP and q not in gdp_new:
            gdp_new[q] = today.isoformat()

    gdp_late = {q: U.freshness("Q", date.fromisoformat(q), now, None)[2] for q in r[GDP]}

    def gdp_at(d):
        """Latest quarter known that day. None if the next one was already late: no impulse with an old GDP."""
        q = max((q for q in r[GDP] if U.FIRST_GDP.get(q, gdp_new.get(q)) <= d), default=None)
        return q if q and at_ny(date.fromisoformat(d), 23, 59) <= gdp_late[q] else None

    impulse = [None] * len(wed)
    for j in range(26, len(wed)):
        q = gdp_at(wed[j])
        if q:
            impulse[j] = round(100 * (ln["CR"].change(13, j) - ln["CR"].change(13, j - 13)) / (r[GDP][q] / 4), 3)

    ratio = lambda a, b: [100 * x / y for x, y in zip(ln[a].raw, ln[b].raw)]
    ratios = []
    for key, name, a, b in (("ldr", "Loans / deposits", "LL", "DE"), ("bdr", "Borrowings / deposits", "BO", "DE"),
                            ("cash", "Cash / assets", "CA", "TA"), ("lt", "Large time deposits / deposits", "LT", "DE")):
        v = ratio(a, b)
        ratios.append({"key": key, "name": name, "value": v[-1], "d13": v[-1] - v[-14], "pct3y": rank(lambda j: v[j], i),
                       "groups": {g: 100 * ln[a + g].raw[-1] / ln[b + g].raw[-1] for g, _ in GROUPS if a + g in ln and b + g in ln}})
    gaps = []
    for name, a, b, note in (("Loans − deposits", "LL", "DE", "Positive: loans grow faster than deposits"),
                             ("Borrowings − deposits", "BO", "DE", "Positive: banks fund themselves more with debt"),
                             ("Business loans − all loans", "CI", "LL", "Positive: credit leans towards businesses")):
        f = lambda n: lambda j: None if j < n else ln[a].growth(n, j) - ln[b].growth(n, j)
        gaps.append({"name": name, "note": note, **{"g%d" % n: f(n)(i) for n in (4, 13, 52)}, "pct13": rank(f(13), i),
                     "est": any(ln[k].jump.get(d) for k in (a, b) for d in wed[-52:])})

    group = []
    for g, name in GROUPS:
        row = {"key": g, "name": name, "cols": {}}
        for k in ("DE", "LT", "BO", "CA", "LL", "NF", "SEC", "ND"):
            x = ln[k + g]
            move = lambda n: (lambda j: x.growth(n, j)) if k != "ND" else (lambda j: x.change(n, j))
            row["cols"][k] = {"level": x.raw[-1], "d1": x.change(1), "d4": x.change(4), "d13": x.change(13), "d52": x.change(52),
                              "g4": None if k == "ND" else x.growth(4), "pct4": rank(move(4), i), "pct13": rank(move(13), i),
                              "j4": x.jumped(4), "j13": x.jumped(13), "j52": x.jumped(52)}
        group.append(row)

    st, due, late = freshness(rel[0][1], now)
    stat = [{"id": k, "code": S[k][0], "name": S[k][1], "freq": "H8", "source": "H.8", **U.received("H8", r[k]),
             "value": r[k][as_of], "due": due.strftime(ISO), "late": late.strftime(ISO), "est": not rel[0][2]} for k in S]
    q = date.fromisoformat(max(r[GDP]))
    _, qdue, qlate = U.freshness("Q", q, now, None)
    stat.append({"id": GDP, "code": "GDP", "name": "Nominal GDP, annual rate", "freq": "Q", "source": "BEA", **U.received("Q", r[GDP]),
                 "value": r[GDP][q.isoformat()], "due": qdue.strftime(ISO), "late": qlate.strftime(ISO), "est": True})

    col = {k: [round(v) for v in ln[k].raw] for k in ln}
    rnd = lambda f: [None if v is None else round(v, 3) for v in (f(j) for j in range(len(wed)))]
    growth = {"CR": rnd(lambda j: ln["CR"].growth(13, j)), "LL": rnd(lambda j: ln["LL"].growth(13, j)), "DE": rnd(lambda j: ln["DE"].growth(13, j)),
              "DEL": rnd(lambda j: ln["DEL"].growth(4, j)), "DES": rnd(lambda j: ln["DES"].growth(4, j)), "impulse": impulse,
              **{"adj" + k: [round(v) for v in (x - ln[k].adj[-1] + ln[k].raw[-1] for x in ln[k].adj)] for k in ("CI", "RE", "CO", "NF", "OT")}}

    rev = sorted(U.revisions(old, col, wed), key=lambda x: -abs(x["new"] - x["old"]))
    log = (old or {}).get("revision_log", [])
    if rev:
        weeks = len({x["date"] for x in rev})
        log = ([{"seen": today.isoformat(), "n": len(rev), "weeks": weeks, "items": rev[:12]}] + log)[:30]
    keep = (date.fromisoformat(as_of) - timedelta(728)).isoformat()
    hist = [[wed[j]] + list(states_at(ln, j)[:3]) for j in range(max(0, i - 259), i + 1)]
    nxt = next(((w, d, o) for w, d, o in rel if at_ny(d, 16, 15) > now), None)
    mom = [summary(k, ln[k]) for k in ("CR", "LL", "SEC", "TS", "CI", "RE", "CRE", "CO", "NF", "OT", "HF", "DE", "LT", "OD", "BO", "ND", "CA", "TA")]
    for m in mom:
        m["name"] = names.get(m["id"], m["name"])
    return {
        "schema": SCHEMA, "version": VERSION, "vote": 0, "calendar": [d.isoformat() for d in official], "as_of": as_of, "generated_at": now.astimezone(UTC).strftime(ISO),
        "next_release": None if not nxt else {"week": nxt[0].isoformat(), "at": at_ny(nxt[1], 16, 15).astimezone(UTC).strftime(ISO), "official": nxt[2]},
        "credit": credit, "funding": {"state": funding, "gauges": gauges, "notices": near}, "bridge": bridge, "who": who, "momentum": mom,
        "groups": group, "ratios": ratios, "gaps": gaps,
        "impulse": {"value": impulse[-1], "prev": impulse[-14], "gdp_quarter": gdp_at(as_of)}, "gdp_first": gdp_new,
        "notices": {"read_at": read_at, "review": review, "log": notice_log, "items": [n if n["date"] >= keep else {**n, "text": ""} for n in notes]},
        "history": hist, "checks": chk, "status": stat, "revision_log": log,
        "accepted_losses": [{**x, "seen": today.isoformat(), "reason": accept} for x in gone] + (old or {}).get("accepted_losses", []),
        "weekly": {"dates": wed, "cols": col}, "growth": growth,
    }


def replay(r, page, old=None):
    """State of every week that can be judged. Descriptive, with revised data."""
    wed = wednesdays(r)
    if not page:
        raise DeskError("cannot replay without the Fed notices")
    prev = (old or {}).get("notices", {})
    if prev.get("review"):
        raise DeskError("resolve pending notice reviews before replay")
    previous = prev.get("items", [])
    notes = set_twins_aside(parse_notes(page), previous, strict=True)
    if previous:
        notes, review, _ = merge_notices(previous, notes)
        if review:
            raise DeskError("notice review required before replay: %s" % review[0]["date"])
    ln = lines(r, wed, notes)
    out = ["wednesday,credit,funding,bridge,deposits_large,borrowings_large,deposits_small,borrowings_small"]
    for j in range(len(wed)):
        c, f, b, g = states_at(ln, j)
        if "INCOMPLETE" not in (c, f, b):
            out.append(",".join([wed[j], c, f, b] + [x["state"] for x in g]))
    return "\n".join(out) + "\n"


def substance(doc):
    if not doc:
        return doc
    d = {k: v for k, v in doc.items() if k not in ("generated_at", "calendar")}
    d["notices"] = {k: v for k, v in d["notices"].items() if k != "read_at"}
    return d


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "us_bank_desk.json"))
    ap.add_argument("--csv-dir")
    ap.add_argument("--notes")
    ap.add_argument("--now")
    ap.add_argument("--accept-loss", metavar="REASON", help="only when the source has officially withdrawn a value")
    ap.add_argument("--replay", help="write the state of every week to this file and stop")
    a = ap.parse_args(argv)
    now = datetime.fromisoformat(a.now) if a.now else datetime.now(UTC)
    old = None
    if os.path.exists(a.out):
        with open(a.out, encoding="utf-8") as fh:
            old = json.load(fh)
    try:
        r = load(a.csv_dir)
        try:
            page = fetch_notes(a.notes)
        except (DeskError, OSError):
            page = None
        if a.replay:
            if os.path.realpath(a.replay) == os.path.realpath(a.out):
                raise DeskError("replay output must differ from the published JSON")
            result = replay(r, page, old)
            with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(a.replay))) as folder:
                tmp = os.path.join(folder, "history.csv")
                with open(tmp, "w", encoding="utf-8") as fh:
                    fh.write(result)
                os.replace(tmp, a.replay)
            return 0
        doc = build(r, page, now, old, accept=a.accept_loss)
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
    print("written, as_of=%s credit=%s funding=%s bridge=%s" % (doc["as_of"], doc["credit"], doc["funding"]["state"], doc["bridge"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
