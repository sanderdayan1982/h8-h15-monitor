"""Tests of the USD Liquidity Desk engine. Synthetic data, no network."""
import copy
import os
import sys
import unittest
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import usd_desk as U  # noqa: E402

NOW = datetime(2026, 12, 26, 17, 0, tzinfo=timezone.utc)
CAL = "<td>Monday December 28, 2026</td><td>Thursday December 31, 2026</td><td>Thursday January 7, 2027</td>"


def world():
    """A small Fed that closes: reserves are what is left."""
    wed = [date(2026, 12, 16) - timedelta(7 * i) for i in range(200)][::-1]
    r = {s: {} for s in U.S}
    for i, w in enumerate(wed):
        d, k = w.isoformat(), i % 7
        r["TREAST"][d], r["WSHOMCB"][d] = 4_000_000 + 900 * i, 2_000_000 - 700 * i
        r["WLCFLPCL"][d] = r["WLCFLL"][d] = 5_000 + 10 * k
        r["WORAL"][d], r["SWPT"][d] = 1, 100 + k
        r["WALCL"][d] = r["TREAST"][d] + r["WSHOMCB"][d] + r["WLCFLL"][d] + 1 + r["SWPT"][d] + 300_000
        r["WSHOFADSL"][d], r["WUPSHO"][d], r["WUDSHO"][d] = 2_000, 200_000, -20_000
        r["WSHOSHO"][d] = r["TREAST"][d] + r["WSHOMCB"][d] + 2_000
        r["WSRLL"][d] = r["WSHOSHO"][d] + 180_000 + r["WORAL"][d] + r["WLCFLL"][d]
        r["WLFN"][d], r["WLRRAOL"][d], r["WLRRAFOIAL"][d] = 2_300_000 + 300 * i, 9_000 + 100 * k, 330_000
        r["WLRRAL"][d] = r["WLRRAOL"][d] + r["WLRRAFOIAL"][d]
        r["WDTGAL"][d], r["WLODL"][d] = 800_000 + 20_000 * (k - 3), 200_000
        r["WCTCL"][d] = 45_000
        other = 5_000
        r["WLTLECL"][d] = r["WALCL"][d] - 45_000
        r["WLDLCL"][d] = r["WLTLECL"][d] - r["WLFN"][d] - r["WLRRAL"][d] - other
        r["WRBWFRBL"][d] = r["WLDLCL"][d] - r["WDTGAL"][d] - r["WLODL"][d] - 10_000
        r["WLODLL"][d], r["WDFOL"][d] = r["WRBWFRBL"][d], 10_000
        r["WRESBAL"][d], r["WTREGEN"][d] = r["WRBWFRBL"][d] + 50_000, r["WDTGAL"][d] - 70_000
        r["WMTSECL1"][d] = 2_600_000 - 200 * i
        r["TLAACBW027SBOG"][d], r["DPSACBW027SBOG"][d] = 26_000_000, 20_000_000
    del r["TLAACBW027SBOG"]["2026-12-16"], r["DPSACBW027SBOG"]["2026-12-16"]
    for y in range(2023, 2027):
        for m in (1, 4, 7, 10):
            if (y, m) <= (2026, 7):
                r["GDP"][date(y, m, 1).isoformat()] = 30_000_000
    d, i = date(2023, 6, 1), 0
    while d <= date(2026, 12, 23):
        if U.is_bd(d):
            s = d.isoformat()
            r["SOFR"][s], r["SOFR99"][s], r["SOFR1"][s], r["EFFR"][s] = 4.10 + i % 5 / 100, 4.20, 4.0, 4.08
            r["SOFRVOL"][s], r["RRPONTTLD"][s], r["RPONTTLD"][s] = 3_000_000, 900, i % 3
            i += 1
        d += timedelta(1)
    d = date(2023, 6, 1)
    while d <= date(2026, 12, 28):
        r["IORB"][d.isoformat()], r["DFEDTARU"][d.isoformat()] = 4.15, 4.25
        d += timedelta(1)
    return r


W = world()


def build(r=None, now=NOW, old=None, cal=CAL):
    return U.build(r or copy.deepcopy(W), now, old, lambda url: cal)


class Balance(unittest.TestCase):
    def test_bars_add_up_to_reserves(self):
        for n in ("1", "4", "13"):
            a = build()["attribution"][n]
            self.assertAlmostEqual(sum(x["effect"] for x in a["rows"]), a["reserves"], places=3)

    def test_sign_of_each_liability(self):
        a, b = W, copy.deepcopy(W)
        d = "2026-12-16"
        b["WDTGAL"][d] += 1000
        b["WRBWFRBL"][d] -= 1000
        self.assertEqual(U.signed_parts(b, d)["tga"] - U.signed_parts(a, d)["tga"], -1000)
        self.assertAlmostEqual(sum(U.signed_parts(b, d).values()), b["WRBWFRBL"][d])

    def test_net_liquidity_uses_wednesday_tga(self):
        doc = build()
        d = doc["as_of"]
        self.assertEqual(doc["weekly"]["cols"]["NETLIQ"][-1], W["WALCL"][d] - W["WDTGAL"][d] - W["WLRRAOL"][d])

    def test_real_week_of_16_december(self):
        # Published values, H.4.1 of 10 and 17 December 2026: the old panel showed +0.25 %
        a, b = 6743107 - 823025 - 281, 6749679 - 924399 - 9871
        self.assertEqual((a, b), (5919801, 5815409))
        self.assertAlmostEqual(100 * (b / a - 1), -1.763, places=3)

    def test_not_written_if_it_does_not_close(self):
        r = copy.deepcopy(W)
        r["WALCL"]["2026-12-16"] += 50
        with self.assertRaises(U.DeskError):
            build(r)

    def test_not_written_if_a_wednesday_is_missing(self):
        r = copy.deepcopy(W)
        for s in U.S:
            r[s].pop("2026-11-25", None)
        with self.assertRaises(U.DeskError):
            build(r)

    def test_not_written_if_one_series_is_behind(self):
        r = copy.deepcopy(W)
        r["WDTGAL"].pop("2026-12-16")
        with self.assertRaises(U.DeskError):
            build(r)

    def test_not_written_if_source_goes_back(self):
        with self.assertRaises(U.DeskError):
            build(old={"as_of": "2026-12-23"})

    def test_adequacy_uses_common_wednesday(self):
        a = build()["adequacy"]["assets"]
        self.assertEqual(a["as_of"], "2026-12-09")
        self.assertAlmostEqual(a["value"], 100 * W["WRBWFRBL"]["2026-12-09"] / 26_000_000)
        self.assertIsNone(a["col"][-1])

    def test_no_direction_anywhere(self):
        txt = str(build()).upper()
        for w in ("RISK-ON", "RISK-OFF", "BULLISH", "BEARISH"):
            self.assertNotIn(w, txt)
        self.assertEqual(build()["vote"], 0)


class Stress(unittest.TestCase):
    base = [float(i % 10) for i in range(800)]

    def test_one_odd_day_does_not_count(self):
        self.assertEqual(U.gauge_state("D", self.base + [0.0, 0.0, 99.0], (">", 0))[2], "NORMAL")
        self.assertEqual(U.gauge_state("D", self.base + [0.0, 99.0, 99.0], (">", 0))[2], "EXTREME")

    def test_anchor(self):
        low = [v - 50 for v in self.base]
        v, p, s = U.gauge_state("D", low + [-1.0] * 3, (">", 0))
        self.assertEqual((p, s), (100.0, "NORMAL"))

    def test_window_excludes_judged_sessions(self):
        _, p, _ = U.gauge_state("W", [1.0] * 60 + [2.0], (">=", 0))
        self.assertEqual(p, 100.0)

    def test_short_history(self):
        self.assertEqual(U.gauge_state("D", [1.0] * 100, (">", 0))[2], "NO DATA")

    def test_state_table(self):
        P, F = "price", "facility"
        n = lambda *hot: U.stress_state([(P, hot[i] if i < 3 else "NORMAL") for i in range(3)] + [(F, x) for x in hot[3:]])
        N, UU, E, X = "NORMAL", "UNUSUAL", "EXTREME", "NO DATA"
        self.assertEqual(n(N, N, N, N, N, N), "NORMAL")
        self.assertEqual(n(N, N, N, N, E, N), "WATCH")
        self.assertEqual(n(E, E, E, N, N, N), "TIGHTENING")
        self.assertEqual(n(UU, N, N, UU, N, N), "FUNDING STRESS")
        self.assertEqual(n(E, N, N, UU, N, N), "FUNDING STRESS")
        self.assertEqual(n(E, N, N, E, N, N), "SEVERE STRESS")
        self.assertEqual(n(X, X, N, N, N, N), "INCOMPLETE")
        self.assertEqual(n(X, N, N, N, N, N), "NORMAL")

    def test_old_rates_give_incomplete_not_normal(self):
        doc = build(now=datetime(2027, 1, 20, 17, tzinfo=timezone.utc))
        self.assertEqual(doc["stress"]["state"], "INCOMPLETE")

    def test_history_does_not_look_ahead(self):
        r = copy.deepcopy(W)
        gs = U.gauge_series(r)
        a = U.stress_at(gs, r["WRBWFRBL"], "2026-10-01")
        for s in ("SOFR", "SOFR99", "EFFR", "RPONTTLD"):
            for d in r[s]:
                if d > "2026-10-01":
                    r[s][d] *= 50
        self.assertEqual(a, U.stress_at(U.gauge_series(r), r["WRBWFRBL"], "2026-10-01"))


def without(r, ids, first, last="9999"):
    for s in ids:
        for d in [x for x in r[s] if first <= x <= last]:
            del r[s][d]
    return r


class AuditAstra(unittest.TestCase):
    """One test for each fault reproduced in the independent audit of 26 December 2026."""

    def test_b1_old_policy_rates_give_no_reading(self):
        r = without(copy.deepcopy(W), ("IORB", "DFEDTARU"), "2026-12-01")
        s = build(r)["stress"]
        self.assertEqual(s["state"], "INCOMPLETE")
        self.assertEqual({g["why"] for g in s["gauges"] if g["family"] == "price"}, {"late data"})

    def test_b1_one_old_reference_only_removes_its_gauge(self):
        s = build(without(copy.deepcopy(W), ("DFEDTARU",), "2026-12-01"))["stress"]
        self.assertEqual((s["state"], s["as_of"]), ("NORMAL", "2026-12-23"))
        self.assertEqual([g["key"] for g in s["gauges"] if g["state"] == "NO DATA"], ["tail"])

    def test_b2_two_of_three_needs_consecutive_sessions(self):
        r = copy.deepcopy(W)
        r["SOFR"]["2026-12-17"] = r["SOFR"]["2026-12-23"] = 4.85
        without(r, ("SOFR",), "2026-12-18", "2026-12-22")
        g = build(r)["stress"]["gauges"][0]
        self.assertEqual((g["key"], g["state"]), ("sofr_iorb", "NO DATA"))
        self.assertIn("2026-12-18", g["why"])

    def test_b2_two_high_consecutive_sessions_still_count(self):
        r = copy.deepcopy(W)
        r["SOFR"]["2026-12-22"] = r["SOFR"]["2026-12-23"] = 4.85
        self.assertEqual(build(r)["stress"]["gauges"][0]["state"], "EXTREME")

    def test_b2_market_holidays_are_not_gaps(self):
        have = {"2026-04-01", "2026-04-02", "2026-04-06"}   # Good Friday, 3 April 2026
        self.assertIsNone(U.gap(date(2026, 4, 1), date(2026, 4, 6), have))
        self.assertEqual(U.gap(date(2026, 4, 1), date(2026, 4, 7), have), date(2026, 4, 7))

    def test_b4_an_altered_line_is_caught(self):
        for s in ("WRBWFRBL", "WDTGAL", "WLODL", "WLRRAOL", "TREAST", "WSHOMCB", "WLCFLL", "WORAL", "WALCL", "WLDLCL"):
            r = copy.deepcopy(W)
            r[s]["2026-12-16"] -= 100_000
            with self.assertRaises(U.DeskError, msg=s):
                build(r)

    def test_b5_names(self):
        self.assertEqual(U.S["WLRRAOL"][0], "Reverse repos, others")
        self.assertEqual(U.S["RRPONTTLD"][0], "ON RRP facility")

    def test_b6_operations_come_out_the_same_day(self):
        due = lambda f, d: U.freshness(f, d, NOW, [])[1].astimezone(U.NY).date()
        self.assertEqual(due("O", date(2026, 12, 24)), date(2026, 12, 28))
        self.assertEqual(due("D", date(2026, 12, 23)), date(2026, 12, 28))

    def test_ties_a_value_that_never_moves_is_not_extreme(self):
        self.assertEqual(U.gauge_state("D", [0.0] * 800, (">=", 0))[1:], (50.0, "NORMAL"))

    def test_gdp_is_not_used_before_it_is_published(self):
        a = build()["adequacy"]["gdp"]
        r = copy.deepcopy(W)
        r["GDP"]["2026-07-01"] = 60_000_000             # published on 29 October 2026
        doc = build(r)
        col = dict(zip(doc["weekly"]["dates"], doc["adequacy"]["gdp"]["col"]))
        self.assertAlmostEqual(col["2026-10-28"], 100 * W["WRBWFRBL"]["2026-10-28"] / 30_000_000, places=3)
        self.assertAlmostEqual(col["2026-11-04"], 100 * W["WRBWFRBL"]["2026-11-04"] / 60_000_000, places=3)
        self.assertNotEqual(a["value"], doc["adequacy"]["gdp"]["value"])

    def test_later_facility_use_is_shown_but_not_judged(self):
        r = copy.deepcopy(W)
        r["RPONTTLD"]["2026-12-24"] = 20_000
        s = build(r)["stress"]
        self.assertEqual((s["as_of"], s["later"][0]["value"]), ("2026-12-23", 20_000))


class SecondAudit(unittest.TestCase):
    """One test for each fault reproduced in the regression audit of v3.1."""

    def tight(self):
        r = copy.deepcopy(W)
        for s in ("SOFR", "SOFR99"):
            r[s]["2026-12-22"] = r[s]["2026-12-23"] = 4.85
        return r

    def test_r1_losing_the_last_rate_does_not_turn_an_alert_into_normal(self):
        r = self.tight()
        old = build(r)
        self.assertEqual((old["stress"]["state"], old["stress"]["as_of"]), ("TIGHTENING", "2026-12-23"))
        for ids in (("SOFR", "SOFR99"), ("SOFR99",), ("RPONTTLD",), ("SOFRVOL",)):
            with self.assertRaises(U.DeskError, msg=ids):
                build(without(copy.deepcopy(r), ids, "2026-12-23"), old=old)
        self.assertEqual(U.substance(build(r, old=old)), U.substance(old))

    def test_r1_losing_a_past_session_is_rejected_too(self):
        r = self.tight()
        old = build(r)
        with self.assertRaisesRegex(U.DeskError, "disappeared"):
            build(without(copy.deepcopy(r), ("SOFR",), "2026-12-22", "2026-12-22"), old=old)

    def test_r1_official_withdrawal_needs_a_reason_and_is_recorded(self):
        r = self.tight()
        old = build(r)
        r = without(r, ("SOFR", "SOFR99"), "2026-12-23")
        doc = U.build(r, NOW, old, lambda u: CAL, accept="withdrawn by the New York Fed")
        self.assertEqual(doc["accepted_losses"][0]["reason"], "withdrawn by the New York Fed")

    def test_r2_impossible_dates(self):
        for s, d in (("SOFR", "2026-12-27"), ("SOFR", "2026-12-25"), ("SOFR", "2026-12-24"), ("EFFR", "2026-12-28"), ("RPONTTLD", "2026-12-28"),
                     ("WALCL", "2026-12-30"), ("WALCL", "2026-12-17"), ("IORB", "2027-02-01"), ("GDP", "2026-10-01"), ("GDP", "2026-08-01")):
            r = copy.deepcopy(W)
            r[s][d] = next(iter(r[s].values()))
            with self.assertRaisesRegex(U.DeskError, "impossible date", msg=(s, d)):
                build(r)

    def test_r2_announced_policy_rate_is_accepted_and_not_used_early(self):
        r = copy.deepcopy(W)
        r["IORB"]["2026-12-30"] = 3.90
        doc = build(r)
        self.assertEqual(doc["stress"]["as_of"], "2026-12-23")
        self.assertEqual(doc["stress"]["state"], build()["stress"]["state"])

    def test_r3_third_quarter_of_2025_waits_for_its_real_release(self):
        self.assertEqual(U.FIRST_GDP["2025-07-01"], "2025-12-23")
        r = copy.deepcopy(W)
        r["GDP"]["2025-07-01"] = 60_000_000
        doc = build(r)
        col = dict(zip(doc["weekly"]["dates"], doc["adequacy"]["gdp"]["col"]))
        for d, gdp in (("2025-11-05", 30_000_000), ("2025-12-17", 30_000_000), ("2025-12-24", 60_000_000)):
            self.assertAlmostEqual(col[d], 100 * W["WRBWFRBL"][d] / gdp, places=3)

    def test_r3_a_new_quarter_counts_from_the_day_it_is_seen(self):
        r = copy.deepcopy(W)
        r["GDP"]["2026-10-01"] = 40_000_000
        for s in ("SOFR", "SOFR99"):
            self.assertIn("2026-12-23", r[s])
        now = datetime(2027, 1, 28, 15, tzinfo=timezone.utc)
        doc = build(r, now=now)
        self.assertEqual(doc["gdp_first"], {"2026-10-01": "2027-01-28"})
        again = build(r, now=now + timedelta(5), old=doc)
        self.assertEqual(again["gdp_first"], {"2026-10-01": "2027-01-28"})
        self.assertEqual(again["adequacy"]["gdp"]["denominator_as_of"], "2026-07-01")

    def test_r4_name_before_the_standing_facility_existed(self):
        self.assertNotIn("Standing", U.S["RPONTTLD"][0] + str([g[1] for g in U.GAUGES]))

    def test_next_gdp_is_an_estimate_on_a_business_day(self):
        x = next(s for s in build()["status"] if s["id"] == "GDP")
        self.assertTrue(x["est"])
        self.assertEqual(x["due"][:10], "2027-01-29")

    def test_juneteenth_exists_since_2022(self):
        self.assertTrue(U.is_bd(date(2020, 6, 19)))
        self.assertFalse(U.is_bd(date(2023, 6, 19)))

    def test_fed_funds_trades_on_good_friday(self):
        have = {"2026-04-02", "2026-04-06"}
        self.assertIsNone(U.gap(date(2026, 4, 2), date(2026, 4, 6), have))
        self.assertEqual(U.gap(date(2026, 4, 2), date(2026, 4, 6), have, repo=False), date(2026, 4, 3))


class ThirdAudit(unittest.TestCase):
    """One test for each point reproduced in the audit of v3.2."""

    def test_1_an_operation_already_shown_cannot_disappear(self):
        r = copy.deepcopy(W)
        r["RPONTTLD"]["2026-12-23"] = r["RPONTTLD"]["2026-12-24"] = 20_000
        old = build(r)
        self.assertEqual(old["stress"]["later"][0]["date"], "2026-12-24")
        for s in ("SOFR", "SOFR99", "SOFR1", "SOFRVOL", "EFFR"):
            r[s]["2026-12-24"] = r[s]["2026-12-23"]
        r["RPONTTLD"]["2026-12-28"] = r["RRPONTTLD"]["2026-12-28"] = r["RRPONTTLD"]["2026-12-24"] = 0
        now = datetime(2026, 12, 28, 21, tzinfo=timezone.utc)
        self.assertEqual(build(r, now=now, old=old)["stress"]["state"], "WATCH")
        with self.assertRaisesRegex(U.DeskError, "RPONTTLD 2026-12-24"):
            build(without(r, ("RPONTTLD",), "2026-12-24", "2026-12-24"), now=now, old=old)

    def test_1_no_series_can_lose_any_date(self):
        old = build()
        for s, (_, freq, _, _, _) in U.S.items():
            ds = [d for d in sorted(W[s]) if d <= "2026-12-23"]
            for d in (ds[-1], ds[-3]):
                with self.assertRaises(U.DeskError, msg=(s, d)):
                    build(without(copy.deepcopy(W), (s,), d, d), old=old)

    def test_1_a_hole_that_was_already_there_is_not_a_loss(self):
        r = without(copy.deepcopy(W), ("SOFR99",), "2026-10-05", "2026-10-05")
        old = build(r)
        self.assertIn("2026-10-05", next(x for x in old["status"] if x["id"] == "SOFR99")["holes"])
        build(r, old=old)
        build(old=old)                                   # and it may be filled later

    def test_2_replay_uses_the_same_checks(self):
        r = copy.deepcopy(W)
        r["SOFR"]["2026-12-20"] = 4.1
        with self.assertRaisesRegex(U.DeskError, "impossible date"):
            U.replay(r, now=NOW)

    def test_3_a_rate_is_not_accepted_before_its_hour(self):
        r = copy.deepcopy(W)
        for s in ("IORB", "DFEDTARU"):
            without(r, (s,), "2026-12-28")
        with self.assertRaisesRegex(U.DeskError, "SOFR has an impossible date: 2026-12-23"):
            build(r, now=datetime(2026, 12, 24, 5, 1, tzinfo=timezone.utc))
        build(r, now=datetime(2026, 12, 24, 14, 0, tzinfo=timezone.utc))

    def test_5_every_accepted_loss_is_recorded(self):
        old = build()
        r = without(copy.deepcopy(W), ("SOFR",), "2026-12-23")
        without(r, ("SOFR",), "2026-10-05", "2026-10-05")
        doc = U.build(r, NOW, old, lambda u: CAL, accept="why")
        self.assertEqual([(x["series"], x["date"], x["reason"], x["seen"]) for x in doc["accepted_losses"]],
                         [("SOFR", "2026-10-05", "why", "2026-12-26"), ("SOFR", "2026-12-23", "why", "2026-12-26")])
        self.assertEqual(doc["accepted_losses"][1]["old"], W["SOFR"]["2026-12-23"])
        self.assertEqual(build(r, old=doc)["accepted_losses"], doc["accepted_losses"])

    def test_6_only_an_announced_rate_may_be_withdrawn(self):
        old = build()
        build(without(copy.deepcopy(W), ("IORB",), "2026-12-28"), old=old)
        with self.assertRaisesRegex(U.DeskError, "IORB 2026-12-20"):
            build(without(copy.deepcopy(W), ("IORB",), "2026-12-20", "2026-12-20"), old=old)

    def test_a_revised_daily_rate_is_logged(self):
        old = build()
        r = copy.deepcopy(W)
        r["SOFR"]["2026-12-22"] += 0.10
        x = build(r, old=old)["revision_log"][0]
        self.assertEqual((x["n"], x["items"][0]["date"], x["items"][0]["unit"]), (1, "2026-12-22", "bp"))


class FourthAudit(unittest.TestCase):
    """Points of the audit of v3.3."""

    def later_world(self, last):
        r = copy.deepcopy(W)
        days = [d for d in ("2026-12-24", "2026-12-28") if d <= last]
        for d in days:
            r["SOFR"][d] = r["SOFR99"][d] = 4.85
            for s in ("SOFR1", "SOFRVOL", "EFFR", "RPONTTLD", "RRPONTTLD"):
                r[s][d] = r[s]["2026-12-23"]
        for d in ("2026-12-29", "2026-12-30"):
            r["IORB"][d], r["DFEDTARU"][d] = 4.15, 4.25
        return r

    def test_an_announced_rate_is_protected_once_its_day_comes(self):
        old = build()                                    # 26 December; IORB known up to the 28th
        full = self.later_world("2026-12-28")
        on29 = datetime(2026, 12, 29, 17, tzinfo=timezone.utc)
        doc = build(full, now=on29, old=old)
        self.assertEqual((doc["stress"]["state"], doc["stress"]["as_of"]), ("TIGHTENING", "2026-12-28"))
        for s in ("IORB", "DFEDTARU"):
            cut = lambda r: without(r, (s,), "2026-12-28", "2026-12-28")
            with self.assertRaisesRegex(U.DeskError, s + " 2026-12-28"):
                build(cut(copy.deepcopy(full)), now=on29, old=old)
            with self.assertRaisesRegex(U.DeskError, s + " 2026-12-28"):
                build(cut(copy.deepcopy(W)), now=datetime(2026, 12, 28, 17, tzinfo=timezone.utc), old=old)
            build(cut(copy.deepcopy(W)), old=old)        # on the 26th it is still only an announcement

    def test_each_rate_has_its_own_hour(self):
        r = copy.deepcopy(W)
        for s in ("IORB", "DFEDTARU"):
            without(r, (s,), "2026-12-28")
        at = lambda h, m: datetime(2026, 12, 24, h + 5, m, tzinfo=timezone.utc)
        with self.assertRaisesRegex(U.DeskError, "SOFR"):
            build(r, now=at(7, 59))
        with self.assertRaisesRegex(U.DeskError, "EFFR"):
            build(r, now=at(8, 59))
        build(r, now=at(9, 1))

    def test_shipped_file_carries_the_record_of_received_dates(self):
        import json
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "usd_liquidity_desk.json"), encoding="utf-8") as fh:
            doc = json.load(fh)
        self.assertEqual({x["id"] for x in doc["status"]}, set(U.S))
        for x in doc["status"]:
            self.assertTrue({"first", "last", "holes"} <= set(x), x["id"])


class Dates(unittest.TestCase):
    def test_holiday_week(self):
        nr = build()["next_release"]
        self.assertEqual(nr, {"week": "2026-12-23", "at": "2026-12-28T21:30:00Z", "official": True})

    def test_rule_when_calendar_fails(self):
        def boom(url):
            raise U.DeskError("x")
        rel = U.releases(date(2026, 11, 18), date(2026, 11, 24), boom)
        self.assertEqual(rel[0], (date(2026, 11, 25), date(2026, 11, 27), False))   # Thanksgiving

    def test_summer_and_winter_hour(self):
        self.assertEqual(U.at_ny(date(2026, 7, 2), 16, 30).astimezone(timezone.utc).hour, 20)
        self.assertEqual(U.at_ny(date(2026, 12, 17), 16, 30).astimezone(timezone.utc).hour, 21)

    def test_freshness(self):
        rel = [(date(2026, 12, 23), date(2026, 12, 28), True)]
        at = lambda *a: U.freshness("W", date(2026, 12, 16), datetime(*a, tzinfo=timezone.utc), rel)[0]
        self.assertEqual(at(2026, 12, 26, 12), "FRESH")
        self.assertEqual(at(2026, 12, 28, 22), "DUE")
        self.assertEqual(at(2026, 12, 30, 12), "LATE")

    def test_calendar_notes(self):
        self.assertEqual(U.calendar_note(date(2026, 12, 31)), "Year-end")
        self.assertEqual(U.calendar_note(date(2026, 9, 30)), "Quarter-end")
        self.assertEqual(U.calendar_note(date(2026, 10, 30)), "Month-end")
        self.assertEqual(U.calendar_note(date(2026, 4, 15)), "Tax date")
        self.assertIsNone(U.calendar_note(date(2026, 12, 23)))


class Files(unittest.TestCase):
    def test_revision_is_logged(self):
        old = build()
        r = copy.deepcopy(W)
        r["WMTSECL1"]["2026-12-09"] += 500
        new = build(r, old=old)
        self.assertEqual(new["revision_log"][0]["n"], 1)
        self.assertEqual(new["revision_log"][0]["items"][0]["series"], "WMTSECL1")

    def test_same_data_same_file(self):
        a = build()
        b = build(now=NOW + timedelta(hours=3), old=a)
        self.assertEqual(U.substance(a), U.substance(b))

    def test_wrong_file_is_rejected(self):
        for bad in ("<html>busy</html>", "observation_date,OTHER\n2026-01-01,1\n", "observation_date,SOFR\n2026-01-01,.\n"):
            with self.assertRaises(U.DeskError):
                U.parse_csv(bad, "SOFR")


if __name__ == "__main__":
    unittest.main()
