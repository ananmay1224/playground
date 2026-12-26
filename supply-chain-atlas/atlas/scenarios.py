"""What-if scenarios: if a price moves, which listed companies are exposed, which way,
through what, and roughly how much. See docs/model/scenarios.md.

This is the backtest read the other way round. `backtest.test_links` checked that the
graph's signs match how shares moved; here those measured loadings become exposures
you can push a price through. Nothing is fitted here and nothing calls a model: an
exposure is a price-link result relabelled by what it rests on.

It never forecasts the price itself, and it doesn't claim the move is tradable: the
backtests found the market prices these links on the day (docs/model/backtests.md).
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional

from .backtest import LinkResult
from .load import Dataset, _site_place

# Bump when the rule for turning link results into exposures changes.
SCENARIO_RULE = "scenarios-v1"
# What an exposure's size rests on:
#   measured     the graph predicts a link and the shares' loading was measured
#   graph_only   the graph predicts a link but there aren't enough share prices to size it
#   unexplained  no link in the graph, yet the shares moved with the price (|t| >= T_CUTOFF);
#                mostly the shared commodity cycle (#49), shown apart and never summed in
SCENARIO_BASES = ("measured", "graph_only", "unexplained")
SCENARIO_Z = 1.96            # range shown: loading +- 1.96 standard errors (about 95%)
SCENARIO_MAX_MOVE = 1.0      # price moves are clamped to -95% .. +100%: a price can't fall to zero


@dataclass
class Exposure:
    company: str
    series: str
    basis: str                       # one of SCENARIO_BASES
    sign: int                        # what the graph says: +1 sells, -1 buys, 0 no link
    role: str = ""                   # from the prediction (LINK_ROLES)
    depth: Optional[int] = None
    via: List[str] = field(default_factory=list)
    sites: List[str] = field(default_factory=list)
    countries: List[str] = field(default_factory=list)   # where those sites are
    verdict: str = ""                # the link test's verdict (LINK_VERDICTS)
    loading: Optional[float] = None  # share log-return per log-unit price move, beyond the market
    low: Optional[float] = None      # loading - SCENARIO_Z * se
    high: Optional[float] = None     # loading + SCENARIO_Z * se
    listing: str = ""
    n: int = 0


def exposures(ds: Dataset, results: List[LinkResult]) -> List[Exposure]:
    """One exposure per link result that says something: every predicted link, and every
    unpredicted pair that moved together anyway. Quiet placebos are dropped."""
    from .backtest import T_CUTOFF
    out = []
    for r in results:
        p = r.prediction
        measured = r.loading is not None and r.se is not None and not math.isnan(r.se)
        if p.sign != 0:
            basis = "measured" if measured else "graph_only"
        elif measured and r.t is not None and abs(r.t) >= T_CUTOFF:
            basis = "unexplained"
        else:
            continue
        countries = sorted({c for c in (_site_place(ds, ds.nodes[s]) for s in p.sites if s in ds.nodes) if c})
        e = Exposure(p.company, p.series, basis, p.sign, p.role, p.depth, list(p.via), list(p.sites),
                     countries, r.verdict, listing=r.listing, n=r.n)
        if measured:
            e.loading = r.loading
            e.low = r.loading - SCENARIO_Z * r.se
            e.high = r.loading + SCENARIO_Z * r.se
        out.append(e)
    return out


def share_move(loading: Optional[float], move: float) -> Optional[float]:
    """The share move beyond the market for a fractional price move (0.2 = +20%), over
    the month of the move and the next: exp(loading * ln(1 + move)) - 1."""
    if loading is None:
        return None
    move = max(-0.95, min(SCENARIO_MAX_MOVE, move))
    return math.exp(loading * math.log1p(move)) - 1


def run(exps: List[Exposure], series: str, move: float) -> List[Dict]:
    """Every exposure to one price, with the share move it implies, largest first.
    Unexplained and unsized rows come after the measured ones."""
    rows = []
    for e in exps:
        if e.series != series:
            continue
        d = to_dict(e)
        d["move"] = share_move(e.loading, move)
        lo, hi = share_move(e.low, move), share_move(e.high, move)
        d["range"] = None if lo is None else sorted([lo, hi])
        rows.append(d)
    order = {b: i for i, b in enumerate(SCENARIO_BASES)}
    rows.sort(key=lambda d: (order[d["basis"]], -abs(d["move"] or 0), d["company"]))
    return rows


def to_dict(e: Exposure) -> Dict:
    d = asdict(e)
    for k in ("loading", "low", "high"):
        if d[k] is not None:
            d[k] = round(d[k], 4)
    return d


def payload(ds: Dataset, results: List[LinkResult]) -> Dict:
    """What scenario.html needs: the rule and every exposure. Statistics only."""
    return {"rule": SCENARIO_RULE, "z": SCENARIO_Z, "exposures": [to_dict(e) for e in exposures(ds, results)]}
