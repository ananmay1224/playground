"""Keep docs/model/ in step with the code. See docs/README.md.

A field, node kind, edge type, allowed value, or public Atlas method counts as
documented when it appears in backticks in its doc (`name`, `name[]` for lists, or `name(...)` for methods).
"""
import os
import re
import unittest
from dataclasses import fields

from atlas import model
from atlas.graph import Atlas

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")


def read(name):
    with open(os.path.join(DOCS, name)) as f:
        return f.read()


def missing(names, *docs):
    text = "\n".join(read(d) for d in docs)
    return sorted(n for n in names if not re.search(r"`" + re.escape(n) + r"(\[\]`|`|\()", text))


class TestDocsMatchCode(unittest.TestCase):
    def check(self, names, *docs):
        gaps = missing(set(names), *docs)
        self.assertEqual(gaps, [], "not documented in {}: {}".format(", ".join(docs), gaps))

    def test_every_model_doc_is_indexed(self):
        index = read("README.md")
        for name in sorted(os.listdir(os.path.join(DOCS, "model"))):
            if name.endswith(".md"):
                self.assertIn("(model/{})".format(name), index,
                              "docs/model/{} isn't linked from docs/README.md".format(name))

    def test_nodes(self):
        names = set(model.NODE_KINDS) | set(model.REGION_TYPES)
        for cls in (model.Material, model.Company, model.Facility, model.Operator, model.Site,
                    model.Country, model.Region):
            names |= {f.name for f in fields(cls)}
        self.check(names, "model/nodes.md")

    def test_edges(self):
        names = set(model.EDGE_TYPES) | model.ENVELOPE | set(model.CONFIDENCE) | set(model.DEPENDENCY_KINDS)
        for spec in model.EDGE_TYPES.values():
            names |= spec["fields"]
        names |= {f.name for f in fields(model.Transport)}
        self.check(names, "model/edges.md")

    def test_observations(self):
        names = {f.name for f in fields(model.Quantity)} | {f.name for f in fields(model.Share)}
        self.check(names | set(model.SHARE_BASES), "model/observations.md")

    def test_sources(self):
        self.check({f.name for f in fields(model.Source)}, "model/sources.md")

    def test_feeds(self):
        names = {f.name for f in fields(model.Feed)} | set(model.CADENCES)
        self.check(names | {"due"}, "model/feeds.md")

    def test_atlas_methods(self):
        methods = {n for n in vars(Atlas) if not n.startswith("_") and callable(getattr(Atlas, n))}
        self.check(methods, "model/analyses.md", "model/sites.md")

    def test_events(self):
        from atlas import events, impact
        names = set(events.FOOTPRINT_KINDS) | set(events.PLANNED_FOOTPRINT_KINDS)
        names |= set(events.EVENT_STATUSES) | set(events.TIERS.values()) | set(events.RANGE_FIELDS)
        names |= {"TIERS", "INPUT_TIERS", "PLANNED_FOOTPRINT_KINDS", "RANGE_FIELDS",
                  "EVENT_STATUSES", "load_events"}
        for cls in (events.Event, events.Footprint, events.Range, events.Area, events.Claim,
                    events.OutOfModel):
            names |= {cls.__name__} | {f.name for f in fields(cls)}
        names |= {n for n in vars(impact.Impact) if not n.startswith("_")} | {"impact", "report"}
        self.check(names, "model/events.md")

    def test_trade(self):
        from atlas import trade
        names = set(trade.TRADE_FLOWS) | set(trade.TRADE_SCOPES) | {"TRADE_FLOWS", "TRADE_SCOPES", "REEXPORT_HUBS", "UNDERREPORTED",
                                          "TRADE_MIN_SHARE", "load_trade", "check_release",
                                          "visible", "latest", "export_share", "top_exporters"}
        for cls in (trade.TradeRelease, trade.TradeRow):
            names |= {cls.__name__} | {f.name for f in fields(cls)}
        self.check(names, "model/trade.md")

    def test_flows(self):
        from atlas import flows
        names = set(flows.FLOW_BASES) | {"FLOW_BASES", "MASS", "country_flows", "flows", "size"}
        names |= {"Flow"} | {f.name for f in fields(flows.Flow)}
        self.check(names, "model/flows.md")

    def test_assembly(self):
        from atlas import assemble
        names = set(assemble.INCLUDES) | {"INCLUDES", "PARTIAL", "assemble", "report", "to_dict",
                                          "site_place"}
        for cls in (assemble.Chain, assemble.ChainMaterial):
            names |= {cls.__name__} | {f.name for f in fields(cls)}
        self.check(names, "model/assembly.md")


if __name__ == "__main__":
    unittest.main()
