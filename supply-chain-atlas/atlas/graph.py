"""Graph view and first analyses. Everything here is computed from the dataset;
nothing here writes back to data/.

Two kinds of time (see docs/model/time.md):
  at        when the world is viewed. Edges, companies and facilities must be valid
            then, and numbers must describe a period that has started by then.
  known_by  what had been published by then. Numbers and edges whose sources came
            out later are hidden, so backtests don't cheat.
`as_of` sets both: the world as it looked to someone on that date.

Producers are always reported per company. Production sites carry the numbers: a
company-level site holds the company's total, and plant sites' numbers roll up to
their company (shares on the same basis, denominator and period are summed). When a
source revises a number, the most recently published version wins.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import networkx as nx

from .load import Dataset, company_of
from .model import Edge, Share, Site
from .periods import period_end, period_start, within  # noqa: F401  (period_start is re-exported)


def _share_key(s: Share):
    return (s.basis, s.denominator, s.period)


@dataclass
class Producer:
    company: str                               # a sector-level site's id when it has no company
    share: Optional[Share]                     # latest visible; rolled up if from plants
    sites: List[Site] = field(default_factory=list)
    facilities: List[str] = field(default_factory=list)


class Atlas:
    def __init__(self, ds: Dataset, as_of: Optional[str] = None,
                 at: Optional[str] = None, known_by: Optional[str] = None):
        self.ds = ds
        self.as_of = as_of
        self.at = at or as_of
        self.known_by = known_by or as_of
        self._order = {nid: i for i, nid in enumerate(ds.nodes)}
        self.g = nx.MultiDiGraph()
        for n in ds.nodes.values():
            if self._node_visible(n):
                self.g.add_node(n.id, obj=n)
        # A site exists only while its material, company and plant do.
        for n in ds.of_kind("site"):
            if n.id in self.g and any(r and r not in self.g for r in (n.material, n.company, n.facility)):
                self.g.remove_node(n.id)
        for e in ds.edges:
            if e.src in self.g and e.dst in self.g and self._edge_visible(e):
                self.g.add_edge(e.src, e.dst, key=e.id, obj=e)

    # ------------------------------------------------------------ visibility

    def _published_by(self, source_id: Optional[str]) -> bool:
        if self.known_by is None or source_id is None:
            return True
        return self.ds.sources[source_id].published <= self.known_by

    def _node_visible(self, n) -> bool:
        if self.at is not None and not within(self.at, getattr(n, "valid_from", None),
                                               getattr(n, "valid_to", None)):
            return False
        # A site, like an edge, only exists once a source showing it is out.
        if n.kind == "site" and self.known_by is not None and n.sources:
            return any(self._published_by(s) for s in n.sources)
        return True

    def _edge_visible(self, e: Edge) -> bool:
        if self.at is not None and not within(self.at, e.valid_from, e.valid_to):
            return False
        if self.known_by is not None and e.sources:
            return any(self._published_by(s) for s in e.sources)
        return True

    def _visible(self, o) -> bool:
        """A number is visible once its source is out and its period has begun."""
        if not self._published_by(o.source):
            return False
        return self.at is None or not o.period or period_start(o.period) <= self.at

    def _published(self, o) -> str:
        return self.ds.sources[o.source].published if o.source in self.ds.sources else ""

    def _newest(self, obs):
        """Latest period first; for the same period, the latest publication (a
        revision replaces what it revises)."""
        return max(obs, key=lambda o: (period_start(o.period) or "", self._published(o)),
                   default=None)

    def visible_shares(self, o, basis: Optional[str] = None) -> List[Share]:
        """Visible shares on a site, one per (basis, denominator, period): where a
        source revised a figure, only the latest published version."""
        best = {}
        for s in o.shares:
            if self._visible(s) and (basis is None or s.basis == basis):
                k = _share_key(s)
                if k not in best or self._published(s) >= self._published(best[k]):
                    best[k] = s
        return list(best.values())

    # ------------------------------------------------------------ queries

    def edges(self, etype: str, src=None, dst=None) -> List[Edge]:
        out = []
        for u, v, d in self.g.edges(data=True):
            e = d["obj"]
            if e.type == etype and src in (None, u) and dst in (None, v):
                out.append(e)
        return out

    def company_of(self, nid: str) -> str:
        """The company behind a node: itself, a facility's operator at `at`, or a
        site's company. A sector-level site, with no company, stands for itself."""
        return company_of(self.ds, nid, self.at) or nid

    def site_nodes(self, material: str) -> List[Site]:
        """Visible production sites of `material`: company-level sites in company
        order, then plant sites in facility order."""
        order = self._order
        return sorted((s for s in self.ds.sites_of(material) if s.id in self.g),
                      key=lambda s: (1 if s.facility else 0,
                                     order.get(s.facility or s.company or s.country, 0)))

    def inputs(self, material: str) -> List[str]:
        return [e.src for e in self.edges("input_of", dst=material)]

    def upstream(self, material: str) -> List[str]:
        """Every material that feeds into `material`, at any depth."""
        bom = self.g.edge_subgraph([(e.src, e.dst, e.id) for e in self.edges("input_of")])
        return sorted(nx.ancestors(bom, material)) if material in bom else []

    def known_for(self, company: str) -> List[Dict]:
        """Materials a company is known for: from its sites, plus hand-entered tags
        (only allowed where it has no site yet), which are marked unverified."""
        made = sorted({s.material for s in self.ds.of_kind("site")
                       if s.id in self.g and self.company_of(s.id) == company})
        tags = getattr(self.ds.nodes.get(company), "known_for", [])
        return ([{"material": m, "verified": True} for m in made] +
                [{"material": m, "verified": False} for m in tags if m not in made])

    def producers(self, material: str, basis: Optional[str] = None) -> List[Producer]:
        """Producers of `material`, one row per company, biggest known share first."""
        groups: Dict[str, Producer] = {}
        facility_shares = defaultdict(lambda: defaultdict(list))
        company_shares = defaultdict(dict)
        for st in self.site_nodes(material):
            company = self.company_of(st.id)
            row = groups.setdefault(company, Producer(company, None))
            row.sites.append(st)
            if st.facility:
                row.facilities.append(st.facility)
                for s in self.visible_shares(st, basis):
                    facility_shares[company][_share_key(s)].append(s)
            else:
                for s in self.visible_shares(st, basis):
                    company_shares[company][_share_key(s)] = s

        for company, row in groups.items():
            shares = dict(company_shares[company])
            for key, parts in facility_shares[company].items():
                # The validator guarantees no company-level share has this key.
                shares[key] = Share(value=sum(p.value for p in parts), basis=key[0],
                                    denominator=key[1], period=key[2],
                                    estimated=any(p.estimated for p in parts))
            row.share = self._newest(shares.values())
        return sorted(groups.values(), key=lambda r: -(r.share.value if r.share else -1))

    def market_producers(self, material: str):
        """Producers with shares, falling back to parent materials when `material`
        has none. Returns (material the shares are for, producers).

        A parent's shares only count for companies known to make `material`: UMC's
        share of all logic wafers says nothing about the leading edge it doesn't make.
        """
        makers = {p.company for p in self.producers(material)}
        cur = material
        while cur:
            rows = [p for p in self.producers(cur)
                    if p.share and (cur == material or not makers or p.company in makers)]
            if rows:
                return cur, rows
            cur = getattr(self.ds.nodes[cur], "parent", None)
        return material, []

    def concentration(self, material: str) -> Optional[Dict]:
        """Herfindahl-Hirschman Index over producers with a known share.

        HHI = sum of squared percentage shares (0..10000). Above 2500 is "highly
        concentrated" by US antitrust convention. Producers without a share are
        left out, so this is a lower bound; `coverage` says how much of the market
        the known shares account for. If `via` isn't `material`, the numbers are for
        a broader parent material.
        """
        via, rows = self.market_producers(material)
        by_denominator = defaultdict(list)
        for p in rows:
            by_denominator[_share_key(p.share)].append(p)
        if not by_denominator:
            return None
        # Use the denominator that covers the most of the market.
        key, rows = max(by_denominator.items(), key=lambda kv: sum(p.share.value for p in kv[1]))
        return {
            "material": material, "via": via,
            "basis": key[0], "denominator": key[1], "period": key[2],
            "hhi": round(sum((p.share.value * 100) ** 2 for p in rows)),
            "coverage": sum(p.share.value for p in rows),
            "top": rows[0].company,
            "top_share": rows[0].share.value,
        }

    def exposure(self, material: str) -> List[Dict]:
        """For each producer anywhere upstream of `material`, the largest share it
        holds of any input. A first, crude "who could hurt this material" list."""
        out = {}
        for up in self.upstream(material):
            via, rows = self.market_producers(up)
            for p in rows:
                if p.company not in out or p.share.value > out[p.company]["share"]:
                    out[p.company] = {"producer": p.company, "input": up, "via": via,
                                      "share": p.share.value, "basis": p.share.basis,
                                      "period": p.share.period}
        return sorted(out.values(), key=lambda r: -r["share"])

    # ------------------------------------------------------------ map sites
    # The map draws one dot per stored production site, with an estimated share of
    # world output, plus a placeholder for a company's output not yet placed at a plant.

    def _latest(self, obs):
        return self._newest([o for o in obs if self._visible(o)])

    def plant_fractions(self, company: str, material: str, plants: List[Site]) -> Dict[str, Dict]:
        """Each plant's fraction of `company`'s output of `material`, by facility id.

        Uses reported share_of_company where any plant has it. Otherwise, if every
        plant has a capacity in the same unit, splits by capacity. Plants with
        neither get no fraction.
        """
        out = {}
        for st in plants:
            s = self._latest(st.share_of_company)
            if s:
                out[st.facility] = {"value": s.value, "how": "share of company output",
                                    "basis": s.basis, "period": s.period, "source": s.source}
        if out:
            return out
        caps = {st.facility: self._latest(st.capacity) for st in plants}
        if caps and all(caps.values()) and len({c.unit for c in caps.values()}) == 1:
            total = sum(c.value for c in caps.values())
            for fid, c in caps.items():
                out[fid] = {"value": c.value / total, "how": "split by capacity",
                            "basis": "capacity", "period": c.period, "source": c.source}
        return out

    def sites(self, material: str) -> List[Dict]:
        """Map sites of `material`. A company's market share is split across its
        plants by `plant_fractions`, and those site shares are estimates. Any share
        left unallocated stays on a placeholder with no location: the company-level
        site (`material@company`). A sector-level site sits in its country."""
        via, market = self.market_producers(material)
        market_share = {p.company: p.share for p in market}
        out = []
        for row in self.producers(material):
            company = row.company
            share = market_share.get(company)
            plants = [st for st in row.sites if st.facility]
            sector = [st for st in row.sites if not st.facility and not st.company]
            if sector:
                for st in sector:
                    out.append({
                        "id": st.id, "material": material, "company": company,
                        "facility": None, "placeholder": False, "sector": True,
                        "lat": None, "lon": None, "country": st.country, "city": None,
                        "share": share.value if share else None, "fraction": None,
                        "via": via if via != material else None,
                    })
                continue
            fractions = self.plant_fractions(company, material, plants)
            for st in plants:
                f = self.ds.nodes[st.facility]
                frac = fractions.get(f.id)
                out.append({
                    "id": st.id, "material": material,
                    "company": company, "facility": f.id, "placeholder": False,
                    "lat": f.lat, "lon": f.lon, "country": f.country, "city": f.city,
                    "share": share.value * frac["value"] if share and frac else None,
                    "fraction": frac, "via": via if via != material else None,
                })
            allocated = sum(f["value"] for f in fractions.values())
            if not plants or allocated < 0.995:
                unsplit = [st.facility for st in plants if st.facility not in fractions]
                out.append({
                    "id": "{}@{}".format(material, company), "material": material,
                    "company": company, "facility": None, "placeholder": True,
                    "lat": None, "lon": None, "country": None, "city": None,
                    "share": share.value * (1 - allocated) if share else None,
                    "fraction": {"value": 1 - allocated, "how": "not yet allocated to plants"}
                    if plants else None,
                    "unsplit_plants": unsplit, "via": via if via != material else None,
                })
        return sorted(out, key=lambda s: -(s["share"] or -1))

    # ------------------------------------------------------------ countries

    def country_shares(self, material: str) -> Dict[str, Dict]:
        """How much of world `material` each country with a known plant makes.

        Most company shares aren't split across plants yet, so this is a range:
          low   site shares placed at plants (or sector-level sites) in the country
          high  low, plus unplaced share of companies with an unsplit plant
                there, plus share whose location is entirely unknown
        `high` is None when a company with a plant there has no known share, so
        the most the country could hold is unknown. Shares are of what the atlas
        knows: producers missing from the data aren't counted anywhere.
        `sole` means every known producer's plants are in this one country.
        """
        sites = self.sites(material)
        country = {f.id: f.country for f in self.ds.of_kind("facility")}
        has_numbers = any(s["share"] is not None for s in sites)
        priced = {s["company"] for s in sites if s["share"] is not None}
        nowhere = sum(s["share"] or 0 for s in sites if s["placeholder"] and not s["unsplit_plants"])
        out = {}

        def row(c):
            return out.setdefault(c, {"material": material, "low": 0.0, "high": 0.0,
                                      "plants": [], "companies": [], "sole": False,
                                      "via": next((s["via"] for s in sites if s["via"]), None)})

        for s in sites:
            if not s["placeholder"] and s["country"]:
                r = row(s["country"])
                if s["facility"]:
                    r["plants"].append(s["facility"])
                if s["company"] not in r["companies"]:
                    r["companies"].append(s["company"])
                r["low"] += s["share"] or 0
            elif s["placeholder"] and s["share"]:
                for c in {country[p] for p in s["unsplit_plants"] if country.get(p)}:
                    row(c)["high"] += s["share"]
        sole = len(out) == 1 and all(s["unsplit_plants"] for s in sites if s["placeholder"])
        for r in out.values():
            r["sole"] = sole
            if not set(r["companies"]) <= priced:
                r["high"] = None
            elif has_numbers:
                r["high"] = min(1.0, r["low"] + r["high"] + nowhere)
            if not has_numbers:
                r["low"] = r["high"] = None
        return out

    def countries(self) -> Dict[str, List[Dict]]:
        """Per country, every material it makes, largest known share first."""
        out = defaultdict(list)
        for m in sorted(n.id for n in self.ds.of_kind("material")):
            for c, r in self.country_shares(m).items():
                out[c].append(r)
        for rows in out.values():
            rows.sort(key=lambda r: (-(r["low"] or 0), -(r["high"] or 0), r["material"]))
        return dict(sorted(out.items()))

    def site_links(self) -> List[Dict]:
        """Known supply only: each `supplies` edge connects the supplier's sites for
        the material to the buyer's sites for every material that uses it. An end
        can be a company (all its sites), a facility (its site there) or a site."""
        site_cache = {}

        def ends(nid, material):
            if material not in site_cache:
                site_cache[material] = self.sites(material)
            node = self.ds.nodes[nid]
            if node.kind == "site":
                return [s["id"] for s in site_cache[material] if s["id"] == nid]
            company = self.company_of(nid)
            return [s["id"] for s in site_cache[material] if s["company"] == company
                    and (node.kind != "facility" or s["facility"] == nid)]

        links = []
        for e in self.edges("supplies"):
            src = ends(e.src, e.material)
            plant_level = (self.ds.nodes[e.src].kind != "company" and
                           self.ds.nodes[e.dst].kind != "company")
            for consumer in [q.dst for q in self.edges("input_of", src=e.material)]:
                for a in src:
                    for b in ends(e.dst, consumer):
                        # "company": the edge names companies, so which plant
                        # ships to which is a guess; "plant": both ends are named.
                        links.append({"from": a, "to": b, "material": e.material,
                                      "captive": e.captive, "confidence": e.confidence,
                                      "edge": e.id,
                                      "level": "plant" if plant_level else "company"})
        return links
