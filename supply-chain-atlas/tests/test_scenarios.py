"""Scenarios: link results read as exposures. See docs/model/scenarios.md."""
import math
import unittest

from atlas import scenarios as sc
from atlas.backtest import LinkPrediction, LinkResult
from atlas.load import load


def result(company, series, sign, loading=None, se=None, t=None, verdict="unclear", sites=()):
    p = LinkPrediction(company, series, sign, {1: "sells", -1: "buys", 0: ""}[sign],
                       0 if sign else None, ["x"] if sign else [], list(sites))
    return LinkResult(p, "XNYS:T", verdict, loading=loading, se=se, t=t, n=100 if loading is not None else 0)


class TestExposures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = load()
        site = next(s.id for s in cls.ds.of_kind("site") if s.id.startswith("ammonia@"))
        cls.results = [
            result("a", "p", 1, 0.5, 0.1, 5.0, "confirmed", [site]),
            result("b", "p", -1, -0.2, 0.15, -1.3, "unclear"),
            result("c", "p", -1),                                  # linked, never measured
            result("d", "p", 0, 0.9, 0.2, 4.5, "spurious"),        # moved together, no link
            result("e", "p", 0, 0.1, 0.2, 0.5, "quiet"),           # dropped
            result("f", "q", 1, 1.0, 0.1, 10.0, "confirmed"),
        ]
        cls.exps = sc.exposures(cls.ds, cls.results)

    def test_basis(self):
        by = {(e.company, e.series): e.basis for e in self.exps}
        self.assertEqual(by, {("a", "p"): "measured", ("b", "p"): "measured", ("c", "p"): "graph_only",
                              ("d", "p"): "unexplained", ("f", "q"): "measured"})
        self.assertTrue(set(by.values()) <= set(sc.SCENARIO_BASES))

    def test_range_and_countries(self):
        a = next(e for e in self.exps if e.company == "a")
        self.assertAlmostEqual(a.low, 0.5 - sc.SCENARIO_Z * 0.1)
        self.assertAlmostEqual(a.high, 0.5 + sc.SCENARIO_Z * 0.1)
        self.assertTrue(a.countries, "a site's country should come through")
        c = next(e for e in self.exps if e.company == "c")
        self.assertIsNone(c.loading)
        self.assertIsNone(c.low)

    def test_share_move(self):
        self.assertAlmostEqual(sc.share_move(1.0, 0.2), 0.2)
        self.assertAlmostEqual(sc.share_move(0.5, 0.21), math.sqrt(1.21) - 1)
        self.assertAlmostEqual(sc.share_move(0.3, 0.0), 0.0)
        self.assertIsNone(sc.share_move(None, 0.2))
        self.assertGreater(sc.share_move(2.0, -5.0), -1.0)   # capped: never below -100%

    def test_run_orders_and_filters(self):
        rows = sc.run(self.exps, "p", 0.2)
        self.assertEqual([r["company"] for r in rows], ["a", "b", "c", "d"])
        self.assertIsNone(rows[2]["move"])
        b = rows[1]
        self.assertLess(b["move"], 0)
        self.assertLess(b["range"][0], 0)
        self.assertGreater(b["range"][1], 0)                # unclear: range crosses zero

    def test_payload(self):
        p = sc.payload(self.ds, self.results)
        self.assertEqual(p["rule"], sc.SCENARIO_RULE)
        self.assertEqual(len(p["exposures"]), 5)


if __name__ == "__main__":
    unittest.main()
