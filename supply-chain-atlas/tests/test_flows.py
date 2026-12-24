"""Trade flows: country totals with company supply links as named parts of them.
See docs/model/flows.md."""
import unittest

from atlas.flows import country_flows, flows, size
from atlas.graph import Atlas
from atlas.trade import TradeRelease, TradeRow, check_release
from test_atlas import make

MATERIALS = """
- {id: grain, name: Grain, hs_codes: ["100199"]}
- {id: meal, name: Meal}
"""
FACILITIES = """
- {id: a-us, name: A US, country: US, operators: [{company: a}]}
- {id: a-us2, name: A US 2, country: US, operators: [{company: a}]}
- {id: b-jp, name: B JP, country: JP, operators: [{company: b}]}
- {id: b-tw, name: B TW, country: TW, operators: [{company: b}]}
"""
SITES = """
- {material: grain, facility: a-us}
- {material: grain, facility: a-us2}
- {material: meal, facility: b-jp}
"""
TRADE = {"100199": [TradeRelease(
    hs="100199", period="2024", source="s1", scope="partners",
    rows=[TradeRow(value=100.0, country="US", partner="JP", weight=1000.0, released="2025-03-01"),
          TradeRow(value=50.0, country="US", partner="TW", released="2025-08-01", mirror=True)])]}


def atlas(supplies="", sites=SITES):
    return Atlas(make(sites, materials=MATERIALS, files={
        "facilities.yaml": FACILITIES,
        "edges/input_of.yaml": "- {from: grain, to: meal}",
        "edges/supplies.yaml": supplies or "[]"}))


def pair(result, exp, imp):
    return next(f for f in result["flows"] if (f.exporter, f.importer) == (exp, imp))


class TestFlows(unittest.TestCase):
    def test_country_flows_read_partner_rows(self):
        a = atlas()
        year, by_pair = country_flows(TRADE, a.ds, "grain")
        self.assertEqual(year, "2024")
        self.assertEqual(by_pair[("US", "JP")].weight, 1000.0)
        self.assertIsNone(by_pair[("US", "TW")].weight)   # not reported: unknown, not 0
        self.assertTrue(by_pair[("US", "TW")].mirror)
        # Before the US->TW row was released, only US->JP is known.
        _, early = country_flows(TRADE, a.ds, "grain", as_of="2025-06-01")
        self.assertEqual(set(early), {("US", "JP")})

    def test_no_parts_remainder_is_the_total(self):
        f = pair(flows(atlas(), TRADE, "grain"), "US", "JP")
        self.assertEqual((f.parts, f.remainder_value, f.remainder_weight), ([], 100.0, 1000.0))

    def test_part_with_usd_volume_is_carved_out(self):
        r = flows(atlas("""
        - {from: a-us, to: b-jp, material: grain, volume: {value: 30, unit: USD, source: s1}}
        """), TRADE, "grain")
        f = pair(r, "US", "JP")
        self.assertEqual(len(f.parts), 1)
        self.assertEqual(f.remainder_value, 70.0)
        self.assertEqual(size(f, "remainder"), 70.0)
        self.assertEqual(size(f, "total"), 100.0)

    def test_part_without_volume_leaves_remainder_unknown(self):
        f = pair(flows(atlas("- {from: a-us, to: b-jp, material: grain}"), TRADE, "grain"), "US", "JP")
        self.assertEqual(f.unknown_parts, 1)
        self.assertIsNone(f.remainder_value)
        self.assertEqual(size(f, "remainder"), 100.0)   # falls back to the total, never adds

    def test_tonnes_compare_with_customs_weight(self):
        f = pair(flows(atlas("""
        - {from: a-us, to: b-jp, material: grain, volume: {value: 0.4, unit: t, source: s1}}
        """), TRADE, "grain"), "US", "JP")
        self.assertEqual(f.remainder_weight, 600.0)
        self.assertEqual(f.remainder_value, 100.0)      # no USD parts: value untouched

    def test_parts_over_the_total_are_flagged(self):
        f = pair(flows(atlas("""
        - {from: a-us, to: b-jp, material: grain, volume: {value: 130, unit: USD, source: s1}}
        """), TRADE, "grain"), "US", "JP")
        self.assertTrue(f.over)
        self.assertEqual(f.remainder_value, 0.0)

    def test_link_spread_over_countries_is_not_attributed(self):
        sites = SITES + "- {material: meal, facility: b-tw}\n"
        r = flows(atlas("- {from: a, to: b, material: grain}", sites), TRADE, "grain")
        self.assertIn("supplies:a->b:grain", r["unplaced"])
        self.assertTrue(all(not f.parts for f in r["flows"]))

    def test_domestic_link_is_not_trade(self):
        sites = SITES + "- {material: meal, facility: a-us2}\n"
        r = flows(atlas("- {from: a-us, to: a-us2, material: grain, captive: true}", sites), TRADE, "grain")
        self.assertEqual(r["domestic"], ["supplies:a-us->a-us2:grain"])

    def test_partner_file_checks(self):
        ds = atlas().ds
        rel = TradeRelease(hs="100199", period="2024", source="s1", scope="partners",
                           rows=[TradeRow(value=1.0, country="US"),
                                 TradeRow(value=1.0, country="US", partner="US")])
        errs = check_release(rel, ds, "w", "100199", "2024.yaml")
        self.assertTrue(any("2024-partners.yaml" in e for e in errs), errs)
        self.assertTrue(any("needs country (exporter) and partner" in e for e in errs), errs)
        self.assertTrue(any("can't export to itself" in e for e in errs), errs)
        world = TradeRelease(hs="100199", period="2024", source="s1",
                             rows=[TradeRow(value=1.0, country="US", partner="JP")])
        self.assertTrue(any("only for partners files" in e
                            for e in check_release(world, ds, "w", "100199", "2024.yaml")))


class TestRealFlows(unittest.TestCase):
    def test_partner_files_load_and_fill_russia_from_mirror_data(self):
        from atlas.load import load
        from atlas.trade import load_trade
        ds = load()
        trade, errors = load_trade(ds, scope="partners")
        self.assertEqual(errors, [])
        r = flows(Atlas(ds), trade, "wheat")
        self.assertTrue(r["period"])
        russian = [f for f in r["flows"] if f.exporter == "RU"]
        self.assertTrue(russian and all(f.mirror for f in russian))   # Russia doesn't report


if __name__ == "__main__":
    unittest.main()
