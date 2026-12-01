"""Shock events and their computed impact. See docs/model/events.md."""
import copy
import json
import unittest

from atlas.events import _parse, check_event, load_events
from atlas.graph import Atlas
from atlas.impact import impact
from atlas.load import load

DS = load()
EVENTS, ERRORS = load_events(DS)


def event(**over):
    """A small valid event against the real dataset, with fields overridden."""
    raw = {"id": "test-event", "name": "Test", "start": "2024-01-01", "status": "settled",
           "footprints": [{"kind": "entities", "entities": ["tsmc-fab18-tainan"]}]}
    raw.update(over)
    errors = []
    ev = _parse(copy.deepcopy(raw), "test", errors)
    return ev, errors + (check_event(ev, DS, "test") if ev else [])


def tier0(low, high, **kw):
    return dict({"low": low, "high": high, "tier": 0, "source": "reuters-ukraine-neon-2022",
                 "quote": "q"}, **kw)


class TestEventFiles(unittest.TestCase):
    def test_all_events_load_clean(self):
        self.assertEqual(ERRORS, [])
        self.assertIn("hualien-earthquake-2024", EVENTS)


class TestEventChecks(unittest.TestCase):
    def assertError(self, fragment, **over):
        _, errs = event(**over)
        self.assertTrue(any(fragment in e for e in errs), errs)

    def test_valid_event(self):
        self.assertEqual(event()[1], [])

    def test_tier0_needs_source_and_quote(self):
        self.assertError("needs a source and a quote", footprints=[{
            "kind": "entities", "entities": ["tsmc"],
            "capacity_loss": {"low": 0, "high": 1, "tier": 0, "source": "reuters-ukraine-neon-2022"}}])

    def test_tier3_needs_reason(self):
        self.assertError("needs a reason", footprints=[{
            "kind": "entities", "entities": ["tsmc"],
            "capacity_loss": {"low": 0, "high": 1, "tier": 3}}])

    def test_code_tiers_cant_be_written(self):
        self.assertError("set by code", footprints=[{
            "kind": "entities", "entities": ["tsmc"], "capacity_loss": tier0(0, 1, tier=1)}])

    def test_planned_kinds_rejected(self):
        self.assertError("isn't built yet", footprints=[{"kind": "flows"}])

    def test_unknown_references(self):
        self.assertError("isn't a known company, facility or site",
                         footprints=[{"kind": "entities", "entities": ["nobody"]}])
        self.assertError("isn't a known material",
                         footprints=[{"kind": "materials", "materials": ["unobtainium"]}])

    def test_range_bounds(self):
        self.assertError("low is above high", footprints=[{
            "kind": "entities", "entities": ["tsmc"], "capacity_loss": tier0(0.5, 0.2)}])
        self.assertError("must be within", footprints=[{
            "kind": "entities", "entities": ["tsmc"], "capacity_loss": tier0(0, 1.5)}])

    def test_share_of_world_needs_one_material(self):
        self.assertError("exactly one material", footprints=[{
            "kind": "countries", "countries": ["UA"], "share_of_world": tier0(0.1, 0.2)}])

    def test_unknown_field(self):
        self.assertError("unknown field", severity="high")


class TestImpact(unittest.TestCase):
    def run_event(self, eid, **kw):
        return impact(EVENTS[eid], Atlas(DS, kw.pop("as_of", None)), **kw)

    def material(self, r, pid):
        return next(p for p in r["materials"] if p["material"] == pid)

    def test_earthquake_hits_taiwan_fabs(self):
        r = self.run_event("hualien-earthquake-2024")
        self.assertTrue(r["exposed"])
        le = self.material(r, "leading-edge-logic-wafer")
        self.assertEqual({s["facility"] for s in le["sites"]},
                         {"tsmc-fab18-tainan", "tsmc-fab15-taichung", "tsmc-fab20-hsinchu"})
        w = le["world_supply_lost"]
        # TSMC's plant split is unknown, so the high end is its unplaced share times
        # the stated 30% loss, and the low end is the stated 0%.
        # Shares as they stood when the quake hit: impact looks at the graph `at` the start.
        tsmc = next(s for s in Atlas(DS, at="2024-04-03").sites("leading-edge-logic-wafer")
                    if s["id"] == "leading-edge-logic-wafer@tsmc")
        self.assertEqual(w["low"], 0.0)
        self.assertAlmostEqual(w["high"], round(tsmc["share"] * 0.3, 4))
        self.assertEqual((le["recovery_days"]["low"], le["recovery_days"]["high"]), (0.4, 3))
        self.assertIn("notebook-cpu", [d["material"] for d in le["downstream"]])
        self.assertEqual({b["buyer"] for b in le["buyers"]}, {"amd", "intel"})

    def buyer_with(self, as_of=None, **timing):
        """The TSMC -> AMD buyer row after the earthquake, with timing set on the edge."""
        from atlas.model import Quantity
        ds = copy.deepcopy(DS)
        edge = next(e for e in ds.edges if e.id == "supplies:tsmc->amd:leading-edge-logic-wafer")
        edge.lead_time_days, edge.buffer_days, edge.shipment_interval_days = [], [], []
        for k, v in timing.items():
            setattr(edge, k, [Quantity(v, "days", estimated=True)])
        r = impact(EVENTS["hualien-earthquake-2024"], Atlas(ds, as_of=as_of))
        return next(b for b in self.material(r, "leading-edge-logic-wafer")["buyers"]
                    if b["buyer"] == "amd")

    def test_felt_unknown_without_timing(self):
        b = self.buyer_with()
        self.assertIsNone(b["felt_after_days"])
        self.assertEqual(b["missing"], ["lead_time_days", "buffer_days or shipment_interval_days"])

    def test_felt_is_lead_plus_buffer(self):
        f = self.buyer_with(lead_time_days=3, buffer_days=60, shipment_interval_days=7)["felt_after_days"]
        self.assertEqual((f["low"], f["high"], f["from"], f["estimated"]), (63, 63, "buffer", True))

    def test_felt_range_from_shipment_interval(self):
        # Shipments every 180 days: the buyer could be just about to receive one, or
        # have just received one, so the shock lands anywhere in that window.
        f = self.buyer_with(lead_time_days=35, shipment_interval_days=180)["felt_after_days"]
        self.assertEqual((f["low"], f["high"], f["from"]), (35, 215, "shipment interval"))

    def test_felt_from_real_data_respects_as_of(self):
        amd = lambda r: next(b for b in self.material(r, "leading-edge-logic-wafer")["buyers"]
                             if b["buyer"] == "amd")
        # Today: 3 days by air plus AMD's latest inventory days (FY2025 10-K).
        f = amd(self.run_event("hualien-earthquake-2024"))["felt_after_days"]
        self.assertEqual((f["low"], f["high"], f["sources"]), (168, 168, ["amd-10k-2025"]))
        # In mid-2025 the FY2025 10-K wasn't out, so the FY2024 figure is used.
        f = amd(self.run_event("hualien-earthquake-2024", as_of="2025-06-01"))["felt_after_days"]
        self.assertEqual((f["low"], f["sources"]), (163, ["amd-10k-2024"]))

    def test_hit_with_no_stated_loss_counts_fully_at_high_end(self):
        r = self.run_event("hualien-earthquake-2024")
        dram = self.material(r, "dram")
        self.assertEqual(dram["world_supply_lost"]["low"], 0.0)
        # No stated loss, so every hit site counts in full: placed shares plus the
        # unplaced share of companies whose plant split isn't known.
        w = dram["world_supply_lost"]
        placed = sum(s["share"] for s in dram["sites"] if s["share"] is not None)
        self.assertAlmostEqual(w["high"], round(placed + w["unplaced_share_in_high"], 4), places=3)
        self.assertGreater(w["high"], 0.1)
        self.assertEqual(len(dram["sites_with_unknown_loss"]), len(dram["sites"]))

    def test_stated_share_when_graph_has_no_producers(self):
        r = self.run_event("ukraine-neon-2022")
        neon = self.material(r, "neon-gas")
        w = neon["world_supply_lost"]
        self.assertEqual((w["low"], w["high"], w["tier"]), (0.45, 0.54, 0))
        self.assertEqual(neon["substitution"]["stated_days"]["low"], 270)
        self.assertEqual(len(r["out_of_model"]), 2)

    def test_no_material_exposure_is_a_result(self):
        r = self.run_event("renesas-naka-fire-2021")
        self.assertFalse(r["exposed"])
        self.assertEqual(r["materials"], [])
        self.assertEqual(len(r["out_of_model"]), 1)

    def test_as_of_hides_numbers_not_yet_published(self):
        # Full recovery was reported on 5 April; on 4 April nobody knew.
        r = self.run_event("hualien-earthquake-2024", as_of="2024-04-04")
        self.assertIsNone(self.material(r, "leading-edge-logic-wafer")["recovery_days"])

    def test_as_of_hides_claims_and_stated_shares_too(self):
        # The neon story ran on 11 March 2022. Before it, only trade data is left:
        # Ukraine's 2020 exports of HS 280429 (its 2021 numbers came out 26 March).
        r = self.run_event("ukraine-neon-2022", as_of="2022-03-01")
        self.assertEqual(r["claims"], [])
        neon = self.material(r, "neon-gas")
        self.assertEqual(neon["stated"], [])
        self.assertEqual(neon["world_supply_lost"]["tier"], 2)
        self.assertEqual(neon["trade"][0]["period"], "2020")

    def test_max_tier_hides_reasoned_numbers(self):
        ev, errs = event(footprints=[{
            "kind": "entities", "entities": ["tsmc-fab18-tainan"],
            "capacity_loss": {"low": 0.5, "high": 0.5, "tier": 3, "reason": "test"}}])
        self.assertEqual(errs, [])
        site = lambda r: self.material(r, "leading-edge-logic-wafer")["sites"][0]
        self.assertEqual(site(impact(ev, Atlas(DS), max_tier=3))["loss"]["high"], 0.5)
        self.assertIsNone(site(impact(ev, Atlas(DS), max_tier=2))["loss"])

    def test_same_files_same_answer(self):
        a = json.dumps(self.run_event("hualien-earthquake-2024"), sort_keys=True)
        b = json.dumps(self.run_event("hualien-earthquake-2024"), sort_keys=True)
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
