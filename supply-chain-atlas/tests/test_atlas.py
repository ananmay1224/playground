"""Run: .venv/bin/python -m unittest discover tests"""
import os
import tempfile
import textwrap
import unittest

import yaml

from atlas.graph import Atlas, period_start
from atlas.load import load

SOURCES = """
- {id: s1, title: t, url: u, publisher: p, published: 2025-06-01, retrieved: 2026-01-01}
- {id: s2, title: t, url: u, publisher: p, published: 2026-02-01, retrieved: 2026-03-01}
"""
MATERIALS = """
- {id: chip, name: Chip}
- {id: wafer, name: Wafer}
"""
COMPANIES = """
- {id: a, name: A}
- {id: b, name: B}
"""
COUNTRIES = """
- {id: TW, name: Taiwan}
- {id: US, name: United States}
- {id: JP, name: Japan}
"""


def make(sites, materials=MATERIALS, files=None, companies=COMPANIES):
    """A dataset in a temp dir, in the data/ layout. `sites` is a YAML list of
    production sites, each naming its `material`; they go to sites/<material>.yaml.
    `materials` and `companies` are YAML lists, written one file per id. `files`
    adds or replaces any other file by its path under data/."""
    d = tempfile.mkdtemp()
    out = {"sources.yaml": SOURCES, "places/countries.yaml": COUNTRIES}
    for kind, text in (("materials", materials), ("companies", companies)):
        for n in yaml.safe_load(textwrap.dedent(text)) or []:
            out["{}/{}.yaml".format(kind, n["id"])] = yaml.safe_dump(n)
    by_material = {}
    for s in yaml.safe_load(textwrap.dedent(sites)) or []:
        by_material.setdefault(s["material"], []).append(s)
    for m, rows in by_material.items():
        out["sites/{}.yaml".format(m)] = yaml.safe_dump(rows)
    out.update(files or {})
    for path, text in out.items():
        full = os.path.join(d, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as f:
            f.write(textwrap.dedent(text))
    return load(d)


class TestValidation(unittest.TestCase):
    def test_real_data_is_clean(self):
        self.assertEqual(load().errors, [])

    def test_number_without_source_is_an_error(self):
        ds = make("- {company: a, material: chip, shares: {value: 0.5, basis: revenue, denominator: x}}")
        self.assertTrue(any("no source" in e for e in ds.errors), ds.errors)

    def test_estimated_number_may_skip_source(self):
        ds = make("- {company: a, material: chip, shares: {value: 0.5, basis: revenue, denominator: x, estimated: true}}")
        self.assertEqual(ds.errors, [])

    def test_shares_over_100_percent(self):
        ds = make("""
        - {company: a, material: chip, shares: {value: 0.7, basis: revenue, denominator: x, period: 2025-Q1, source: s1}}
        - {company: b, material: chip, shares: {value: 0.6, basis: revenue, denominator: x, period: 2025-Q1, source: s1}}
        """)
        self.assertTrue(any("add up to" in e for e in ds.errors), ds.errors)

    def test_shares_on_different_denominators_dont_sum(self):
        ds = make("""
        - {company: a, material: chip, shares: {value: 0.7, basis: revenue, denominator: x, source: s1}}
        - {company: b, material: chip, shares: {value: 0.6, basis: units, denominator: y, source: s1}}
        """)
        self.assertEqual(ds.errors, [])

    def test_wrong_node_kind(self):
        ds = make("[]", files={"edges/supplies.yaml": "- {from: chip, to: a, material: chip}"})
        self.assertTrue(any("expected company/facility/site" in e for e in ds.errors), ds.errors)

    def test_field_not_allowed_on_edge_type(self):
        ds = make("[]", files={"edges/input_of.yaml":
                               "- {from: wafer, to: chip, lead_time_days: {value: 3, estimated: true}}"})
        self.assertTrue(any("not allowed" in e for e in ds.errors), ds.errors)

    def test_site_needs_a_maker_or_place(self):
        ds = make("- {material: chip, confidence: high}")
        self.assertTrue(any("needs a company, a facility or a country" in e for e in ds.errors), ds.errors)

    def test_site_company_must_run_the_facility(self):
        ds = make("- {company: b, facility: a-1, material: chip}", files=FACILITIES)
        self.assertTrue(any("doesn't operate 'a-1'" in e for e in ds.errors), ds.errors)

    def test_joint_venture_partner_gets_its_own_site(self):
        ds = make("""
        - {facility: j-1, material: chip}
        - {company: b, facility: j-1, material: chip}
        """, files={"facilities.yaml": "- {id: j-1, name: J1, operators: [{company: a, share: 0.5}, {company: b, share: 0.5}]}"})
        self.assertEqual(ds.errors, [])
        rows = {r.company: r.facilities for r in Atlas(ds).producers("chip")}
        self.assertEqual(rows, {"a": ["j-1"], "b": ["j-1"]})

    def test_operator_shares_over_100_percent(self):
        ds = make("[]", files={"facilities.yaml":
                               "- {id: j-1, name: J1, operators: [{company: a, share: 0.7}, {company: b, share: 0.6}]}"})
        self.assertTrue(any("add up to" in e for e in ds.errors), ds.errors)

    def test_country_must_be_listed(self):
        ds = make("- {material: chip, country: FR}")
        self.assertTrue(any("isn't in places/countries.yaml" in e for e in ds.errors), ds.errors)

    def test_sector_site_stands_for_a_country(self):
        atlas = Atlas(make("""
        - {material: chip, country: TW, shares: {value: 0.4, basis: volume, denominator: x, source: s1}}
        """))
        [site] = atlas.sites("chip")
        self.assertTrue(site["sector"])
        self.assertEqual((site["id"], site["country"], site["share"]), ("chip@TW", "TW", 0.4))
        self.assertAlmostEqual(atlas.country_shares("chip")["TW"]["low"], 0.4)

    def test_known_for_is_derived_from_sites(self):
        ds = make("- {company: a, material: chip}", companies="""
        - {id: a, name: A, known_for: [wafer]}
        - {id: b, name: B, known_for: [chip]}
        """)
        self.assertEqual(ds.errors, [])
        atlas = Atlas(ds)
        self.assertEqual(atlas.known_for("a"), [{"material": "chip", "verified": True},
                                                {"material": "wafer", "verified": False}])
        bad = make("- {company: a, material: chip}", companies="- {id: a, name: A, known_for: [chip]}")
        self.assertTrue(any("already shown by its sites" in e for e in bad.errors), bad.errors)

    def test_supplies_from_a_site_must_be_its_material(self):
        ds = make("- {company: a, material: wafer}",
                  files={"edges/supplies.yaml": "- {from: wafer@a, to: b, material: chip}"})
        self.assertTrue(any("makes 'wafer', not 'chip'" in e for e in ds.errors), ds.errors)

    def supplies(self, edge):
        return make("[]", files={"edges/supplies.yaml": edge})

    def test_timing_fields_default_to_days(self):
        ds = self.supplies("- {from: a, to: b, material: chip, lead_time_days: {value: 30, estimated: true},"
                           " shipment_interval_days: {value: 7, source: s1}}")
        self.assertEqual(ds.errors, [])
        e = ds.edges[0]
        self.assertEqual((e.lead_time_days[0].unit, e.shipment_interval_days[0].value), ("days", 7))

    def test_timing_needs_an_observation(self):
        ds = self.supplies("- {from: a, to: b, material: chip, lead_time_days: 30}")
        self.assertTrue(any("not a bare number" in e for e in ds.errors), ds.errors)

    def test_timing_unit_must_be_days(self):
        ds = self.supplies("- {from: a, to: b, material: chip, buffer_days: {value: 2, unit: weeks, source: s1}}")
        self.assertTrue(any("unit must be days" in e for e in ds.errors), ds.errors)

    def test_shipment_interval_must_be_positive(self):
        ds = self.supplies("- {from: a, to: b, material: chip, shipment_interval_days: {value: 0, source: s1}}")
        self.assertTrue(any("isn't a valid" in e for e in ds.errors), ds.errors)

    def test_bom_cycle(self):
        ds = make("[]", files={"edges/input_of.yaml": """
        - {from: chip, to: wafer}
        - {from: wafer, to: chip}
        """})
        self.assertTrue(any("cycle" in e for e in ds.errors), ds.errors)



class TestExportTiming(unittest.TestCase):
    def test_supply_timing_exports_newest_numbers(self):
        from atlas.export import build
        ds = make("[]", files={"edges/supplies.yaml": """
        - from: a
          to: b
          material: chip
          transport: {mode: sea}
          lead_time_days: {value: 35, estimated: true}
          buffer_days:
            - {value: 90, period: "2024", source: s1}
            - {value: 80, period: "2025", source: s2}
        """})
        self.assertEqual(ds.errors, [])
        t = build(ds)["supplies"]["supplies:a->b:chip"]["timing"]
        self.assertEqual(t["mode"], "sea")
        self.assertEqual((t["lead_time_days"]["value"], t["lead_time_days"]["estimated"]), (35, True))
        self.assertEqual((t["buffer_days"]["value"], t["buffer_days"]["period"]), (80, "2025"))
        self.assertIsNone(t["shipment_interval_days"])

FACILITIES = {"facilities.yaml": """
- {id: a-1, name: A1, operators: [{company: a}]}
- {id: a-2, name: A2, operators: [{company: a}]}
"""}


class TestFacilityRollup(unittest.TestCase):
    def test_facility_shares_sum_to_company(self):
        ds = make("""
        - {facility: a-1, material: chip, shares: {value: 0.2, basis: capacity, denominator: x, period: 2025, source: s1}}
        - {facility: a-2, material: chip, shares: {value: 0.3, basis: capacity, denominator: x, period: 2025, source: s1}}
        """, files=FACILITIES)
        self.assertEqual(ds.errors, [])
        [row] = Atlas(ds).producers("chip")
        self.assertEqual(row.company, "a")
        self.assertAlmostEqual(row.share.value, 0.5)
        self.assertEqual(sorted(row.facilities), ["a-1", "a-2"])

    def test_same_number_at_both_levels_is_an_error(self):
        ds = make("""
        - {company: a, material: chip, shares: {value: 0.5, basis: capacity, denominator: x, period: 2025, source: s1}}
        - {facility: a-1, material: chip, shares: {value: 0.2, basis: capacity, denominator: x, period: 2025, source: s1}}
        """, files=FACILITIES)
        self.assertTrue(any("counted twice" in e for e in ds.errors), ds.errors)

    def test_company_share_for_another_period_is_fine(self):
        ds = make("""
        - {company: a, material: chip, shares: {value: 0.5, basis: capacity, denominator: x, period: 2024, source: s1}}
        - {facility: a-1, material: chip, shares: {value: 0.2, basis: capacity, denominator: x, period: 2025, source: s1}}
        """, files=FACILITIES)
        self.assertEqual(ds.errors, [])


class TestCaptive(unittest.TestCase):
    def test_self_supply_needs_captive(self):
        ds = make("[]", files=dict(FACILITIES, **{
            "edges/supplies.yaml": "- {from: a-1, to: a, material: chip}"}))
        self.assertTrue(any("captive: true" in e for e in ds.errors), ds.errors)

    def test_captive_across_companies_is_an_error(self):
        ds = make("[]", files={
            "edges/supplies.yaml": "- {from: a, to: b, material: chip, captive: true}"})
        self.assertTrue(any("within one company" in e for e in ds.errors), ds.errors)


class TestParentFallback(unittest.TestCase):
    MATERIALS = """
    - {id: wafer, name: Wafer}
    - {id: chip, name: Chip, parent: wafer}
    """

    def test_falls_back_to_parent_for_known_makers_only(self):
        ds = make("""
        - {company: a, material: wafer, shares: {value: 0.6, basis: revenue, denominator: x, source: s1}}
        - {company: b, material: wafer, shares: {value: 0.3, basis: revenue, denominator: x, source: s1}}
        - {company: a, material: chip}
        """, materials=self.MATERIALS)
        self.assertEqual(ds.errors, [])
        c = Atlas(ds).concentration("chip")
        self.assertEqual(c["via"], "wafer")
        self.assertEqual(c["top"], "a")
        self.assertAlmostEqual(c["coverage"], 0.6)   # b doesn't make chips

    def test_unknown_parent_is_an_error(self):
        ds = make("[]", materials="- {id: chip, name: Chip, parent: nope}")
        self.assertTrue(any("parent 'nope'" in e for e in ds.errors), ds.errors)


class TestAsOf(unittest.TestCase):
    SITES = """
    - company: a
      material: chip
      shares:
        - {value: 0.6, basis: revenue, denominator: x, period: 2025-Q1, source: s1}
        - {value: 0.8, basis: revenue, denominator: x, period: 2025-Q4, source: s2}
    """

    def test_latest_share_wins_without_as_of(self):
        c = Atlas(make(self.SITES)).concentration("chip")
        self.assertEqual(c["top_share"], 0.8)

    def test_as_of_hides_later_publications(self):
        c = Atlas(make(self.SITES), as_of="2025-12-31").concentration("chip")
        self.assertEqual(c["top_share"], 0.6)

    def test_period_start(self):
        self.assertEqual(period_start("2025-Q4"), "2025-10-01")
        self.assertEqual(period_start("2025"), "2025-01-01")
        self.assertEqual(period_start("2025-03"), "2025-03-01")


if __name__ == "__main__":
    unittest.main()


class TestExportEvents(unittest.TestCase):
    """News for the landing page and per-cut-off impact for the backtest page."""
    @classmethod
    def setUpClass(cls):
        from atlas.export import events_export
        cls.ds = load()
        cls.news, cls.events = events_export(cls.ds)

    def test_news_is_newest_first_and_reviewed(self):
        starts = [n["start"] for n in self.news]
        self.assertEqual(starts, sorted(starts, reverse=True))
        self.assertTrue(all(n["reviewed"] for n in self.news))
        self.assertEqual({n["id"] for n in self.news}, set(self.events))

    def test_cutoffs_start_on_the_day_and_end_with_everything(self):
        for eid, ev in self.events.items():
            n = next(x for x in self.news if x["id"] == eid)
            self.assertEqual(ev["cutoffs"][0]["as_of"], n["start"])
            self.assertIsNone(ev["cutoffs"][-1]["as_of"])
            self.assertFalse(ev["cutoffs"][0]["same_as_previous"])

    def test_cutoff_hides_evidence_published_later(self):
        # TSMC's "70% of tools recovered" came out the day after the Hualien quake, so
        # on the day the loss at its fabs is unknown and the high end is wider.
        cs = self.events["hualien-earthquake-2024"]["cutoffs"]
        then = {m["material"]: m for m in cs[0]["impact"]["materials"]}
        now = {m["material"]: m for m in cs[-1]["impact"]["materials"]}
        w = "leading-edge-logic-wafer"
        self.assertGreater(then[w]["world_supply_lost"]["high"], now[w]["world_supply_lost"]["high"])

    def test_unreviewed_draft_is_flagged(self):
        from atlas.events import Event
        from atlas.export import news_item
        ev = Event(id="fake-draft", name="Fake", start="2026-12-20", footprints=[])
        r = {"exposed": False, "materials": [], "out_of_model": []}
        item = news_item(self.ds, ev, r, reviewed=False)
        self.assertFalse(item["reviewed"])
        self.assertEqual(item["impact"]["hit"], 0)


class TestExport(unittest.TestCase):
    def test_web_data_is_current(self):
        from atlas.export import DATA_JS, render
        with open(DATA_JS) as f:
            self.assertEqual(f.read(), render(load()),
                             "web/data.js is stale: run `python -m atlas export`")


class TestSites(unittest.TestCase):
    def make(self, plant_sites):
        return Atlas(make("""
        - {company: a, material: chip, shares: {value: 0.4, basis: revenue, denominator: x, period: 2025, source: s1}}
        """ + plant_sites, files=FACILITIES))

    def test_company_without_plants_is_a_placeholder(self):
        [site] = self.make("").sites("chip")
        self.assertTrue(site["placeholder"])
        self.assertAlmostEqual(site["share"], 0.4)

    def test_share_of_company_splits_and_leaves_remainder(self):
        sites = {s["id"]: s for s in self.make("""
        - {facility: a-1, material: chip, share_of_company: {value: 0.25, basis: volume, denominator: y, source: s1}}
        - {facility: a-2, material: chip}
        """).sites("chip")}
        self.assertAlmostEqual(sites["chip@a-1"]["share"], 0.1)
        self.assertIsNone(sites["chip@a-2"]["share"])
        self.assertAlmostEqual(sites["chip@a"]["share"], 0.3)
        self.assertEqual(sites["chip@a"]["unsplit_plants"], ["a-2"])

    def test_capacity_split_when_every_plant_has_capacity(self):
        sites = {s["id"]: s for s in self.make("""
        - {facility: a-1, material: chip, capacity: {value: 300, unit: wafers/month, source: s1}}
        - {facility: a-2, material: chip, capacity: {value: 100, unit: wafers/month, source: s1}}
        """).sites("chip")}
        self.assertAlmostEqual(sites["chip@a-1"]["share"], 0.3)
        self.assertAlmostEqual(sites["chip@a-2"]["share"], 0.1)
        self.assertNotIn("chip@a", sites)   # fully allocated, no placeholder

    def test_plant_fractions_over_100_percent_is_an_error(self):
        ds = make("""
        - {facility: a-1, material: chip, share_of_company: {value: 0.7, basis: volume, denominator: y, source: s1}}
        - {facility: a-2, material: chip, share_of_company: {value: 0.6, basis: volume, denominator: y, source: s1}}
        """, files=FACILITIES)
        self.assertTrue(any("share_of_company" in e for e in ds.errors), ds.errors)


class TestCountries(unittest.TestCase):
    PLANTS = {"facilities.yaml": """
    - {id: a-1, name: A1, operators: [{company: a}], country: TW}
    - {id: a-2, name: A2, operators: [{company: a}], country: US}
    - {id: b-1, name: B1, operators: [{company: b}], country: JP}
    """}

    def shares(self, sites):
        return Atlas(make(sites, files=self.PLANTS)).country_shares("chip")

    def test_range_is_placed_share_up_to_unplaced_share(self):
        c = self.shares("""
        - {company: a, material: chip, shares: {value: 0.4, basis: revenue, denominator: x, period: 2025, source: s1}}
        - {facility: a-1, material: chip, share_of_company: {value: 0.25, basis: volume, denominator: y, source: s1}}
        - {facility: a-2, material: chip}
        """)
        self.assertAlmostEqual(c["TW"]["low"], 0.1)
        self.assertAlmostEqual(c["TW"]["high"], 0.1)     # the unplaced 0.3 can only be in the US
        self.assertAlmostEqual(c["US"]["low"], 0.0)
        self.assertAlmostEqual(c["US"]["high"], 0.3)

    def test_company_without_share_makes_the_top_unknown(self):
        c = self.shares("""
        - {company: a, material: chip, shares: {value: 0.4, basis: revenue, denominator: x, period: 2025, source: s1}}
        - {facility: a-1, material: chip}
        - {facility: b-1, material: chip}
        """)
        self.assertAlmostEqual(c["TW"]["high"], 0.4)
        self.assertEqual(c["JP"]["low"], 0.0)
        self.assertIsNone(c["JP"]["high"])

    def test_sole_country_needs_every_producer_placed(self):
        one = self.shares("- {facility: a-1, material: chip}")
        self.assertTrue(one["TW"]["sole"])
        self.assertIsNone(one["TW"]["low"])              # no shares at all
        two = self.shares("""
        - {facility: a-1, material: chip}
        - {company: b, material: chip}
        """)
        self.assertFalse(two["TW"]["sole"])              # b's plants are unknown


class TestSiteLinks(unittest.TestCase):
    def test_company_supply_links_every_plant_pair_and_says_so(self):
        atlas = Atlas(make("""
        - {facility: a-1, material: wafer}
        - {facility: b-1, material: chip}
        """, files={"facilities.yaml": """
        - {id: a-1, name: A1, operators: [{company: a}]}
        - {id: b-1, name: B1, operators: [{company: b}]}
        """,
            "edges/input_of.yaml": "- {from: wafer, to: chip}",
            "edges/supplies.yaml": "- {from: a, to: b, material: wafer}"}))
        placed = [l for l in atlas.site_links() if l["to"] == "chip@b-1"]
        self.assertEqual([(l["from"], l["level"]) for l in placed], 
                         [("wafer@a-1", "company"), ("wafer@a", "company")])   # plant + unplaced rest

    def test_real_data_draws_cpu_links(self):
        atlas = Atlas(load())
        sites = {s["id"]: s for p in ("leading-edge-logic-wafer", "notebook-cpu") for s in atlas.sites(p)}
        placed = [l for l in atlas.site_links()
                  if sites[l["from"]]["lat"] is not None and sites[l["to"]]["lat"] is not None]
        self.assertTrue(placed, "no supply link has a location at both ends")
