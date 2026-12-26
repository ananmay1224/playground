"""Ingestion (tools/ingest.py) and review (atlas review), with a fake model client.

No test calls the API or needs a key. Tests that write files work on a copy of data/.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import ingest  # noqa: E402
from atlas import review  # noqa: E402
from atlas.events import load_drafts, load_events  # noqa: E402
from atlas.load import DATA_DIR, load  # noqa: E402

ARTICLE = ("Taiwan Semiconductor Manufacturing Co said on Friday a fire broke out at its Fab 18 "
           "in Tainan, halting part of the plant’s production. The company said about 10% of the "
           "fab’s capacity was affected and that it expected output to resume within two weeks. "
           "Acme Wafer Corp, a nearby supplier, also closed.")


def news_item():
    return ingest.Item(feed="gdelt", id="gdelt:abc123", title="Fire halts part of TSMC's Fab 18 in Tainan",
                       url="https://news.example.com/tsmc-fire", published="2026-12-18",
                       publisher="news.example.com", text=ARTICLE)


def rng(low, high, tier, quote="", reason="", item="a1"):
    return {"low": low, "high": high, "tier": tier, "source_item": item, "quote": quote,
            "reason": reason, "notes": ""}


def answer(**over):
    fp = {"kind": "entities", "area": None, "countries": [], "entities": ["tsmc-fab18-tainan"],
          "materials": [], "notes": "",
          "capacity_loss": rng(0.1, 0.1, 0, quote="about 10% of the fab's capacity was affected"),
          "duration_days": rng(7, 14, 3, reason="The company expects output to resume within two weeks."),
          "substitution_days": None, "share_of_world": None}
    ev = {"name": "Fire at TSMC Fab 18", "label": "factory fire", "start": "2026-12-18", "end": "",
          "footprints": [fp],
          "claims": [{"text": "A fire broke out at Fab 18.", "tier": 0, "source_item": "a1",
                      "quote": "a fire broke out at its Fab 18", "reason": ""}],
          "out_of_model": [], "notes": ""}
    ev.update(over.pop("event", {}))
    out = {"relevant": True, "why": "", "duplicate_of": "", "event": ev}
    out.update(over)
    return out


class FakeClient:
    """Stands in for anthropic.Anthropic(): records requests, returns canned answers."""

    def __init__(self, answers):
        self.answers, self.calls = list(answers), []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kw):
        self.calls.append(kw)
        text = json.dumps(self.answers.pop(0))
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=text)],
                               usage=SimpleNamespace(input_tokens=1000, output_tokens=200,
                                                     cache_read_input_tokens=0))


class WithCopy(unittest.TestCase):
    """A scratch copy of data/ per test."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.data = os.path.join(self.tmp, "data")
        shutil.copytree(DATA_DIR, self.data)
        shutil.rmtree(os.path.join(self.data, "events", "drafts"), ignore_errors=True)
        shutil.rmtree(os.path.join(self.data, "ingest"), ignore_errors=True)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def args(self, *more):
        return ingest.parse_args(["--data-dir", self.data, "--today", "2026-12-20"] + list(more))

    def run_ingest(self, items, client=None, *more):
        lines = []
        stats = ingest.run(self.args(*more), client=client, items=items, out=lines.append)
        return stats, lines


class TestPrefilter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = ingest.Store(load())

    def test_company_and_shock(self):
        m = self.store.text_matches("Fire at TSMC fab halts output")
        self.assertIn("tsmc", m["company"])
        self.assertIn("fire", m["shock"])
        self.assertTrue(ingest.news_passes(m))

    def test_country_needs_a_shock_term(self):
        self.assertTrue(ingest.news_passes(self.store.text_matches("Drought spreads across Brazil")))
        self.assertFalse(ingest.news_passes(self.store.text_matches("Brazil holds an election")))

    def test_short_names_match_case_and_whole_words(self):
        self.assertNotIn("amd", self.store.text_matches("amd is a word here")["company"])
        self.assertNotIn("vis", self.store.text_matches("a visit to the plant")["company"])
        self.assertIn("amd", self.store.text_matches("AMD said")["company"])

    def test_hazard_circle_finds_plants(self):
        quake = ingest.Item(feed="usgs", id="usgs:x", title="M 7.4", url="", published="2024-04-03",
                            lat=23.8356, lon=121.5976, radius_km=170)
        self.assertIn("tsmc-fab18-tainan", ingest.hazard_matches(quake, self.store)["facilities"])
        far = ingest.Item(feed="usgs", id="usgs:y", title="M 7", url="", published="2024-04-03",
                          lat=-50.0, lon=-120.0, radius_km=170)
        self.assertEqual(ingest.hazard_matches(far, self.store), {"facilities": [], "countries": []})

    def test_country_hazard_keeps_countries_with_sites(self):
        dr = ingest.Item(feed="gdacs", id="gdacs:DR-1", title="Drought", url="", published="2026-05-01",
                         countries=["BR", "AW"])
        self.assertEqual(ingest.hazard_matches(dr, self.store)["countries"], ["BR"])

    def test_gdelt_queries_fit_and_articles_parse(self):
        qs = ingest.gdelt_queries(self.store)
        self.assertTrue(qs)
        self.assertTrue(all(len(q) <= ingest.GDELT_MAX_QUERY for q in qs), [len(q) for q in qs])
        body = (b'{"articles": [ { "url": "https://ex.com/a", "title": "Fire at TSMC fab", "seendate": '
                b'"20261221T231500Z", "domain": "ex.com", "language": "English" },{ "url": "https://ex.com/a", '
                b'"title": "Fire at TSMC fab", "seendate": "20261221T231500Z", "domain": "ex.com" }] }')
        real = ingest.get
        ingest.get = lambda url, **kw: body if "gdeltproject" in url else b"{}"
        try:
            items = ingest.fetch_gdelt(self.store, 3)
        finally:
            ingest.get = real
        self.assertEqual(len(items), 1)                     # same URL from several queries: once
        self.assertEqual(items[0].published, "2026-12-21")
        self.assertEqual(items[0].publisher, "ex.com")

    def test_article_text_keeps_paragraphs(self):
        page = (b"<html><script>var x=1</script><nav><p>Menu</p></nav><p>First &amp; real.</p>"
                b"<p>Second " + b"word " * 80 + b"</p></html>")
        text = ingest.article_text(page)
        self.assertTrue(text.startswith("First & real."))
        self.assertNotIn("Menu", text)
        self.assertNotIn("var x", text)

    def test_quake_radius_grows_with_magnitude(self):
        self.assertLess(ingest._eq_radius(6.2, 10), ingest._eq_radius(7.4, 10))
        self.assertLess(ingest._eq_radius(7.4, 100), ingest._eq_radius(7.4, 10))


class TestModelAnswerChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = load()
        cls.store = ingest.Store(cls.ds)

    def draft(self, ans):
        return ingest.news_draft(ans, news_item(), "a1", self.store, set(), "2026-12-20",
                                 "2026-12-20T00:00:00+00:00", "test-model")

    def test_good_answer_validates(self):
        raw, outcome, checks = self.draft(answer())
        self.assertEqual(outcome, "drafted")
        self.assertEqual(ingest.validate_draft(raw, self.ds), [])
        fp = raw["footprints"][0]
        self.assertEqual(fp["capacity_loss"]["tier"], 0)        # curly apostrophe still matches
        self.assertEqual(fp["capacity_loss"]["source"], raw["sources"][0])
        self.assertEqual(raw["drafted"]["model"], "test-model")
        self.assertEqual(raw["drafted"]["sources"][0]["url"], "https://news.example.com/tsmc-fire")

    def test_made_up_quote_is_downgraded_when_reasoned(self):
        ans = answer()
        ans["event"]["footprints"][0]["capacity_loss"] = rng(
            0.1, 0.2, 0, quote="output fell by a fifth", reason="The article says part of the plant stopped.")
        raw, _, checks = self.draft(ans)
        cl = raw["footprints"][0]["capacity_loss"]
        self.assertEqual(cl["tier"], 3)
        self.assertNotIn("quote", cl)
        self.assertTrue(any("tier 0 -> 3" in c for c in checks))

    def test_made_up_quote_without_reason_is_dropped(self):
        ans = answer()
        ans["event"]["claims"][0]["quote"] = "the whole fab burned down"
        raw, _, checks = self.draft(ans)
        self.assertNotIn("claims", raw)
        self.assertTrue(any("quote not found" in c for c in checks))
        self.assertEqual(raw["drafted"]["checks"], checks)

    def test_code_only_tiers_are_dropped(self):
        ans = answer()
        ans["event"]["footprints"][0]["capacity_loss"]["tier"] = 1
        ans["event"]["footprints"][0]["duration_days"]["reason"] = ""
        raw, _, checks = self.draft(ans)
        fp = raw["footprints"][0]
        self.assertNotIn("capacity_loss", fp)
        self.assertNotIn("duration_days", fp)
        self.assertTrue(any("tier 1 isn't allowed" in c for c in checks))
        self.assertTrue(any("tier 3 with no reason" in c for c in checks))

    def test_quote_cited_to_another_item_is_not_reported(self):
        ans = answer()
        ans["event"]["claims"][0]["source_item"] = "a9"
        raw, _, checks = self.draft(ans)
        self.assertNotIn("claims", raw)
        self.assertTrue(any("unknown source item" in c for c in checks))

    def test_names_resolve_and_unknowns_go_out_of_model(self):
        ans = answer()
        fp = ans["event"]["footprints"][0]
        fp["entities"] = ["TSMC", "Acme Wafer Corp"]
        fp["materials"] = ["Neon gas"]
        raw, _, checks = self.draft(ans)
        fp = raw["footprints"][0]
        self.assertEqual(fp["entities"], ["tsmc"])
        self.assertEqual(fp["materials"], ["neon-gas"])
        self.assertEqual(raw["out_of_model"][0]["name"], "Acme Wafer Corp")
        self.assertTrue(any("resolved to tsmc" in c for c in checks))

    def test_nothing_in_the_atlas_is_not_a_draft(self):
        ans = answer()
        ans["event"]["footprints"][0]["entities"] = ["Acme Wafer Corp"]
        raw, outcome, _ = self.draft(ans)
        self.assertIsNone(raw)
        self.assertEqual(outcome, "out-of-model")

    def test_out_of_bounds_and_share_rules(self):
        ans = answer()
        fp = ans["event"]["footprints"][0]
        fp["capacity_loss"] = rng(0.2, 1.5, 3, reason="x")
        fp["share_of_world"] = rng(0.1, 0.2, 3, reason="x")      # no single material
        raw, _, checks = self.draft(ans)
        self.assertNotIn("capacity_loss", raw["footprints"][0])
        self.assertNotIn("share_of_world", raw["footprints"][0])
        self.assertTrue(any("out of bounds" in c for c in checks))
        self.assertTrue(any("exactly one material" in c for c in checks))

    def test_irrelevant_and_duplicate(self):
        self.assertEqual(self.draft({"relevant": False, "why": "earnings", "duplicate_of": "", "event": None})[1],
                         "irrelevant")
        self.assertEqual(self.draft(answer(duplicate_of="hualien-earthquake-2024"))[1], "duplicate")

    def test_bad_start_falls_back_to_the_article_date(self):
        raw, _, checks = self.draft(answer(event={"start": "last Friday"}))
        self.assertEqual(raw["start"], "2026-12-18")
        self.assertTrue(any("isn't a date" in c for c in checks))


class TestRun(WithCopy):
    def test_news_draft_is_written_and_kept_out_of_events(self):
        client = FakeClient([answer()])
        stats, _ = self.run_ingest([news_item()], client, "--feeds", "gdelt")
        self.assertEqual(stats["drafted"], 1)
        kw = client.calls[0]
        self.assertNotIn("temperature", kw)
        self.assertEqual(kw["model"], ingest.DEFAULT_MODEL)
        self.assertEqual(kw["output_config"]["format"]["schema"], ingest.SCHEMA)
        self.assertEqual(kw["system"][0]["cache_control"], {"type": "ephemeral"})
        self.assertIn("tsmc-fab18-tainan", kw["system"][0]["text"])
        self.assertIn(ARTICLE[:40], kw["messages"][0]["content"])

        ds = load(self.data)
        drafts, errors = load_drafts(ds, self.data)
        self.assertEqual(errors, [])
        self.assertEqual(len(drafts), 1)
        accepted = load_events(ds, self.data)[0]
        self.assertNotIn(list(drafts)[0], accepted)
        self.assertEqual(len(load_events(ds, self.data, drafts=True)[0]), len(accepted) + 1)
        ledger = review.load_ledger(self.data)
        self.assertEqual(ledger[0]["outcome"], "drafted")

        # A second run skips the item without calling the model again.
        client2 = FakeClient([])
        stats, _ = self.run_ingest([news_item()], client2, "--feeds", "gdelt")
        self.assertEqual(client2.calls, [])
        self.assertEqual(stats["drafted"], 0)

    def test_dry_run_calls_nothing_and_writes_nothing(self):
        client = FakeClient([])
        _, lines = self.run_ingest([news_item()], client, "--feeds", "gdelt", "--dry-run")
        self.assertEqual(client.calls, [])
        self.assertTrue(any("prompt for gdelt:abc123" in line for line in lines))
        self.assertFalse(os.path.exists(os.path.join(self.data, "events", "drafts")))
        self.assertEqual(review.load_ledger(self.data), [])

    def test_irrelevant_is_ledgered_not_drafted(self):
        client = FakeClient([{"relevant": False, "why": "an earnings preview", "duplicate_of": "", "event": None}])
        stats, _ = self.run_ingest([news_item()], client, "--feeds", "gdelt")
        self.assertEqual(stats["drafted"], 0)
        self.assertEqual(review.load_ledger(self.data)[0]["outcome"], "irrelevant")

    def test_hazard_drafts_need_no_model(self):
        quake = ingest.Item(feed="usgs", id="usgs:test1", title="M 7.0 - near Tainan, Taiwan",
                            url="https://earthquake.usgs.gov/earthquakes/eventpage/test1", published="2026-12-19",
                            publisher="USGS", label="earthquake", lat=23.0, lon=120.3, radius_km=100,
                            radius_note="rule of thumb", source_id="usgs-test1")
        stats, _ = self.run_ingest([quake], None, "--feeds", "usgs")
        self.assertEqual(stats["drafted"], 1)
        drafts, errors = load_drafts(load(self.data), self.data)
        self.assertEqual(errors, [])
        ev = list(drafts.values())[0]
        self.assertIsNone(ev.drafted.model)
        self.assertEqual(ev.footprints[0].kind, "area")


class TestReview(WithCopy):
    def draft_one(self):
        self.run_ingest([news_item()], FakeClient([answer()]), "--feeds", "gdelt")
        return list(load_drafts(load(self.data), self.data)[0])[0]

    def test_accept_moves_file_and_sources(self):
        eid = self.draft_one()
        changes = review.accept(load(self.data), eid, today="2026-12-21", data_dir=self.data)
        self.assertTrue(any(c.startswith("sources.yaml: added") for c in changes))
        self.assertFalse(os.path.exists(os.path.join(self.data, "events", "drafts", eid + ".yaml")))
        ds = load(self.data)
        self.assertEqual(ds.errors, [])
        events, errors = load_events(ds, self.data)
        self.assertEqual(errors, [])
        ev = events[eid]
        self.assertEqual(ev.drafted.reviewed, "2026-12-21")
        self.assertEqual(ev.drafted.sources, [])
        self.assertIn(ev.sources[0], ds.sources)
        self.assertEqual(ds.sources[ev.sources[0]].published, "2026-12-18")
        self.assertEqual(review.load_ledger(self.data)[0]["outcome"], "accepted")

    def test_reject_deletes_and_remembers(self):
        eid = self.draft_one()
        review.reject(load(self.data), eid, data_dir=self.data)
        self.assertEqual(load_drafts(load(self.data), self.data)[0], {})
        self.assertEqual(review.load_ledger(self.data)[0]["outcome"], "rejected")
        client = FakeClient([])
        self.run_ingest([news_item()], client, "--feeds", "gdelt")
        self.assertEqual(client.calls, [])

    def test_unreviewed_draft_outside_drafts_is_an_error(self):
        eid = self.draft_one()
        d = os.path.join(self.data, "events")
        shutil.move(os.path.join(d, "drafts", eid + ".yaml"), os.path.join(d, eid + ".yaml"))
        _, errors = load_events(load(self.data), self.data)
        self.assertTrue(any("not reviewed" in e for e in errors))
        self.assertTrue(any("must move to sources.yaml" in e for e in errors))

    def test_accept_refuses_a_broken_draft(self):
        eid = self.draft_one()
        path = os.path.join(self.data, "events", "drafts", eid + ".yaml")
        with open(path) as f:
            raw = yaml.safe_load(f)
        raw["footprints"][0]["entities"] = ["no-such-plant"]
        with open(path, "w") as f:
            yaml.safe_dump(raw, f)
        with self.assertRaises(ValueError):
            review.accept(load(self.data), eid, data_dir=self.data)
        self.assertTrue(os.path.exists(path))


if __name__ == "__main__":
    unittest.main()
