"""Tests of the US Bank Desk engine. Synthetic data, no network."""
import copy
import json
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import bank_desk as B  # noqa: E402

NOW = datetime(2026, 12, 26, 17, 0, tzinfo=timezone.utc)
CAL = "<td>Friday December 18, 2026</td><td>Monday December 28, 2026</td><td>Thursday December 31, 2026</td>"
WED = [(date(2026, 12, 9) - timedelta(7 * i)).isoformat() for i in range(623)][::-1]
DCB = "Domestically chartered commercial banks "


def page(*notes):
    return "".join('<div><center><h3><a name="notes_%s">x</a></h3></center><p>%s</p></div>' % n for n in notes)


NOTE = page(("20261118", DCB + "divested $7.2 billion in assets and liabilities to nonbank institutions in the week ending November 18, 2026. The major asset "
             "items affected were the following: consumer loans, other consumer loans, automobile loans, -$1.8 billion; consumer loans, other consumer loans, all "
             "other consumer loans, -$5.4 billion; allowance for credit losses on loans and leases, -$0.5 billion; and cash assets, $7.3 billion. The residual "
             "(assets less liabilities) increased $0.6 billion."))


def world():
    """A banking system that closes, in $ millions."""
    r = {k: {} for k in B.S}
    for i, d in enumerate(WED):
        w = (i * 7919) % 101 - 50                                 # small, fixed, without trend
        put = lambda k, v: r[k].__setitem__(d, v)
        for g, n in (("L", 3), ("S", 2), ("F", 1)):
            put("DE" + g, 2_000_000.0 * n + 900 * n * i + 40 * n * w)
            put("LT" + g, 300_000.0 * n + 5 * i)
            put("BO" + g, 200_000.0 * n + 30 * n * w)
            put("ND" + g, 100_000.0 * (1 if g == "F" else -0.1) + 100 * w)
            put("CA" + g, 400_000.0 * n + 60 * w)
            put("SEC" + g, 500_000.0 * n + 100 * i + 20 * w)
            put("NF" + g, 200_000.0 * n + 80 * i + 5 * w)
            put("LL" + g, 1_500_000.0 * n + 700 * n * i + 25 * w)
        for k in ("DE", "LT", "BO", "ND", "CA", "SEC", "NF", "LL"):
            put(k, sum(r[k + g][d] for g in "LSF"))
        put("CR", r["LL"][d] + r["SEC"][d])
        put("CI", 2_000_000.0 + 1000 * i)
        put("RE", 3_000_000.0 + 900 * i)
        put("CO", 1_000_000.0 + 500 * i)
        put("AO", r["LL"][d] - r["CI"][d] - r["RE"][d] - r["CO"][d])
        put("CRE", 1_500_000.0)
        put("TS", 0.8 * r["SEC"][d])
        put("OD", r["DE"][d] - r["LT"][d])
        put("OL", 900_000.0)
        put("LI", r["DE"][d] + r["BO"][d] + r["ND"][d] + 900_000.0)
        put("RS", 1_500_000.0)
        put("TA", r["LI"][d] + 1_500_000.0)
    r["GDP"] = {date(y, m, 1).isoformat(): 30_000_000.0 for y in range(2014, 2027) for m in (1, 4, 7, 10)
                if "2014-07" <= "%d-%02d" % (y, m) <= "2026-07"}
    return r


W = world()


def build(r=None, notes=NOTE, now=NOW, old=None, **k):
    return B.build(copy.deepcopy(r or W), notes, now, old, cal_fetcher=lambda u: CAL, **k)


D = build()


def shift(r, key, grp, amount, weeks=1):
    """Move the last weeks of a group line and everything that must add up with it."""
    r = copy.deepcopy(r)
    for d in WED[-weeks:]:
        for k in {"DE": ("DE", "DE" + grp, "OD", "LI", "TA"), "BO": ("BO", "BO" + grp, "LI", "TA"), "ND": ("ND", "ND" + grp, "LI", "TA")}[key]:
            r[k][d] += amount
    return r


class Notices(unittest.TestCase):
    one = staticmethod(lambda text, who="US": B.parse_notes(page(("20261118", text)))[0])

    def test_signed_items(self):
        n = B.parse_notes(NOTE)[0]
        self.assertEqual((n["date"], n["who"], n["items"]), ("2026-11-18", "US", {"CO": -7200.0, "CA": 7300.0}))

    def test_divested_without_signs_is_a_fall(self):
        n = self.one(DCB + "divested $87 billion in assets to nonbank institutions in the week ending March 22, 2023. The major asset items affected were the "
                     "following: securities, $27 billion; and loans, $60 billion.")
        self.assertEqual(n["items"], {"SX": -27000.0, "LX": -60000.0})

    def test_acquired_is_a_rise(self):
        n = self.one(DCB + "acquired $9.6 billion in assets and liabilities of nonbank institutions in the week ending October 14, 2020. The major asset items "
                     "affected were the following: consumer loans, credit cards and other revolving plans, $1.5 billion; and cash assets, $8.1 billion. The major "
                     "liability items affected were the following: deposits, large time deposits, $2.5 billion; and deposits, other deposits, $7.1 billion.")
        self.assertEqual(n["items"], {"CO": 1500.0, "CA": 8100.0, "LT": 2500.0, "OD": 7100.0})

    RECL = ("Because of a clarification, assets of some %s were reclassified. Based on these modifications in instructions, as of the week ending July 2, 2025, %s "
            "reclassified $49.6 billion commercial and industrial loans; $1.5 billion consumer loans, credit cards and other revolving plans; $11.3 billion "
            "consumer loans, all other consumer loans; $5.5 billion other assets including trading assets; and $0.4 billion other asset item(s) to all other loans "
            "and leases, loans to nondepository financial institutions, $41.7 billion and all other loans and leases, all loans not elsewhere classified, $%s "
            "billion. The residual (assets less liabilities) decreased $0.3 billion.")

    def test_reclassification_nets_out(self):
        who = "domestically chartered commercial banks"
        n = self.one(self.RECL % (who, who, "26.3"))
        self.assertEqual(n["items"], {"CI": -49600.0, "CO": -12800.0, "NF": 41700.0, "OT": 26300.0})

    def test_reclassification_that_does_not_square_is_not_used(self):
        who = "foreign-related institutions"
        n = self.one(self.RECL % (who, who, "66.3"))
        self.assertIsNone(n["items"])
        self.assertEqual(n["who"], "F")

    def test_unknown_item_is_not_guessed(self):
        n = self.one(DCB + "divested $7.0 billion in assets. The major asset items affected were the following: crypto tokens, -$7.0 billion.")
        self.assertIsNone(n["items"])

    def test_no_items(self):
        self.assertIsNone(self.one(DCB + "divested $17.0 billion in assets and liabilities to nonbank institutions.")["items"])

    def test_memoranda_are_not_counted_twice(self):
        n = self.one(DCB + "acquired $5.0 billion in assets. The major asset item affected was the following: commercial and industrial loans, $5.0 billion. The "
                     "major memoranda items affected were the following: loans with original amounts of $1,000,000 or less, commercial and industrial loans to "
                     "U.S. addressees, $1.7 billion.")
        self.assertEqual(n["items"], {"CI": 5000.0})

    def test_brackets_and_repeated_paragraph(self):
        t = DCB + "acquired $2.7 billion in assets. The major liability item affected was the following: borrowings, $2.7 billion (borrowings from others, $2.2 billion)."
        self.assertEqual(self.one(t)["items"], {"BO": 2700.0})
        self.assertEqual(len(B.parse_notes(page(("20171004", t), ("20171004", t.replace("assets.", "assets .")))) ), 1)

    def test_empty_page(self):
        with self.assertRaises(B.DeskError):
            B.parse_notes("<html>maintenance</html>")


def acquired(day, line, amount, who=DCB):
    return (day, who + "acquired $%s billion in assets. The major asset item affected was the following: %s, $%s billion." % (amount, line, amount))


class PublishedNotices(unittest.TestCase):
    """Astra B3: one notice can disappear while its date stays."""
    A, B_ = acquired("20261104", "commercial and industrial loans", "5.0"), acquired("20261104", "consumer loans", "0.9")
    NEW = acquired("20261202", "consumer loans", "3.0")

    def setUp(self):
        self.old = build(notes=page(self.A, self.B_))

    def amounts(self, d):
        return [n["items"] for n in d["notices"]["items"]]

    def test_one_of_two_notices_of_a_date_disappears(self):
        d = build(notes=page(self.A), old=self.old)
        self.assertEqual(self.amounts(d), [{"CI": 5000.0}, {"CO": 900.0}])
        self.assertEqual(d["notices"]["review"], [{"date": "2026-11-04", "lost": 1}])
        self.assertEqual(d["who"]["13"], self.old["who"]["13"])

    def test_a_new_notice_enters_even_with_another_under_review(self):
        d = build(notes=page(self.NEW, self.A), old=self.old)
        self.assertEqual(self.amounts(d), [{"CO": 3000.0}, {"CI": 5000.0}, {"CO": 900.0}])
        self.assertEqual(len(d["notices"]["review"]), 1)
        again = build(notes=page(self.NEW, self.A, self.B_), old=d)     # the page is well again
        self.assertEqual((len(again["notices"]["items"]), again["notices"]["review"]), (3, []))

    def test_corrected_amount_enters_alone_and_is_recorded(self):
        d = build(notes=page(self.A, acquired("20261104", "consumer loans", "1.1")), old=self.old)
        self.assertEqual(self.amounts(d), [{"CI": 5000.0}, {"CO": 1100.0}])
        self.assertEqual(d["notices"]["log"], [{"seen": "2026-12-26", "date": "2026-11-04", "old": {"CO": 900.0}, "new": {"CO": 1100.0}}])
        self.assertEqual(d["notices"]["review"], [])

    def test_notice_with_other_lines_or_unreadable_waits(self):
        for other in (acquired("20261104", "cash assets", "0.9"), ("20261104", DCB + "acquired $0.9 billion in assets.")):
            d = build(notes=page(self.A, other), old=self.old)
            self.assertEqual(self.amounts(d), [{"CI": 5000.0}, {"CO": 900.0}])
            self.assertEqual(len(d["notices"]["review"]), 1)

    def test_accepted_change_is_applied_and_recorded(self):
        d = build(notes=page(self.A), old=self.old, accept="withdrawn by the Fed")
        self.assertEqual(self.amounts(d), [{"CI": 5000.0}])
        self.assertEqual((d["notices"]["review"], d["notices"]["log"][0]["reason"]), ([], "withdrawn by the Fed"))
        self.assertEqual(build(notes=page(self.A), old=d)["notices"]["log"], d["notices"]["log"])

    def test_wording_only_changes_nothing(self):
        d = build(notes=page(self.A, (self.B_[0], self.B_[1].replace("acquired", "today acquired"))), old=self.old)
        self.assertEqual((d["notices"]["review"], d["notices"]["log"], d["momentum"]), ([], [], self.old["momentum"]))

    def test_same_text_that_can_no_longer_be_read_waits(self):
        old = copy.deepcopy(self.old)
        with mock.patch.object(B, "read_paragraph", lambda p: None):
            d = build(notes=page(self.A, self.B_), old=old)
        self.assertEqual(self.amounts(d), [{"CI": 5000.0}, {"CO": 900.0}])
        self.assertEqual(d["notices"]["review"], [{"date": "2026-11-04", "lost": 2}])

    def test_order_on_the_page_does_not_matter(self):
        d = build(notes=page(self.B_, self.A), old=self.old)
        self.assertEqual((d["notices"]["review"], d["notices"]["log"]), ([], []))

    def test_review_survives_a_page_that_does_not_answer(self):
        d = build(notes=None, old=build(notes=page(self.A), old=self.old))
        self.assertEqual(d["notices"]["review"], [{"date": "2026-11-04", "lost": 1}])


class Signs(unittest.TestCase):
    """Astra R11-01: the way of printing an amount must not change what it means."""
    AMOUNT = "-$5.4 billion"

    def setUp(self):
        self.old = build()

    def again(self, text):
        self.assertEqual(NOTE.count(self.AMOUNT), 1)
        return build(notes=NOTE.replace(self.AMOUNT, text), old=self.old)

    def test_every_way_of_writing_the_same_fall(self):
        for t in ("\u2212$5.4 billion", "\u2013$5.4 billion", "\u2014$5.4 billion", "\u2011$5.4 billion", "\u2010$5.4 billion", "\uff0d$5.4 billion", "&minus;$5.4 billion",
                  "&ndash;$5.4 billion", "- $5.4 billion", "\u2212\u00a0$5.4 billion", "$-5.4 billion", "$\u22125.4 billion", "minus $5.4 billion", "-$\u200b5.4 billion",
                  "-$5400 million", "-$5,400 million", "-$5.40 billion"):
            d = self.again(t)
            self.assertEqual((d["notices"]["items"][0]["items"], d["notices"]["review"], d["notices"]["log"]), ({"CO": -7200.0, "CA": 7300.0}, [], []), t)
            self.assertEqual((d["who"], d["momentum"]), (self.old["who"], self.old["momentum"]), t)
            self.assertEqual(B.parse_notes(NOTE.replace(self.AMOUNT, t))[0]["items"], {"CO": -7200.0, "CA": 7300.0}, t)   # also the first time it is seen

    def test_doubtful_sign_waits(self):
        for t in ("$5.4 billion", "($5.4 billion)", "~$5.4 billion", "--$5.4 billion", "+$5.4 billion", "-$5.4 trillion", "-$54 billion", "-\u20ac5.4 billion"):
            d = self.again(t)
            self.assertEqual((d["notices"]["items"][0]["items"], d["notices"]["review"]), ({"CO": -7200.0, "CA": 7300.0}, [{"date": "2026-11-18", "lost": 1}]), t)
            self.assertEqual(d["who"], self.old["who"], t)

    def test_doubtful_new_notice_is_not_discounted(self):
        for t in ("$5.4 billion", "~$5.4 billion", "($5.4 billion)"):
            self.assertIsNone(B.parse_notes(NOTE.replace(self.AMOUNT, t))[0]["items"], t)

    def test_notice_must_square_with_its_own_residual(self):
        self.assertIsNone(B.parse_notes(NOTE.replace("increased $0.6", "increased $3.6"))[0]["items"])
        self.assertIsNone(B.parse_notes(NOTE.replace("cash assets, $7.3", "cash assets, -$7.3"))[0]["items"])

    def test_same_amounts_read_with_another_sign_are_not_a_correction(self):
        a, b = {"date": "2026-11-18", "who": "US", "id": "1", "written": "5 1", "items": {"CO": -5.0}}, {"date": "2026-11-18", "who": "US", "id": "2", "written": "5 1", "items": {"CO": -4.0}}
        self.assertEqual(len(B.merge_notices([a], [b])[1]), 1)
        self.assertEqual(len(B.merge_notices([a], [{**b, "written": "4 1"}])[2]), 1)
        self.assertEqual(len(B.merge_notices([a], [{**b, "written": "4 1", "items": {"CO": 4.0}}])[1]), 1)

    def test_mark_sees_signs_and_decimals(self):
        self.assertNotEqual(B.mark("loans, -$5.4 billion"), B.mark("loans, $5.4 billion"))
        self.assertNotEqual(B.mark("loans, $5.4 billion"), B.mark("loans, $54 billion"))
        self.assertEqual(B.mark("loans, -$5.4 billion."), B.mark("loans , \u2212$5.4  billion ."))

    def test_notice_only_in_millions_is_seen(self):
        n = B.parse_notes(page(acquired("20261104", "consumer loans", "5.0"), ("20261111", DCB + "acquired $900 million in assets. The major asset item affected was the following: "
                                                                                "consumer loans, $900 million.")))
        self.assertEqual(n[0]["items"], {"CO": 900.0})

    def test_page_with_dates_in_another_format_is_not_used(self):
        odd = NOTE + page(acquired("20261202", "consumer loans", "3.0")).replace("</h3></center>", "</h3>")
        self.assertEqual(build(notes=odd, old=self.old, now=NOW + timedelta(days=1))["notices"], self.old["notices"])   # the reading date stays too


class EarlierFile(unittest.TestCase):
    """Astra R11-03: a file written by v1.0 or v1.1 is a valid earlier file."""

    def test_file_without_the_new_fields(self):
        two = NOTE + page(acquired("20261104", "consumer loans", "0.9"))
        for drop in (("id", "written"), ("written",)):
            old = build(notes=two)
            old.pop("calendar")
            for n in old["notices"]["items"]:
                for k in drop:
                    del n[k]
            if "id" in drop:
                del old["notices"]["review"], old["notices"]["log"]
            d = build(notes=two, old=old)
            self.assertEqual((d["notices"]["review"], d["notices"]["log"], d["momentum"]), ([], [], old["momentum"]))
            self.assertIn("id", d["notices"]["items"][0])
            self.assertEqual(len(build(notes=NOTE, old=old)["notices"]["review"]), 1)


class Jumps(unittest.TestCase):
    def test_jump_leaves_the_change_and_not_the_level(self):
        r = copy.deepcopy(W)
        i = WED.index("2026-11-18")
        for d in WED[i:]:
            r["CO"][d] -= 7200.0
            r["AO"][d] += 7200.0
        a = {m["id"]: m for m in build(r)["momentum"]}["CO"]
        b = {m["id"]: m for m in build(W, page(("20150225", DCB + "divested $1 billion in assets."))) ["momentum"]}["CO"]
        self.assertAlmostEqual(a["d13"], b["d13"])
        self.assertAlmostEqual(a["level"], b["level"] - 7200)
        self.assertEqual((a["j1"], a["j4"], a["j13"]), (0, -7200.0, -7200.0))

    def test_detail_reaches_the_line_and_its_total(self):
        n = page(("20261118", DCB + "acquired $9 billion in assets. The major asset items affected were the following: real estate loans, residential real estate loans, "
                  "closed-end residential loans, $1.0 billion; real estate loans, commercial real estate loans, secured by multifamily properties, $2.0 billion; Treasury "
                  "and agency securities, non-MBS, $3.0 billion; and other securities, non-MBS, $4.0 billion."))
        ln = B.lines(W, WED, B.parse_notes(n))
        self.assertEqual([ln[k].jump.get("2026-11-18") for k in ("CRE", "RE", "TS", "SEC", "LL", "CR", "HF", "CI")], [2000, 3000, 3000, 7000, 3000, 10000, 3000, None])

    def test_same_percentile_in_every_table(self):
        g = {x["key"]: x for x in D["funding"]["gauges"]}
        for x in D["groups"][:2]:
            self.assertAlmostEqual(100 - g["DE" + x["key"]]["pct3y"], x["cols"]["DE"]["pct4"])

    def test_window_edges(self):
        ln = B.Line(WED, [0.0] * len(WED), {WED[-5]: 10.0, WED[-4]: 5.0})
        self.assertEqual((ln.jumped(3), ln.jumped(4), ln.jumped(5)), (0, 5.0, 15.0))
        self.assertEqual((ln.change(3), ln.change(4), ln.change(5)), (0, -5.0, -15.0))

    def test_large_and_small_are_not_corrected(self):
        n = page(("20261202", DCB + "acquired $9 billion in assets. The major liability item affected was the following: deposits, other deposits, $9.0 billion."))
        ln = B.lines(W, WED, B.parse_notes(n))
        self.assertEqual((ln["DEL"].jump, ln["DES"].jump, ln["DE"].jump), ({}, {}, {"2026-12-02": 9000.0}))
        self.assertEqual(build(W, n)["funding"]["notices"], ["2026-12-02"])
        self.assertEqual(D["funding"]["notices"], [])

    def test_foreign_notice_goes_to_the_foreign_group(self):
        n = page(("20261202", "Foreign-related institutions acquired $9 billion in assets. The major liability item affected was the following: net due to related "
                  "foreign offices, $9.0 billion."))
        ln = B.lines(W, WED, B.parse_notes(n))
        self.assertEqual((ln["NDF"].jump, ln["ND"].jump, ln["NDL"].jump), ({"2026-12-02": 9000.0}, {"2026-12-02": 9000.0}, {}))


class Rules(unittest.TestCase):
    def test_credit(self):
        for g, p, s in ((-0.01, 90, "SHRINKING"), (0.1, 19.9, "SLOW"), (0.1, 20, "NORMAL"), (0.1, 80, "NORMAL"), (0.1, 80.1, "FAST"), (None, 5, "INCOMPLETE")):
            self.assertEqual(B.credit_state(g, p), s)

    def test_funding(self):
        N, U_, E = "NORMAL", "UNUSUAL", "EXTREME"
        f = lambda a, b, c, d: B.funding_state([("L", a), ("L", b), ("S", c), ("S", d)])
        self.assertEqual(f(N, N, N, N), "NORMAL")
        self.assertEqual(f(N, E, N, N), "WATCH")
        self.assertEqual(f(U_, N, N, E), "PRESSURE")
        self.assertEqual(f(N, N, U_, E), "FUNDING STRESS")
        self.assertEqual(f(N, N, E, E), "SEVERE STRESS")
        self.assertEqual(f(N, N, "NO DATA", E), "INCOMPLETE")

    def test_bridge(self):
        for d, p, s in ((5, 80, "DOLLARS IN"), (5, 79, "LITTLE CHANGED"), (-5, 20, "DOLLARS OUT"), (-5, 21, "LITTLE CHANGED"), (5, 10, "LITTLE CHANGED"), (None, 1, "INCOMPLETE")):
            self.assertEqual(B.bridge_state(d, p), s)

    def test_run_on_small_banks(self):
        r = shift(shift(W, "DE", "S", -200_000.0), "BO", "S", 200_000.0)
        d = build(r)
        self.assertEqual(d["funding"]["state"], "SEVERE STRESS")
        self.assertEqual([g["state"] for g in d["funding"]["gauges"]], ["NORMAL", "NORMAL", "EXTREME", "EXTREME"])

    def test_rare_but_small_does_not_count(self):
        r = shift(W, "BO", "S", 15_000.0)                             # about 0.35 % of deposits: rare here, below the anchor
        g = build(r)["funding"]["gauges"][3]
        self.assertGreaterEqual(g["pct3y"], 99)
        self.assertLess(g["value"], B.ANCHOR)
        self.assertEqual(g["state"], "NORMAL")

    def test_bridge_in_and_out(self):
        self.assertEqual(build(shift(W, "ND", "F", 90_000.0))["bridge"], "DOLLARS IN")
        self.assertEqual(build(shift(W, "ND", "F", -90_000.0))["bridge"], "DOLLARS OUT")

    def test_short_history_has_no_percentile(self):
        ln = B.Line(WED[:60], [float(i) for i in range(1, 61)], {})
        self.assertIsNone(B.rank(lambda j: ln.growth(13, j), 59))

    def test_percentile_leaves_out_the_present(self):
        self.assertEqual(B.rank(lambda j: float(j == 200), 200), 100.0)
        self.assertEqual(B.rank(lambda j: 1.0, 200), 50.0)


class Arithmetic(unittest.TestCase):
    def test_destination_adds_up(self):
        for n in ("4", "13", "52"):
            w = D["who"][n]
            self.assertAlmostEqual(sum(x["change"] for x in w["rows"]) + w["rest"], w["total"], places=4)
            self.assertAlmostEqual(w["total"] + w["securities"], w["credit"], places=4)
            self.assertAlmostEqual(sum(x["change"] for x in w["rows"][:3]), w["hf"], places=4)

    def test_impulse(self):
        c = B.lines(W, WED, B.parse_notes(NOTE))["CR"]
        i = len(WED) - 1
        want = 100 * (c.change(13) - c.change(13, i - 13)) / 7_500_000
        self.assertAlmostEqual(D["impulse"]["value"], want, places=3)

    def test_no_impulse_with_an_old_gdp(self):
        """Astra M4: only the impulse stops; the states do not need GDP."""
        r = {**W, "GDP": {d: v for d, v in W["GDP"].items() if d <= "2023-01-01"}}
        d = build(r)
        self.assertIsNone(d["impulse"]["value"])
        self.assertEqual((d["credit"], d["funding"]["state"], d["bridge"]), (D["credit"], D["funding"]["state"], D["bridge"]))
        self.assertEqual(d["growth"]["impulse"][WED.index("2023-06-07")], D["growth"]["impulse"][WED.index("2023-06-07")])

    def test_growth_points_have_a_base(self):
        for n in (4, 13, 52):
            self.assertEqual(D["who"][str(n)]["base"], W["LL"][WED[-1 - n]])

    def test_scenario_d_has_the_loans_to_nonbank_financials(self):
        self.assertAlmostEqual(D["groups"][2]["cols"]["NF"]["d4"], W["NFF"][WED[-1]] - W["NFF"][WED[-5]])

    def test_net_balance_has_no_percent(self):
        m = {x["id"]: x for x in D["momentum"]}["ND"]
        self.assertIsNone(m["g13"])
        self.assertIsNotNone(m["pct13"])

    def test_vote(self):
        self.assertEqual((D["vote"], D["schema"]), (0, "us-bank-desk-v1"))


class Calendar(unittest.TestCase):
    def test_holiday_goes_to_thursday(self):
        self.assertEqual(B.rule_release(date(2026, 6, 10)), date(2026, 6, 18))
        self.assertEqual(B.rule_release(date(2026, 12, 9)), date(2026, 12, 18))

    def test_official_date_wins(self):
        rel = B.releases(date(2026, 12, 9), date(2026, 12, 26), lambda u: CAL)
        self.assertEqual(rel[:2], [(date(2026, 12, 16), date(2026, 12, 28), True), (date(2026, 12, 23), date(2026, 12, 31), True)])

    def test_without_calendar(self):
        def dead(u):
            raise B.DeskError("no answer")
        rel = B.releases(date(2026, 12, 9), date(2026, 12, 26), dead)
        self.assertEqual(rel[0], (date(2026, 12, 16), date(2026, 12, 24), False))

    def test_calendar_down_uses_the_last_one(self):
        """Astra R11-02."""
        def dead(u):
            raise B.DeskError("no answer")
        for f in (dead, lambda u: "<html>maintenance</html>"):
            d = B.build(copy.deepcopy(W), NOTE, NOW, D, cal_fetcher=f)
            self.assertEqual((d["next_release"], d["calendar"], d["status"]), (D["next_release"], D["calendar"], D["status"]))
            early = {k: ({**x, "2026-12-16": x[WED[-1]]} if k != "GDP" else x) for k, x in W.items()}
            with self.assertRaises(B.DeskError) as e:
                B.build(early, NOTE, NOW, D, cal_fetcher=f)
            self.assertIn("not released until 2026-12-28", str(e.exception))

    def test_calendar_alone_does_not_rewrite_the_file(self):
        self.assertEqual(B.substance({**D, "calendar": []}), B.substance(D))

    def test_freshness(self):
        day = date(2026, 12, 28)
        at = lambda *a: datetime(*a, tzinfo=timezone.utc)
        self.assertEqual(B.freshness(day, at(2026, 12, 28, 21, 0))[0], "FRESH")
        self.assertEqual(B.freshness(day, at(2026, 12, 28, 22, 0))[0], "DUE")
        self.assertEqual(B.freshness(day, at(2026, 12, 30, 6, 0))[0], "LATE")


class Protections(unittest.TestCase):
    def fails(self, text, r=None, **k):
        with self.assertRaises(B.DeskError) as e:
            build(r, **k)
        self.assertIn(text, str(e.exception))

    def test_line_that_does_not_close(self):
        r = copy.deepcopy(W)
        r["BOS"][WED[300]] += 5
        self.fails("disagree", r)

    def test_series_of_another_week(self):
        r = copy.deepcopy(W)
        del r["CI"][WED[-1]]
        self.fails("do not share", r)

    def test_missing_wednesday(self):
        for ks in (["CI"], list(B.S)):
            r = copy.deepcopy(W)
            for k in ks:
                del r[k][WED[400]]
            self.fails("missing Wednesday", r)

    def test_impossible_dates(self):
        for d in ("2026-12-10", "2026-12-23"):
            r = copy.deepcopy(W)
            r["CI"][d] = 1.0
            self.fails("impossible date", r)

    def test_first_file_must_start_at_the_start(self):
        """Astra M2."""
        self.fails("does not start on 2015-01-07", {k: ({d: v for d, v in x.items() if d != WED[0]} if k != "GDP" else x) for k, x in W.items()})

    def test_nothing_before_its_official_release(self):
        """Astra M3."""
        at = lambda *a: datetime(*a, tzinfo=timezone.utc)
        self.fails("not released", now=at(2026, 12, 17, 17, 0))
        self.fails("not released", now=at(2026, 12, 18, 21, 14))
        self.assertEqual(build(now=at(2026, 12, 18, 21, 15))["as_of"], "2026-12-09")

    def test_older_source(self):
        r = {k: {d: v for d, v in x.items() if d != WED[-1]} for k, x in W.items()}
        self.fails("source is older", r, old=D)

    def test_lost_values(self):
        r = {k: ({d: v for d, v in x.items() if d != WED[0]} if k != "GDP" else x) for k, x in W.items()}
        self.fails("disappeared", r, old=D)
        d = build(r, old=D, accept="withdrawn by the Fed")
        self.assertEqual(len(d["accepted_losses"]), len(B.S))

    def test_lost_gdp(self):
        r = copy.deepcopy(W)
        del r["GDP"]["2020-01-01"]
        self.fails("disappeared", r, old=D)

    def test_revision_is_recorded(self):
        r = copy.deepcopy(W)
        for k in ("DE", "DES", "OD", "LI", "TA"):
            r[k][WED[-3]] += 400.0
        d = build(r, old=D)
        self.assertEqual((d["revision_log"][0]["n"], d["revision_log"][0]["weeks"]), (5, 1))
        self.assertEqual(build(r, old=d)["revision_log"], d["revision_log"])

    def test_notices_page_down_keeps_the_last_copy(self):
        later = NOW + timedelta(days=3)
        for bad in (None, "<html>maintenance</html>"):
            d = build(notes=bad, now=later, old=D)
            self.assertEqual(d["notices"], D["notices"])
            self.assertEqual(d["momentum"], D["momentum"])
        self.fails("no earlier copy", notes=None)

    def test_notices_page_with_fewer_weeks_is_not_used(self):
        two = NOTE + page(("20240508", DCB + "divested $1 billion in assets."))
        old = build(notes=two)
        self.assertEqual(len(build(notes=NOTE, old=old)["notices"]["items"]), 2)

    def test_old_notice_keeps_its_amounts_without_text(self):
        d = build(notes=NOTE + page(("20160622", DCB + "acquired $10.5 billion in loans (consumer loans, credit cards and related plans) of nonbank institutions.")))
        self.assertEqual((d["notices"]["items"][1]["text"], d["notices"]["items"][1]["items"]), ("", {"CO": 10500.0}))
        self.assertNotEqual(d["notices"]["items"][0]["text"], "")

    def test_file_is_untouched_when_it_fails(self):
        with tempfile.TemporaryDirectory() as t:
            f = os.path.join(t, "x.json")
            run = lambda r: mock.patch.object(B, "load", lambda c: copy.deepcopy(r))
            quiet = mock.patch("sys.stdout"), mock.patch("sys.stderr")
            with quiet[0], quiet[1], mock.patch.object(B, "fetch_notes", lambda p: NOTE), mock.patch.object(B.U, "curl", lambda *a: CAL):
                with run(W):
                    self.assertEqual(B.main(["--out", f, "--now", NOW.isoformat()]), 0)
                first = open(f, encoding="utf-8").read()
                with run(W):                                         # nothing new: not even the time changes
                    self.assertEqual(B.main(["--out", f, "--now", (NOW + timedelta(hours=2)).isoformat()]), 0)
                self.assertEqual(open(f, encoding="utf-8").read(), first)
                bad = copy.deepcopy(W)
                bad["CI"][WED[5]] += 99
                with run(bad):
                    self.assertEqual(B.main(["--out", f, "--now", NOW.isoformat()]), 1)
                self.assertEqual(open(f, encoding="utf-8").read(), first)
            self.assertEqual(json.loads(first)["as_of"], WED[-1])


class Round3(unittest.TestCase):
    """Astra R12: a notice must square with its direction, a short calendar loses nothing, and one notice is never counted twice."""
    BOTH = (DCB + "divested $6.8 billion in assets and liabilities to nonbank institutions. The major asset items affected were the following: commercial and industrial loans, "
            "-$6.4 billion; and consumer loans, -$0.6 billion. The major liability item affected was the following: borrowings, -$%s billion.%s")
    PART = staticmethod(lambda u: "<p>Friday December 18, 2026</p>")

    @staticmethod
    def dead(u):
        raise B.DeskError("no answer")

    def read(self, text):
        return B.parse_notes(page(("20261104", text)))[0]["items"]

    def test_two_sides_get_no_margin_by_size(self):
        good = {"CI": -6400.0, "CO": -600.0, "BO": -6800.0}
        self.assertEqual(self.read(self.BOTH % ("6.8", "")), good)
        for x in ("0.8", "6.0", "7.6", "13.8"):
            self.assertIsNone(self.read(self.BOTH % (x, "")), x)
        old = build(notes=page(("20261104", self.BOTH % ("6.8", ""))))
        d = build(notes=page(("20261104", self.BOTH % ("0.8", ""))), old=old)
        self.assertEqual((d["notices"]["items"][0]["items"], d["notices"]["review"], d["notices"]["log"]), (good, [{"date": "2026-11-04", "lost": 1}], []))
        self.assertEqual((d["who"], d["momentum"]), (old["who"], old["momentum"]))

    def test_direction_of_the_residual_counts(self):
        end = " The residual (assets less liabilities) %s $%s billion."
        self.assertIsNotNone(self.read(self.BOTH % ("3.0", end % ("decreased", "4.0"))))
        self.assertIsNone(self.read(self.BOTH % ("3.0", end % ("increased", "4.0"))))
        self.assertIsNone(self.read(self.BOTH % ("11.0", end % ("decreased", "4.0"))))      # same size on the other side: 8 billion away
        self.assertIsNotNone(self.read(self.BOTH % ("6.8", end % ("increased", "0.2"))))    # as small as the rounding

    def test_the_one_slip_of_the_fed_is_read_and_no_other(self):
        t = (DCB + "divested $5.2 billion in assets to nonbank institutions in the week ending September 30, 2026. The major asset items affected were the following: consumer "
             "loans, other consumer loans, automobile loans, -$5.2 billion; allowance for credit losses on loans and leases, -$0.9 billion; and cash assets, $5.2 billion. "
             "The residual (assets less liabilities) %s $0.9 billion.")
        self.assertEqual(len(B.SLIPS), 1)
        self.assertEqual(self.read(t % "decreased"), {"CO": -5200.0, "CA": 5200.0})
        self.assertEqual(self.read(t % "increased"), {"CO": -5200.0, "CA": 5200.0})          # if the Fed corrects it
        self.assertIsNone(self.read((t % "decreased").replace("5.2", "5.3")))

    def test_one_side_needs_the_direction_of_the_operation(self):
        self.assertEqual(self.read(DCB + "acquired $5.0 billion in assets. The major asset item affected was the following: consumer loans, $5.0 billion."), {"CO": 5000.0})
        self.assertIsNone(self.read(DCB + "acquired $5.0 billion in assets. The major asset item affected was the following: consumer loans, -$5.0 billion."))

    def test_short_calendar_loses_no_known_date(self):
        for f in (self.PART, lambda u: "<p>Friday January 8, 2027</p>"):
            d = build_cal(f, D)
            self.assertEqual((d["next_release"], d["status"]), (D["next_release"], D["status"]))
            self.assertTrue(set(D["calendar"]) <= set(d["calendar"]))

    def test_file_from_before_the_calendar_keeps_its_next_release(self):
        old = {k: v for k, v in D.items() if k != "calendar"}
        for f in (self.PART, self.dead):
            self.assertEqual(build_cal(f, old)["next_release"], D["next_release"])
        guess = {**old, "next_release": {**D["next_release"], "official": False}}
        self.assertFalse(build_cal(self.dead, guess)["next_release"]["official"])             # an estimate never becomes official

    def test_no_week_enters_before_its_release_with_a_short_calendar(self):
        early = {k: ({**x, "2026-12-16": x[WED[-1]]} if k != "GDP" else x) for k, x in W.items()}
        for old in (D, {k: v for k, v in D.items() if k != "calendar"}):
            for f in (self.PART, self.dead):
                with self.assertRaises(B.DeskError) as e:
                    build_cal(f, old, early)
                self.assertIn("not released until 2026-12-28", str(e.exception))

    def test_new_official_date_replaces_the_known_one(self):
        d = build_cal(lambda u: "<p>Tuesday December 29, 2026</p>", D)
        self.assertEqual((d["next_release"]["week"], d["next_release"]["at"][:10], d["next_release"]["official"]), ("2026-12-16", "2026-12-29", True))
        self.assertNotIn("2026-12-28", d["calendar"])

    def test_old_release_days_are_dropped(self):
        self.assertEqual(B.official_days(date(2027, 2, 1), ["2026-12-28", "2027-01-15"], self.dead), [date(2027, 1, 15)])

    def test_each_release_day_belongs_to_one_week(self):
        for d, w in (("2026-12-18", "2026-12-09"), ("2026-12-24", "2026-12-16"), ("2026-12-28", "2026-12-16"), ("2026-12-30", "2026-12-16"), ("2026-12-31", "2026-12-23")):
            self.assertEqual(B.release_week(date.fromisoformat(d)).isoformat(), w)

    def test_same_notice_written_twice_waits(self):
        old, one = build(), NOTE[NOTE.index("<p>"):NOTE.index("</p>") + 4]
        for a, b in (("divested $7.2", "divested $7.3"), ("divested", "sold and divested")):
            self.assertEqual(one.count(a), 1)
            two = NOTE.replace(one, one + one.replace(a, b))
            d = build(notes=two, old=old)
            self.assertEqual((d["who"], d["notices"]["review"]), (old["who"], [{"date": "2026-11-18", "lost": 1}]))
            first = build(notes=two)                                                          # never seen: neither is used, and the page says so
            self.assertEqual([n["items"] for n in first["notices"]["items"]], [None, None])
            both = build(notes=two, old=d, accept="two operations")                            # somebody confirms them
            self.assertEqual([n["items"] for n in both["notices"]["items"]], [{"CO": -7200.0, "CA": 7300.0}] * 2)
            again = build(notes=two, old=both)
            self.assertEqual((again["who"], again["notices"]["review"]), (both["who"], []))

    def test_other_lines_or_signs_on_the_same_date_are_two_operations(self):
        p = page(acquired("20261104", "consumer loans", "5.0"), acquired("20261104", "cash assets", "5.0"))
        self.assertEqual([n["items"] for n in build(notes=p)["notices"]["items"]], [{"CO": 5000.0}, {"CA": 5000.0}])
        sold = ("20261104", DCB + "divested $5.0 billion in assets. The major asset item affected was the following: consumer loans, $5.0 billion.")
        p = page(acquired("20261104", "consumer loans", "5.0"), sold)
        self.assertEqual([n["items"] for n in build(notes=p)["notices"]["items"]], [{"CO": 5000.0}, {"CO": -5000.0}])


class ReplaySafety(unittest.TestCase):
    one = NOTE[NOTE.index("<p>"):NOTE.index("</p>") + 4]
    twins = NOTE.replace(one, one + one.replace("divested $7.2", "divested $7.3"))

    def test_twins_stop_replay_even_without_a_baseline(self):
        for old in (None, D):
            with self.assertRaisesRegex(B.DeskError, "ambiguous notices"):
                B.replay(W, self.twins, old)

    def test_explicitly_reviewed_pair_is_allowed(self):
        approved = build(notes=self.twins, old=D, accept="two separate operations")
        self.assertIn("wednesday,credit", B.replay(W, self.twins, approved))

    def test_exact_duplicate_counted_once(self):
        self.assertEqual(B.replay(W, NOTE, D), B.replay(W, NOTE.replace(self.one, self.one * 2), D))

    def test_pending_review_and_missing_page_stop_replay(self):
        pending = build(notes=self.twins, old=D)
        for page_text, old in [(NOTE, pending), (None, D), (NOTE, build(notes=self.twins, old=D, accept="verified"))]:
            with self.assertRaises(B.DeskError):
                B.replay(W, page_text, old)

    def test_rejected_replay_preserves_previous_csv(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(B, "load", return_value=W), mock.patch.object(B, "fetch_notes", return_value=self.twins), mock.patch("sys.stderr"):
            out = os.path.join(folder, "published.json")
            path = os.path.join(folder, "history.csv")
            with open(path, "w") as f:
                f.write("original")
            self.assertEqual(B.main(["--out", out, "--replay", path]), 1)
            with open(path) as f:
                self.assertEqual(f.read(), "original")

    def test_replay_writes_csv_but_never_overwrites_json(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(B, "load", return_value=W), mock.patch.object(B, "fetch_notes", return_value=NOTE), mock.patch("sys.stderr"):
            out = os.path.join(folder, "published.json")
            path = os.path.join(folder, "history.csv")
            with open(out, "w") as f:
                json.dump(D, f)
            self.assertEqual(B.main(["--out", out, "--replay", path]), 0)
            with open(path) as f:
                self.assertEqual(f.read(), B.replay(W, NOTE, D))
            self.assertEqual(B.main(["--out", out, "--replay", out]), 1)
            with open(out) as f:
                self.assertEqual(json.load(f), D)

    def test_no_estimated_first_build(self):
        for cal in ("", CAL[:CAL.index("<td>Monday")], CAL[CAL.index("<td>Monday"):]):
            with self.assertRaisesRegex(B.DeskError, "first build requires official"):
                build_cal(lambda u: cal, None)


def build_cal(fetcher, old, r=None):
    return B.build(copy.deepcopy(r or W), NOTE, NOW, old, cal_fetcher=fetcher)


if __name__ == "__main__":
    unittest.main()
