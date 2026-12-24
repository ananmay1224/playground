"""Trade flows: one view of who sends what to whom, at two levels of detail.

A country flow (Russia -> Egypt, wheat, 2024) is the total from customs statistics
(data/trade/<hs>/<year>-partners.yaml). A company supply link (`supplies` edge)
whose two ends are placed in those two countries is a named *part* of it. The
remainder is the total minus its parts. Totals and their own parts are never added
together, so nothing is counted twice. Production works the same way: a country's
output is a total, named sites are parts of it (see docs/model/flows.md).

The remainder needs the parts' volumes in a unit the total has (USD, or kg/t
against the customs net weight). Until then it's unknown, and the total stands.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .graph import Atlas
from .trade import TradeRelease, visible

FLOW_BASES = ("total", "remainder")   # what a country flow's size means on the page
MASS = {"kg": 1.0, "t": 1000.0}       # volume units comparable with customs net weight


@dataclass
class Flow:
    material: str
    exporter: str                      # ISO alpha-2
    importer: str
    period: Optional[str]              # a year; None for a link with no customs data
    value: float                       # USD, summed over the material's HS codes
    weight: Optional[float] = None     # kg, None if any code's row had no weight
    mirror: bool = False               # some of it comes from the importer's report
    released: Optional[str] = None     # the latest release date among its rows
    sources: List[str] = field(default_factory=list)
    parts: List[str] = field(default_factory=list)    # `supplies` edge ids inside it
    parts_value: float = 0.0           # parts with a USD volume
    parts_weight: float = 0.0          # parts with a kg or t volume, in kg
    unknown_parts: int = 0             # parts with no comparable volume
    remainder_value: Optional[float] = None
    remainder_weight: Optional[float] = None
    over: bool = False                 # the parts add up to more than the total


def _release(trade, hs: str, ds, as_of: Optional[str], until: Optional[str]) -> Optional[TradeRelease]:
    for rel in reversed(trade.get(hs, [])):
        if until and rel.period > until:
            continue
        if visible(rel, ds, as_of):
            return rel
    return None


def country_flows(trade, ds, material: str, as_of: Optional[str] = None,
                  until: Optional[str] = None) -> Tuple[Optional[str], Dict[Tuple[str, str], Flow]]:
    """Country flows of `material` in the newest year, no later than `until`, that
    every one of its HS codes has partner data for. Returns (year, {(exporter, importer): Flow})."""
    codes = list(getattr(ds.nodes[material], "hs_codes", []) or [])
    rels = [_release(trade, hs, ds, as_of, until) for hs in codes]
    if not codes or not all(rels):
        return None, {}
    year = min(r.period for r in rels)
    rels = [r if r.period == year else _release(trade, r.hs, ds, as_of, year) for r in rels]
    if not all(r and r.period == year for r in rels):
        return None, {}
    out: Dict[Tuple[str, str], Flow] = {}
    no_weight = set()
    for rel in rels:
        for r in visible(rel, ds, as_of):
            key = (r.country, r.partner)
            f = out.setdefault(key, Flow(material, r.country, r.partner, year, 0.0, 0.0))
            f.value += r.value
            if r.weight:
                f.weight += r.weight
            else:
                no_weight.add(key)
            f.mirror = f.mirror or r.mirror
            if r.released and (not f.released or r.released > f.released):
                f.released = r.released
            if rel.source not in f.sources:
                f.sources.append(rel.source)
    for key in no_weight:
        out[key].weight = None
    return year, out


def _volume(atlas: Atlas, edge) -> Tuple[Optional[str], float]:
    """The newest visible volume on a supply edge, as ("value", USD) or ("weight", kg)."""
    q = atlas._latest(edge.volume)
    if q is None:
        return None, 0.0
    if q.unit == "USD":
        return "value", q.value
    if q.unit in MASS:
        return "weight", q.value * MASS[q.unit]
    return None, 0.0


def flows(atlas: Atlas, trade, material: str, as_of: Optional[str] = None,
          until: Optional[str] = None) -> Dict:
    """Country flows of `material` with the company supply links inside them.

    A `supplies` edge is a part of the flow between the countries its sites are in,
    when all its site links fall in one pair of different countries. Links within
    one country are domestic, and links spread over several pairs (a company-level
    edge whose plants are in different countries) or with an unplaced end can't be
    attributed: both are listed, never guessed.
    """
    ds = atlas.ds
    year, by_pair = country_flows(trade, ds, material, as_of, until)
    country = {}
    for m in {material} | {e.dst for e in atlas.edges("input_of", src=material)}:
        for s in atlas.sites(m):
            country[s["id"]] = None if s["placeholder"] else s["country"]
    pairs = defaultdict(set)
    for l in atlas.site_links():
        if l["material"] == material:
            pairs[l["edge"]].add((country.get(l["from"]), country.get(l["to"])))
    edges = {e.id: e for e in atlas.edges("supplies") if e.material == material}
    domestic, unplaced = [], []
    for eid in sorted(edges):
        ps = pairs.get(eid, set())
        if len(ps) != 1 or None in next(iter(ps)):
            unplaced.append(eid)
            continue
        exp, imp = next(iter(ps))
        if exp == imp:
            domestic.append(eid)
            continue
        f = by_pair.get((exp, imp))
        if f is None:
            # A known link with no customs record (or below what was fetched).
            f = by_pair[(exp, imp)] = Flow(material, exp, imp, year, 0.0, None)
        f.parts.append(eid)
        kind, amount = _volume(atlas, edges[eid])
        if kind == "value":
            f.parts_value += amount
        elif kind == "weight":
            f.parts_weight += amount
        else:
            f.unknown_parts += 1
    for f in by_pair.values():
        if f.unknown_parts:
            continue           # remainder unknown: the total stands
        f.remainder_value = f.value - f.parts_value
        f.remainder_weight = None if f.weight is None else f.weight - f.parts_weight
        if f.remainder_value < 0 or (f.remainder_weight is not None and f.remainder_weight < 0):
            f.over = True
            f.remainder_value = max(f.remainder_value, 0.0)
            if f.remainder_weight is not None:
                f.remainder_weight = max(f.remainder_weight, 0.0)
    rows = sorted(by_pair.values(), key=lambda f: -f.value)
    return {"material": material, "period": year, "flows": rows,
            "domestic": domestic, "unplaced": unplaced}


def size(f: Flow, basis: str = "remainder") -> float:
    """How big a country flow is drawn: its total, or its remainder where known."""
    if basis == "remainder" and f.remainder_value is not None:
        return f.remainder_value
    return f.value
