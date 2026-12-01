"""The country trade layer and how impact uses it. See docs/model/trade.md."""
import copy
import unittest

from atlas.events import _parse
from atlas.graph import Atlas
from atlas.impact import impact
from atlas.load import load
from atlas.trade import TradeRelease, TradeRow, check_release, export_share, load_trade

DS = load()
TRADE, ERRORS = load_trade(DS)


def country_event(countries, materials=None):
    fp = {"kind": "countries", "countries": countries}
    if materials:
        fp["materials"] = materials
    errs = []
    ev = _parse({"id": "t", "name": "t", "start": "2025-01-01", "status": "settled",
                 "footprints": [fp]}, "t", errs)
    assert not errs, errs
    return ev


def toy(rows_by_year):
    """{hs: [releases]} for HS 999999 from {year: [(country, value, released)]}."""
    return {"999999": [TradeRelease(hs="999999", period=y, source="comtrade-exports-2020",
                                    rows=[TradeRow(value=v, country=c, released=r) for c, v, r in rows])
                       for y, rows in sorted(rows_by_year.items())]}


class TestTradeFiles(unittest.TestCase):
    def test_files_load_clean(self):
        self.assertEqual(ERRORS, [])
        self.assertIn("854232", TRADE)

    def test_checks(self):
        rel = TradeRelease(hs="85423", period="2023", source="nope", flow="import",
                           rows=[TradeRow(value=-1, country="TWN"), TradeRow(value=1)])
        errs = " | ".join(check_release(rel, DS, "x", "85423", "2023.yaml"))
        for frag in ("6-digit", "unknown source", "flow must be", "ISO alpha-2",
                     "non-negative", "exactly one of country or reporter"):
            self.assertIn(frag, errs)


class TestShares(unittest.TestCase):
    def test_hub_counts_zero_at_low_end(self):
        t = toy({"2023": [("HK", 30, None), ("CN", 70, None)]})
        s = export_share(t, ["999999"], ["HK"], DS)
        self.assertEqual((s["low"], s["high"], s["hubs"]), (0.0, 0.3, ["HK"]))

    def test_as_of_uses_a_year_the_country_had_released(self):
        t = toy({"2020": [("UA", 10, "2021-05-01"), ("US", 90, "2021-03-01")],
                 "2021": [("UA", 50, "2022-03-26"), ("US", 50, "2022-01-20")]})
        self.assertEqual(export_share(t, ["999999"], ["UA"], DS, "2022-03-01")["high"], 0.1)
        self.assertEqual(export_share(t, ["999999"], ["UA"], DS, "2022-04-01")["high"], 0.5)

    def test_unreleased_reporters_widen_the_low_end(self):
        # On 2022-02-01 the US hasn't released 2021: low end adds its 2020 exports.
        t = toy({"2020": [("UA", 10, "2021-01-01"), ("US", 90, "2021-01-01")],
                 "2021": [("UA", 50, "2022-01-20"), ("US", 50, "2022-03-01")]})
        s = export_share(t, ["999999"], ["UA"], DS, "2022-02-01")
        self.assertEqual((s["low"], s["high"], s["reporters_not_yet_released"]), (round(50 / 140, 4), 1.0, 1))


class TestImpactUsesTrade(unittest.TestCase):
    def material(self, r, pid):
        return next((p for p in r["materials"] if p["material"] == pid), None)

    def test_country_with_no_plants_gets_tier_2(self):
        r = impact(country_event(["CN"], ["laptop"]), Atlas(DS))
        lap = self.material(r, "laptop")
        self.assertEqual(lap["world_supply_lost"]["tier"], 2)
        self.assertGreater(lap["world_supply_lost"]["high"], 0.5)
        self.assertEqual(lap["world_supply_lost"]["low"], 0.0)     # no stated loss
        self.assertIsNotNone(lap["substitution"]["other_exporters_share"])

    def test_not_used_where_the_graph_has_market_shares(self):
        # Korea exports plenty of HS 854231, but no notebook CPUs.
        r = impact(country_event(["KR"], ["notebook-cpu"]), Atlas(DS))
        self.assertIsNone(self.material(r, "notebook-cpu"))

    def test_hidden_below_tier_2(self):
        r = impact(country_event(["CN"], ["laptop"]), Atlas(DS), max_tier=1)
        self.assertFalse(r["exposed"])

    def test_shared_hs_code_is_flagged(self):
        ds = copy.deepcopy(DS)
        for p in ("dram", "nand-flash"):            # pretend the graph has no producers
            ds.nodes = {k: n for k, n in ds.nodes.items()
                        if not (n.kind == "site" and n.material == p)}
        r = impact(country_event(["KR"], ["dram"]), Atlas(ds))
        self.assertEqual(self.material(r, "dram")["trade"][0]["hs_shared_with"], ["nand-flash"])

    def test_taiwan_is_a_floor(self):
        # Comtrade's "Other Asia, nes" holds only part of Taiwan's trade.
        r = impact(country_event(["TW"], ["laptop"]), Atlas(DS))
        w = self.material(r, "laptop")["world_supply_lost"]
        self.assertIsNone(w["high"])
        self.assertTrue(r["exposed"])

    def test_tiny_exporters_are_left_out(self):
        r = impact(country_event(["NP"], ["laptop"]), Atlas(DS))
        self.assertFalse(r["exposed"])


if __name__ == "__main__":
    unittest.main()
