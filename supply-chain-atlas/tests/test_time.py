"""Time axis, release files, revisions, reconciliation and feeds.
Run: .venv/bin/python -m unittest discover tests"""
import unittest
from datetime import date

from atlas.export import build
from atlas.feeds import due
from atlas.graph import Atlas
from atlas.load import load
from atlas.periods import period_end, quarters, within
from test_atlas import make

# s1 published 2025-06-01, s2 published 2026-02-01 (see test_atlas.SOURCES).
SITES = """
- {company: a, material: chip}
- {company: b, material: chip}
"""


def release(path, body):
    return {"obs/chip/" + path: body}


Q1 = release("2025-Q1.yaml", """
source: s1
period: 2025-Q1
shares: {basis: revenue, denominator: chips}
output: {unit: USD}
rows:
  - {from: a, shares: 0.6, output: 6e+08}
  - {from: b, shares: 0.3, output: 3.0e8}
""")


class TestPeriods(unittest.TestCase):
    def test_period_end(self):
        self.assertEqual(period_end("2025-Q4"), "2025-12-31")
        self.assertEqual(period_end("2024-02"), "2024-02-29")
        self.assertEqual(period_end("2025"), "2025-12-31")

    def test_valid_to_includes_its_whole_period(self):
        self.assertTrue(within("2025-02-28", None, "2025-02"))
        self.assertFalse(within("2025-03-01", None, "2025-02"))
        self.assertTrue(within("2025-10-01", "2025-Q4", None))

    def test_quarters(self):
        self.assertEqual(quarters("2024-Q3", "2025-02-10"), ["2024-Q3", "2024-Q4", "2025-Q1"])


class TestReleaseFiles(unittest.TestCase):
    def test_rows_attach_to_sites_with_file_defaults(self):
        ds = make(SITES, files=Q1)
        self.assertEqual(ds.errors, [])
        [s] = ds.nodes["chip@a"].shares
        self.assertEqual((s.value, s.basis, s.period, s.source), (0.6, "revenue", "2025-Q1", "s1"))
        [o] = ds.nodes["chip@a"].output
        self.assertEqual(o.value, 6e8)   # "6e+08" is a string to PyYAML; the loader converts it

    def test_row_without_site_is_an_error(self):
        ds = make("- {company: a, material: chip}", files=Q1)
        self.assertTrue(any("no site of 'chip' for 'b'" in e for e in ds.errors), ds.errors)

    def test_file_name_must_start_with_period(self):
        ds = make(SITES, files={"obs/chip/wrong.yaml": "period: 2025-Q1\nsource: s1\nrows: []"})
        self.assertTrue(any("must start with its period" in e for e in ds.errors), ds.errors)

    def test_same_number_twice_from_one_source_is_an_error(self):
        extra = dict(Q1, **release("2025-Q1-again.yaml", open_q1_again()))
        ds = make(SITES, files=extra)
        self.assertTrue(any("recorded twice" in e for e in ds.errors), ds.errors)

    def test_real_release_files_load(self):
        ds = load()
        self.assertGreater(len(ds.obs_files), 50)
        self.assertEqual(ds.errors, [])


def open_q1_again():
    return """
source: s1
period: 2025-Q1
shares: {basis: revenue, denominator: chips}
rows:
  - {from: a, shares: 0.6}
"""


REVISED = dict(Q1, **release("2025-Q1-restated.yaml", """
source: s2
period: 2025-Q1
shares: {basis: revenue, denominator: chips}
rows:
  - {from: a, shares: 0.65}
"""))


class TestRevisions(unittest.TestCase):
    def test_newest_publication_wins(self):
        ds = make(SITES, files=REVISED)
        self.assertEqual(ds.errors, [])   # 0.65 + 0.3 is fine; the old 0.6 isn't also counted
        [row] = [r for r in Atlas(ds).producers("chip") if r.company == "a"]
        self.assertEqual(row.share.value, 0.65)

    def test_before_the_revision_the_first_version_shows(self):
        ds = make(SITES, files=REVISED)
        [row] = [r for r in Atlas(ds, as_of="2025-12-31").producers("chip") if r.company == "a"]
        self.assertEqual(row.share.value, 0.6)


class TestTwoTimes(unittest.TestCase):
    def test_at_hides_periods_that_havent_started(self):
        ds = make(SITES, files=Q1)
        self.assertIsNone(Atlas(ds, at="2024-12-31").concentration("chip"))
        self.assertIsNotNone(Atlas(ds, at="2025-03-31").concentration("chip"))

    def test_at_alone_ignores_publication(self):
        # s2 came out in 2026; "what was true" in 2025 still uses it.
        ds = make(SITES, files=REVISED)
        [row] = [r for r in Atlas(ds, at="2025-03-31").producers("chip") if r.company == "a"]
        self.assertEqual(row.share.value, 0.65)

    def test_site_validity(self):
        ds = make("""
        - {company: a, material: chip, valid_to: 2024-Q4}
        - {company: b, material: chip, valid_from: 2025-01}
        """)
        self.assertEqual([r.company for r in Atlas(ds, at="2024-12-31").producers("chip")], ["a"])
        self.assertEqual([r.company for r in Atlas(ds, at="2025-01-15").producers("chip")], ["b"])

    def test_company_validity_hides_its_sites(self):
        ds = make(SITES, companies="""
        - {id: a, name: A, valid_to: 2024}
        - {id: b, name: B}
        """)
        self.assertEqual([r.company for r in Atlas(ds, at="2025-06-30").producers("chip")], ["b"])

    def test_operator_over_time(self):
        ds = make("- {facility: f, material: chip}", files={"facilities.yaml":
            "- {id: f, name: F, operators: [{company: a, valid_to: 2021-12}, {company: b, valid_from: 2022-01}]}"})
        self.assertEqual(ds.errors, [])
        self.assertEqual(Atlas(ds, at="2021-06-30").company_of("f"), "a")
        self.assertEqual(Atlas(ds, at="2022-01-01").company_of("f"), "b")
        self.assertEqual(Atlas(ds).company_of("f"), "b")


class TestReconcile(unittest.TestCase):
    def test_row_that_disagrees_with_the_rest_warns(self):
        ds = make(SITES, files=release("2025-Q1.yaml", """
source: s1
period: 2025-Q1
shares: {basis: revenue, denominator: chips}
output: {unit: USD}
rows:
  - {from: a, shares: 0.6, output: 6.0e8}
  - {from: b, shares: 0.2, output: 3.0e8}
"""))
        self.assertTrue(any("implies a market" in w for w in ds.warnings), ds.warnings)

    def test_listed_shares_vs_stated_coverage(self):
        ds = make(SITES, files=release("2025-Q1.yaml", """
source: s1
period: 2025-Q1
shares: {basis: revenue, denominator: chips}
covers: 0.97
rows:
  - {from: a, shares: 0.6}
  - {from: b, shares: 0.3}
"""))
        self.assertTrue(any("cover 97.0%" in w for w in ds.warnings), ds.warnings)

    def test_big_quarter_to_quarter_jump_warns(self):
        q2 = release("2025-Q2.yaml", """
source: s1
period: 2025-Q2
shares: {basis: revenue, denominator: chips}
rows:
  - {from: a, shares: 0.3}
""")
        ds = make(SITES, files=dict(Q1, **q2))
        self.assertTrue(any("share moves" in w for w in ds.warnings), ds.warnings)


class TestFeeds(unittest.TestCase):
    FEED = {"feeds.yaml": """
- {id: f, publisher: P, title: T, materials: [chip], cadence: quarterly}
""", "sources.yaml": """
- {id: s1, title: t, url: u, publisher: p, published: 2025-05-20, retrieved: 2026-01-01, feed: f}
"""}

    def test_due_uses_the_feeds_own_lag(self):
        ds = make(SITES, files=dict(self.FEED, **Q1))
        self.assertEqual(ds.errors, [])
        [r] = due(ds, date(2025, 6, 1))
        self.assertEqual(r["next"], "2025-Q2")
        self.assertEqual(r["lag_days"], 50)          # 2025-03-31 -> 2025-05-20
        self.assertEqual(r["expected"], "2025-08-19")
        self.assertEqual(r["status"], "upcoming")
        self.assertEqual(due(ds, date(2025, 10, 1))[0]["status"], "overdue")

    def test_unknown_feed_is_an_error(self):
        ds = make(SITES, files={"sources.yaml":
            "- {id: s1, title: t, url: u, publisher: p, published: 2025-05-20, retrieved: 2026-01-01, feed: nope}"})
        self.assertTrue(any("unknown feed" in e for e in ds.errors), ds.errors)


class TestTimeline(unittest.TestCase):
    def test_one_view_per_quarter_per_mode(self):
        d = build(load())
        qs = d["timeline"]["quarters"]
        self.assertEqual(qs[0], "2018-Q4")
        for mode in ("true", "known"):
            self.assertEqual(len(d["timeline"]["modes"][mode]), len(qs))

    def test_known_view_lags_true_view(self):
        # At the end of 2021-Q1 TrendForce's DRAM ranking for that quarter wasn't out yet.
        d = build(load())
        i = d["timeline"]["quarters"].index("2021-Q1")
        true = d["timeline"]["modes"]["true"][i]["products"]["dram"]["concentration"]
        known = d["timeline"]["modes"]["known"][i]["products"]["dram"]["concentration"]
        self.assertEqual(true["period"], "2021-Q1")
        self.assertEqual(known["period"], "2020-Q4")


if __name__ == "__main__":
    unittest.main()
