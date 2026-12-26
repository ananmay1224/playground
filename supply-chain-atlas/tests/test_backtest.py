"""Price series, listings and the price-link backtest. No share prices needed: the
statistics are checked on synthetic series, the predictions on the real graph."""
import math
import os
import random
import tempfile
import unittest

from atlas import backtest as bt
from atlas.graph import Atlas
from atlas.load import load
from atlas.prices import load_series, region_covers

DS = load()


class TestSeries(unittest.TestCase):
    def test_committed_series_load(self):
        series, errors = load_series(DS)
        self.assertEqual(errors, [])
        self.assertIn("wb-urea", series)
        self.assertTrue(series["wb-urea"].proxy, "urea stands in for ammonia and must say so")
        self.assertGreater(len(series["bls-eggs-us"].points), 100)

    def test_region_covers(self):
        self.assertTrue(region_covers(DS, "world", None))
        self.assertTrue(region_covers(DS, "europe", "NO"))
        self.assertFalse(region_covers(DS, "europe", "RU"))
        self.assertFalse(region_covers(DS, "US", "CA"))
        self.assertFalse(region_covers(DS, "US", None))

    def test_series_need_a_licence_and_ordered_dates(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "prices"))
            with open(os.path.join(d, "prices", "series.yaml"), "w") as f:
                f.write("- {id: x, name: X, material: wheat, region: world, unit: USD/t, frequency: monthly,"
                        " basis: average, source: nope}\n")
            with open(os.path.join(d, "prices", "x.csv"), "w") as f:
                f.write("date,value\n2020-02,1\n2020-01,2\n")
            _, errors = load_series(DS, d)
        text = " ".join(errors)
        for bit in ("licence", "unknown source", "in order"):
            self.assertIn(bit, text)


class TestListings(unittest.TestCase):
    def test_listed_owner_walks_to_parent(self):
        self.assertEqual(bt.listed_owner(DS, "ab-mauri"), "associated-british-foods")
        self.assertEqual(bt.listed_owner(DS, "cf-industries"), "cf-industries")
        self.assertIsNone(bt.listed_owner(DS, "cxmt"))


class TestPredictions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        series, _ = load_series(DS)
        cls.p = {(x.company, x.series): x for x in bt.predict_links(DS, Atlas(DS), series)}

    def test_sellers_and_buyers(self):
        self.assertEqual(self.p[("cf-industries", "wb-urea")].sign, 1)
        self.assertEqual(self.p[("yara", "wb-natural-gas-europe")].role, "buys")
        self.assertEqual(self.p[("yara", "wb-natural-gas-europe")].sign, -1)
        maize = self.p[("cal-maine", "wb-maize")]
        self.assertEqual((maize.sign, maize.depth, maize.via), (-1, 1, ["maize", "eggs"]))
        self.assertEqual(self.p[("flowers-foods", "wb-wheat-us-hrw")].depth, 2)

    def test_region_limits_a_cost(self):
        # Yara has no US plants, so Henry Hub isn't its cost.
        self.assertEqual(self.p[("yara", "wb-natural-gas-us")].sign, 0)

    def test_unlinked_pairs_are_placebos(self):
        self.assertEqual(self.p[("micron", "wb-urea")].sign, 0)
        self.assertEqual(self.p[("micron", "wb-urea")].role, "")


class TestStatistics(unittest.TestCase):
    def series(self, loading, n=120, seed=1):
        rnd = random.Random(seed)
        months = ["{:04d}-{:02d}".format(2010 + i // 12, i % 12 + 1) for i in range(n + 2)]
        dp = [rnd.gauss(0, 0.08) for _ in months]
        dm = [rnd.gauss(0, 0.04) for _ in months]
        price, market, stock = {}, {}, {}
        lp = lm = ls = 0.0
        for i, k in enumerate(months):
            lp += dp[i]
            lm += dm[i]
            # The share price moves with this month's and next month's price change.
            nxt = dp[i + 1] if i + 1 < len(months) else 0
            ls += 1.1 * dm[i] + loading * (dp[i] + nxt) / 2 + rnd.gauss(0, 0.02)
            price[k], market[k], stock[k] = math.exp(lp), math.exp(lm), math.exp(ls)
        return stock, market, price

    def test_recovers_a_known_loading(self):
        r = bt.link_regression(*self.series(0.5), start="2010-01")
        self.assertAlmostEqual(r["loading"], 0.5, delta=0.08)
        self.assertGreater(r["t"], 5)
        self.assertGreater(r["r2"], r["r2_market"])

    def test_no_link_is_quiet(self):
        r = bt.link_regression(*self.series(0.0, seed=3), start="2010-01")
        self.assertLess(abs(r["t"]), 2)

    def test_too_short(self):
        s, m, p = self.series(0.5, n=20)
        self.assertIsNone(bt.link_regression(s, m, p, start="2010-01"))

    def test_verdicts(self):
        self.assertEqual(bt.verdict(1, 3.0), "confirmed")
        self.assertEqual(bt.verdict(-1, 3.0), "contradicted")
        self.assertEqual(bt.verdict(-1, -1.0), "unclear")
        self.assertEqual(bt.verdict(0, 2.5), "spurious")
        self.assertEqual(bt.verdict(0, 0.5), "quiet")

    def test_score_counts_against_naive(self):
        P = bt.LinkPrediction
        rs = [bt.LinkResult(P("a", "x", 1), "X:A", "confirmed", 0.3, 0.1, 3.0, 50),
              bt.LinkResult(P("a", "y", -1), "X:A", "confirmed", -0.3, 0.1, -3.0, 50),
              bt.LinkResult(P("b", "x", 0), "X:B", "quiet", 0.0, 0.1, 0.1, 50)]
        s = bt.score(rs)
        self.assertEqual((s["predicted"], s["agree"], s["naive_agree"], s["placebos"]), (2, 2, 1, 1))


if __name__ == "__main__":
    unittest.main()


class TestTiming(unittest.TestCase):
    def test_lag_profile_finds_a_lead(self):
        rnd = random.Random(7)
        months = ["{:04d}-{:02d}".format(2008 + i // 12, i % 12 + 1) for i in range(150)]
        dp = [rnd.gauss(0, 0.08) for _ in months]
        price, market, stock = {}, {}, {}
        lp = lm = ls = 0.0
        for i, k in enumerate(months):
            lp += dp[i]
            dm = rnd.gauss(0, 0.04)
            lm += dm
            # The shares move with next month's price change: they lead by one month.
            ls += dm + 0.4 * (dp[i + 1] if i + 1 < len(months) else 0) + rnd.gauss(0, 0.02)
            price[k], market[k], stock[k] = math.exp(lp), math.exp(lm), math.exp(ls)
        prof = {x["lag"]: x for x in bt.lag_profile(stock, market, price, start="2008-01")}
        self.assertEqual(max(prof.values(), key=lambda x: abs(x["t"]))["lag"], 1)
        self.assertAlmostEqual(prof[1]["coef"], 0.4, delta=0.08)

    def test_event_study_sees_a_day0_drop(self):
        rnd = random.Random(3)
        days = ["2020-{:02d}-{:02d}".format(1 + i // 28, 1 + i % 28) for i in range(300)]
        stock, market, s, m = [], [], 100.0, 100.0
        for i, d in enumerate(days):
            rm = rnd.gauss(0, 0.01)
            m *= math.exp(rm)
            s *= math.exp(rm + rnd.gauss(0, 0.005) + (-0.10 if i == 270 else 0))
            stock.append((d, s)); market.append((d, m))
        r = bt.event_study(stock, market, days[270])
        self.assertEqual(r["day0"], days[270])
        self.assertEqual(r["peak_day"], 0)
        self.assertLess(r["car_0_5"], -0.08)
        self.assertLess(r["t"], -2)
        self.assertEqual(dict(r["path"])[-1], 0.0)   # measured from the close before day 0

    def test_event_predictions_use_the_graph_on_the_day(self):
        from atlas.events import load_events
        from atlas.impact import impact
        ev = load_events(DS)[0]["hualien-earthquake-2024"]
        atlas = Atlas(DS, as_of=ev.start)
        roles = {p.company: p.role for p in bt.predict_event(atlas, impact(ev, atlas))}
        self.assertEqual(roles.get("tsmc"), "hit")
        self.assertEqual(roles.get("samsung"), "competitor")


class TestForecast(unittest.TestCase):
    def months(self, n=150):
        return ["{:04d}-{:02d}".format(2005 + i // 12, i % 12 + 1) for i in range(n)]

    def build(self, lead):
        """Shares follow the price `lead` months later (lead=1: predictable)."""
        rnd = random.Random(11)
        ks = self.months()
        dp = [rnd.gauss(0, 0.08) for _ in ks]
        price, market, stock = {}, {}, {}
        lp = lm = ls = 0.0
        for i, k in enumerate(ks):
            lp += dp[i]
            dm = rnd.gauss(0, 0.04)
            lm += dm
            ls += dm + 0.6 * (dp[i - lead] if i >= lead else 0) + rnd.gauss(0, 0.02)
            price[k], market[k], stock[k] = math.exp(lp), math.exp(lm), math.exp(ls)
        return stock, market, price

    def test_a_lagged_link_is_forecastable(self):
        f = bt.forecast_link(*self.build(1), sign=1, start="2005-01")
        self.assertGreater(f["hits"] / f["calls"], 0.8)

    def test_a_same_month_link_is_not(self):
        f = bt.forecast_link(*self.build(0), sign=1, start="2005-01")
        self.assertLess(abs(f["hits"] / f["calls"] - 0.5), 0.12)


class TestPartners(unittest.TestCase):
    def test_lead_test_finds_a_customer_lead(self):
        rnd = random.Random(5)
        ks = ["{:04d}-{:02d}".format(2010 + i // 12, i % 12 + 1) for i in range(120)]
        cust = {k: rnd.gauss(0, 0.05) for k in ks}
        supp = {k: (0.5 * cust[ks[i - 1]] if i else 0) + rnd.gauss(0, 0.02) for i, k in enumerate(ks)}
        r = bt.lead_test(cust, supp, 1)
        self.assertEqual(r["verdict"], "confirmed")
        self.assertAlmostEqual(r["coef"], 0.5, delta=0.1)
        self.assertGreater(r["hits"] / r["calls"], 0.7)
        self.assertEqual(bt.lead_test(supp, cust, 0)["verdict"], "quiet")


class TestDrift(unittest.TestCase):
    def test_calls(self):
        P = bt.EventPrediction
        self.assertEqual(bt.drift_call(P("a", "hit", -1), 0.05), -1)
        self.assertEqual(bt.drift_call(P("a", "competitor", 1), 0.05), 1)
        self.assertEqual(bt.drift_call(P("a", "competitor", 1), -0.05), -1)
        self.assertEqual(bt.drift_call(P("a", "buyer", -1), 0.05), -1)
        self.assertEqual(bt.drift_call(P("a", "competitor", 1), None), 1)

    def test_summary_averages_within_events(self):
        rows = [{"event": "e1", "car_2_20": 0.1, "drift_sign": 1}, {"event": "e1", "car_2_20": 0.1, "drift_sign": 1},
                {"event": "e1", "car_2_20": 0.1, "drift_sign": 1}, {"event": "e2", "car_2_20": -0.02, "drift_sign": 1}]
        s = bt._drift_summary(rows)
        self.assertEqual((s["n"], s["events"], s["hits"]), (4, 2, 3))
        self.assertAlmostEqual(s["signed_mean"], 0.04, places=5)   # (0.1 + -0.02) / 2, not 0.07
