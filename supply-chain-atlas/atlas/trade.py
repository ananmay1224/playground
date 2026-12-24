"""The country trade layer: each country's exports of an HS code as a share of world
exports. It sits underneath the company graph, so an event that hits a country
with no plants in the atlas still gets a sourced number (tier 2, "statistical").
See docs/model/trade.md.

Layout: data/trade/<hs>/<year>.yaml, one release per HS code and year, written by
tools/comtrade.py. Shares are computed here, never stored.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field, fields
from typing import Dict, List, Optional

import yaml

from .load import DATA_DIR, Dataset

TRADE_FLOWS = ("export",)
# `world`: each reporter's exports to the world (<year>.yaml). `partners`: who exports
# to whom (<year>-partners.yaml), read by the flows view (see docs/model/flows.md).
TRADE_SCOPES = ("world", "partners")
# Entrepôts: a large part of what they export was made elsewhere, and Comtrade
# doesn't split it out for them (Hong Kong reports no re-export flow at all). Their
# exports count as 0 at the low end of a share and in full at the high end.
REEXPORT_HUBS = {
    "HK": "almost all of Hong Kong's exports are re-exports, mostly of mainland goods",
    "SG": "Singapore re-exports heavily, though it also makes chips (Micron NAND)",
    "NL": "Rotterdam and Schiphol: goods entering the EU are re-exported from here",
    "BE": "Antwerp: same as the Netherlands",
    "AE": "Jebel Ali and Dubai re-export to the Gulf, Iran and Africa",
}

# Countries whose Comtrade rows cover only part of their trade. A share for them is
# a floor: the high end is unknown.
UNDERREPORTED = {
    "TW": "Taiwan doesn't report to UN Comtrade; 'Other Asia, nes' (490) holds only part "
          "of its trade, far below its own customs figures for chips",
}

_HS = re.compile(r"\d{6}")
_COUNTRY = re.compile(r"[A-Z]{2}")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


@dataclass
class TradeRow:
    value: float                       # in the release's `unit`
    country: Optional[str] = None      # ISO alpha-2
    reporter: Optional[int] = None     # Comtrade code, for reporters with no ISO country
    released: Optional[str] = None     # when this reporter first published it
    partner: Optional[str] = None      # partners scope: the importing country
    weight: Optional[float] = None     # partners scope: net weight in kg, when reported
    mirror: bool = False               # partners scope: taken from the importer's report
    notes: str = ""


@dataclass
class TradeRelease:
    hs: str
    period: str                        # a year
    source: str
    flow: str = "export"
    scope: str = "world"
    unit: str = "USD"
    description: str = ""
    rows: List[TradeRow] = field(default_factory=list)
    notes: str = ""


def _s(v):
    return None if v is None else str(v)


def load_trade(ds: Dataset, data_dir: str = DATA_DIR, scope: str = "world"):
    """Returns ({hs: [releases of `scope`, oldest first]}, errors). Only that
    scope's files are read and checked; `atlas validate` loads both."""
    out: Dict[str, List[TradeRelease]] = {}
    errors: List[str] = []
    root = os.path.join(data_dir, "trade")
    if not os.path.isdir(root):
        return out, errors
    rel_keys = {f.name for f in fields(TradeRelease)}
    row_keys = {f.name for f in fields(TradeRow)}
    for hs in sorted(os.listdir(root)):
        d = os.path.join(root, hs)
        if not os.path.isdir(d):
            continue
        for fname in sorted(os.listdir(d)):
            if not fname.endswith(".yaml"):
                continue
            if fname.endswith("-partners.yaml") != (scope == "partners"):
                continue
            where = "trade/{}/{}".format(hs, fname)
            with open(os.path.join(d, fname)) as f:
                raw = yaml.safe_load(f) or {}
            bad = set(raw) - rel_keys
            if bad:
                errors.append("{}: unknown field(s) {}".format(where, sorted(bad)))
                continue
            rows = []
            for i, r in enumerate(raw.get("rows") or []):
                extra = set(r) - row_keys
                if extra:
                    errors.append("{} rows[{}]: unknown field(s) {}".format(where, i, sorted(extra)))
                    continue
                rows.append(TradeRow(value=float(r.get("value", -1)), country=r.get("country"),
                                     reporter=r.get("reporter"), released=_s(r.get("released")),
                                     partner=r.get("partner"),
                                     weight=None if r.get("weight") is None else float(r["weight"]),
                                     mirror=bool(r.get("mirror", False)), notes=r.get("notes", "")))
            rel = TradeRelease(hs=_s(raw.get("hs")), period=_s(raw.get("period")),
                               source=raw.get("source"), flow=raw.get("flow", "export"),
                               scope=raw.get("scope", "world"),
                               unit=raw.get("unit", "USD"), description=raw.get("description", ""),
                               rows=rows, notes=raw.get("notes", ""))
            errors += check_release(rel, ds, where, hs, fname)
            out.setdefault(hs, []).append(rel)
    for rels in out.values():
        rels.sort(key=lambda r: r.period or "")
    return out, errors


def check_release(rel: TradeRelease, ds: Dataset, where: str, folder: str, fname: str) -> List[str]:
    errs = []
    if not _HS.fullmatch(rel.hs or ""):
        errs.append("{}: hs must be a 6-digit code".format(where))
    elif rel.hs != folder:
        errs.append("{}: hs {} doesn't match its folder".format(where, rel.hs))
    if not re.fullmatch(r"\d{4}", rel.period or ""):
        errs.append("{}: period must be a year".format(where))
    elif rel.scope not in TRADE_SCOPES:
        errs.append("{}: scope must be one of {}".format(where, ", ".join(TRADE_SCOPES)))
    elif fname != rel.period + ("-partners" if rel.scope == "partners" else "") + ".yaml":
        errs.append("{}: file must be named {}{}.yaml".format(
            where, rel.period, "-partners" if rel.scope == "partners" else ""))
    if rel.source not in ds.sources:
        errs.append("{}: unknown source '{}'".format(where, rel.source))
    if rel.flow not in TRADE_FLOWS:
        errs.append("{}: flow must be one of {}".format(where, ", ".join(TRADE_FLOWS)))
    if not rel.rows:
        errs.append("{}: no rows".format(where))
    seen = set()
    for i, r in enumerate(rel.rows):
        w = "{} rows[{}]".format(where, i)
        if (r.country is None) == (r.reporter is None):
            errs.append("{}: needs exactly one of country or reporter".format(w))
        if rel.scope == "partners":
            if r.country is None or r.partner is None:
                errs.append("{}: a partners row needs country (exporter) and partner (importer)".format(w))
            elif not _COUNTRY.fullmatch(str(r.partner)):
                errs.append("{}: partner '{}' isn't an ISO alpha-2 code".format(w, r.partner))
            elif r.partner == r.country:
                errs.append("{}: a country can't export to itself".format(w))
            if r.weight is not None and r.weight < 0:
                errs.append("{}: weight must be non-negative".format(w))
        elif r.partner is not None or r.weight is not None or r.mirror:
            errs.append("{}: partner, weight and mirror are only for partners files".format(w))
        if r.country is not None:
            if not _COUNTRY.fullmatch(str(r.country)):
                errs.append("{}: country '{}' isn't an ISO alpha-2 code".format(w, r.country))
            key = (r.country, r.partner)
            if key in seen:
                errs.append("{}: {} listed twice".format(w, " to ".join(k for k in key if k)))
            seen.add(key)
        if r.value < 0:
            errs.append("{}: value must be a non-negative number".format(w))
        if r.released is not None and not _DATE.fullmatch(r.released):
            errs.append("{}: released must be a date".format(w))
    return errs


# ---------------------------------------------------------------- shares

def visible(rel: TradeRelease, ds: Dataset, as_of: Optional[str]) -> List[TradeRow]:
    """The rows known on `as_of`: the source was out and that reporter had released."""
    if as_of is None:
        return rel.rows
    if ds.sources[rel.source].published > as_of:
        return []
    return [r for r in rel.rows if r.released is None or r.released <= as_of]


def latest(trade: Dict[str, List[TradeRelease]], hs: str, ds: Dataset,
           as_of: Optional[str], countries=(), until: Optional[str] = None) -> Optional[TradeRelease]:
    """The newest year, no later than `until`, in which every one of `countries`
    that reports this code had released by `as_of` (and anything at all had)."""
    for rel in reversed(trade.get(hs, [])):
        if until and rel.period > until:
            continue
        rows = visible(rel, ds, as_of)
        if not rows:
            continue
        seen = {r.country for r in rows}
        if all(c in seen for c in countries if any(r.country == c for r in rel.rows)):
            return rel
    return None


def _prior(trade, rel: TradeRelease, ds: Dataset, as_of: Optional[str]) -> Dict:
    """Reporter -> value in the year before `rel`, as known on `as_of`."""
    rels = trade.get(rel.hs, [])
    i = rels.index(rel)
    if i == 0:
        return {}
    return {r.country or r.reporter: r.value for r in visible(rels[i - 1], ds, as_of)}


def export_share(trade, hs_codes: List[str], countries: List[str], ds: Dataset,
                 as_of: Optional[str] = None, until: Optional[str] = None) -> Optional[Dict]:
    """`countries`' share of world exports of `hs_codes`, as a low-high range.

    `until` is the last year to use (an event's year). World = the sum of every reporter. Re-export hubs count as 0 at the low end.
    Under `as_of`, reporters that hadn't released the year yet are missing: the low
    end adds their previous-year exports to world, the high end leaves them out.
    Non-reporting countries are missing from both ends, so shares lean high.
    """
    exports = hub = world = pending = 0.0
    used, hubs, missing_reporters = [], set(), 0
    for hs in hs_codes:
        rel = latest(trade, hs, ds, as_of, countries, until)
        if not rel:
            continue
        rows = visible(rel, ds, as_of)
        shown = {id(r) for r in rows}
        missing = [r for r in rel.rows if id(r) not in shown]
        if missing:
            prior = _prior(trade, rel, ds, as_of)
            pending += sum(prior.get(r.country or r.reporter, 0.0) for r in missing)
        missing_reporters += len(missing)
        used.append({"hs": hs, "period": rel.period, "source": rel.source,
                     "description": rel.description, "reporters": len(rows)})
        for r in rows:
            world += r.value
            if r.country in countries:
                exports += r.value
                if r.country in REEXPORT_HUBS:
                    hub += r.value
                    hubs.add(r.country)
    if not used or world <= 0:
        return None
    under = sorted(c for c in countries if c in UNDERREPORTED)
    return {"low": round((exports - hub) / (world + pending), 4),
            "high": None if under else round(exports / world, 4), "underreported": under,
            "exports": exports, "world": world, "world_pending": pending, "unit": "USD",
            "countries": sorted(countries), "hubs": sorted(hubs), "releases": used,
            "reporters_not_yet_released": missing_reporters}


def top_exporters(trade, hs: str, ds: Dataset, as_of: Optional[str] = None, n: int = 10) -> Optional[Dict]:
    rel = latest(trade, hs, ds, as_of)
    if not rel:
        return None
    rows = visible(rel, ds, as_of)
    world = sum(r.value for r in rows)
    top = sorted((r for r in rows if r.country), key=lambda r: -r.value)[:n]
    return {"hs": hs, "period": rel.period, "source": rel.source, "description": rel.description,
            "world": world, "reporters": len(rows),
            "rows": [{"country": r.country, "value": r.value, "share": r.value / world,
                      "hub": r.country in REEXPORT_HUBS,
                      "underreported": r.country in UNDERREPORTED} for r in top]}
