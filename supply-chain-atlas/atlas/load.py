"""Load the YAML files under data/ into model objects, and check them.

Layout (see docs/model/assembly.md):
  data/sources.yaml              list of Source
  data/feeds.yaml                list of Feed: sources that publish on a schedule
  data/materials/<id>.yaml       one material
  data/companies/<id>.yaml       one company
  data/facilities.yaml           list of plants
  data/sites/<material>.yaml     list of production sites making that material
  data/places/countries.yaml     list of countries (ISO alpha-2 ids)
  data/places/regions.yaml       list of regions: groups of countries, or areas
  data/edges/<type>.yaml         list of edges; type comes from the filename
  data/obs/<material>/<period>*.yaml
                                 one release's numbers for one material and period;
                                 each row attaches to a site (see
                                 docs/model/observations.md)

In YAML, edges use `from` / `to`; they become `src` / `dst` here.
"""
from __future__ import annotations

import os
import re
from collections import defaultdict
from dataclasses import dataclass, field, fields
from statistics import median
from typing import Dict, List, Optional

import yaml

from .periods import period_end, period_start, quarter_of, next_quarter, within
from .model import (CADENCES, CONFIDENCE, DEPENDENCY_KINDS, EDGE_TYPES, ENVELOPE, NODE_KINDS,
                    REGION_TYPES, SHARE_BASES, SUPPLY_ENDS, Company, Country, Edge, Facility, Feed, Material,
                    Listing, Node, Operator, Quantity, Region, Share, Site, Source, Transport)

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
SHARE_TOLERANCE = 0.01   # reported shares are rounded; allow a little over 100%


class DataError(Exception):
    pass


@dataclass
class ObsFile:
    """One release file under data/obs/: what it claims to cover, for the
    reconciliation checks. The numbers themselves live on the sites."""
    path: str
    product: str              # the material (kept as `product` for the release-file checks)
    period: str
    source: Optional[str]
    total: Optional[Quantity] = None    # sum of the listed rows, as the source states it
    covers: Optional[float] = None      # share of the market the listed rows make up
    market: Optional[Quantity] = None   # the whole market, when the source states it
    rows: List[Dict] = field(default_factory=list)   # {from, shares[], output[]} as parsed


@dataclass
class Dataset:
    sources: Dict[str, Source] = field(default_factory=dict)
    feeds: Dict[str, Feed] = field(default_factory=dict)
    obs_files: List[ObsFile] = field(default_factory=list)
    nodes: Dict[str, Node] = field(default_factory=dict)
    edges: List[Edge] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def of_kind(self, kind):
        return [n for n in self.nodes.values() if n.kind == kind]

    def sites_of(self, material):
        return [n for n in self.nodes.values() if n.kind == "site" and n.material == material]

    def with_numbers(self):
        """Everything that carries observations: edges, sites and materials."""
        return list(self.edges) + self.of_kind("site") + self.of_kind("material")


# ---------------------------------------------------------------- parsing helpers

def _read(path):
    with open(path) as f:
        return yaml.safe_load(f) or []


def _s(v):
    """YAML turns 2026-02-26 into a date. Keep everything as strings."""
    return None if v is None else str(v)


def _build(cls, raw, where):
    names = {f.name for f in fields(cls)}
    unknown = set(raw) - names
    if unknown:
        raise DataError("{}: unknown field(s) {}".format(where, sorted(unknown)))
    try:
        return cls(**raw)
    except TypeError as e:
        raise DataError("{}: {}".format(where, str(e).replace("__init__() ", "")))


def _number(raw, where):
    """PyYAML reads `6e+08` and `19.30e9` as strings (YAML 1.1 wants a dot and a
    signed exponent), so convert here and reject anything that isn't a number."""
    if "value" in raw and isinstance(raw["value"], str):
        try:
            raw["value"] = float(raw["value"])
        except ValueError:
            raise DataError("{}: value '{}' isn't a number".format(where, raw["value"]))


def _quantity(raw, where):
    if raw is None:
        return None
    raw = dict(raw)
    _number(raw, where)
    for k in ("period", "source"):
        raw[k] = _s(raw.get(k))
    return _build(Quantity, raw, where)


def _share(raw, where):
    raw = dict(raw)
    _number(raw, where)
    for k in ("period", "source"):
        raw[k] = _s(raw.get(k))
    return _build(Share, raw, where)


def _many(raw, parse, where):
    if raw is None:
        return []
    if isinstance(raw, dict):
        raw = [raw]
    return [parse(r, "{}[{}]".format(where, i)) for i, r in enumerate(raw)]


# Timing fields are quantities in days. A bare unit can be left out.
DAY_LISTS = {"lead_time_days", "buffer_days", "shipment_interval_days"}
QUANTITY_LISTS = {"capacity", "output", "volume", "ratio", "shelf_life_days",
                  "global_output"} | DAY_LISTS
SHARE_LISTS = {"shares", "cost_share", "share_of_buyer_need", "share_of_supplier_output",
               "share_of_company", "demand_split"}


def _numbers(raw, where):
    """Parse every observation list present in `raw`, in place."""
    for k in DAY_LISTS & set(raw):
        obs = raw[k] if isinstance(raw[k], list) else [raw[k]]
        if not all(isinstance(o, dict) for o in obs):
            raise DataError("{}.{}: give an observation like {{value: 30, source: ...}}, "
                            "not a bare number".format(where, k))
        raw[k] = [dict(o, unit=o.get("unit", "days")) for o in obs]
    for k in QUANTITY_LISTS & set(raw):
        raw[k] = _many(raw[k], _quantity, "{}.{}".format(where, k))
    for k in SHARE_LISTS & set(raw):
        raw[k] = _many(raw[k], _share, "{}.{}".format(where, k))
    for k in ("valid_from", "valid_to"):
        if k in raw:
            raw[k] = _s(raw[k])
    if "sources" in raw:
        raw["sources"] = [str(x) for x in (raw.get("sources") or [])]


def _edge(raw, etype, where):
    raw = dict(raw)
    raw["src"] = raw.pop("from", None)
    raw["dst"] = raw.pop("to", None)
    raw.setdefault("type", etype)
    if raw["type"] != etype:
        raise DataError("{}: type '{}' doesn't match file '{}'".format(where, raw["type"], etype))
    spec = EDGE_TYPES[etype]
    stray = set(raw) - ENVELOPE - spec["fields"]
    if stray:
        raise DataError("{}: field(s) {} not allowed on '{}' edges".format(where, sorted(stray), etype))
    if not raw["src"] or not raw["dst"]:
        raise DataError("{}: needs 'from' and 'to'".format(where))
    _numbers(raw, where)
    if "qty_per_unit" in raw:
        raw["qty_per_unit"] = _quantity(raw["qty_per_unit"], where + ".qty_per_unit")
    if raw.get("transport") is not None:
        t = dict(raw["transport"])
        t["cost_per_unit"] = _quantity(t.get("cost_per_unit"), where + ".transport.cost_per_unit")
        raw["transport"] = _build(Transport, t, where + ".transport")
    if not raw.get("id"):
        raw["id"] = "{}:{}->{}".format(etype, raw["src"], raw["dst"]) + (
            ":" + raw["material"] if raw.get("material") else "")
    return Edge(**raw)


def site_id(material, company=None, facility=None, country=None):
    """`material@facility`, `material@company`, or `material@CC` for a sector. A plant
    site that names its company (one partner in a joint venture) is
    `material@facility:company`, so partners at one plant don't collide."""
    if facility and company:
        return "{}@{}:{}".format(material, facility, company)
    return "{}@{}".format(material, facility or company or country)


def _site(raw, material, where):
    raw = dict(raw)
    if raw.setdefault("material", material) != material:
        raise DataError("{}: material '{}' doesn't match file '{}'".format(where, raw["material"], material))
    if not (raw.get("company") or raw.get("facility") or raw.get("country")):
        raise DataError("{}: a site needs a company, a facility or a country".format(where))
    _numbers(raw, where)
    raw.setdefault("id", site_id(material, raw.get("company"), raw.get("facility"), raw.get("country")))
    raw.setdefault("name", "")      # filled in once every node is loaded
    raw["kind"] = "site"
    return _build(Site, raw, where)


def _mapping_files(d, kind, cls, where_prefix, ds, attempt, parse=None):
    """One node per file, named after its id."""
    if not os.path.isdir(d):
        return
    for fname in sorted(os.listdir(d)):
        if not fname.endswith(".yaml"):
            continue
        where = "{}/{}".format(where_prefix, fname)
        raw = _read(os.path.join(d, fname))
        if not isinstance(raw, dict):
            ds.errors.append("{}: expected one {} (a mapping)".format(where, kind))
            continue
        raw = dict(raw, kind=kind)
        if raw.get("id") != fname[:-5]:
            ds.errors.append("{}: id '{}' doesn't match the file name".format(where, raw.get("id")))
            continue
        if parse:
            parse(raw, where)
        n = attempt(_build, cls, raw, where)
        if n:
            _add_node(ds, n)


def _add_node(ds, n):
    if n.id in ds.nodes:
        ds.errors.append("duplicate node id '{}'".format(n.id))
    ds.nodes[n.id] = n


def _list_file(path, kind, cls, where, ds, attempt, parse=None):
    if not os.path.exists(path):
        return
    for i, raw in enumerate(_read(path)):
        raw = dict(raw, kind=kind)
        w = "{}[{}]".format(where, i)
        if parse:
            parse(raw, w)
        n = attempt(_build, cls, raw, w)
        if n:
            _add_node(ds, n)


def _facility_raw(raw, where):
    for k in ("valid_from", "valid_to"):
        if k in raw:
            raw[k] = _s(raw[k])
    ops = raw.get("operators") or []
    raw["operators"] = [_build(Operator, {k: (_s(v) if k.startswith("valid") else v)
                                          for k, v in o.items()}, "{}.operators[{}]".format(where, i))
                        for i, o in enumerate(ops)]


def _dates(raw, where):
    for k in ("valid_from", "valid_to"):
        if k in raw:
            raw[k] = _s(raw[k])


def _company_raw(raw, where):
    _dates(raw, where)
    raw["listings"] = [_build(Listing, {k: (_s(v) if k in ("valid_from", "valid_to", "ticker") else v)
                                        for k, v in li.items()}, "{}.listings[{}]".format(where, i))
                       for i, li in enumerate(raw.get("listings") or [])]


# ---------------------------------------------------------------- load

def load(data_dir=DATA_DIR) -> Dataset:
    ds = Dataset()

    def attempt(fn, *a):
        try:
            return fn(*a)
        except (DataError, TypeError) as e:
            ds.errors.append(str(e))

    src_path = os.path.join(data_dir, "sources.yaml")
    for i, raw in enumerate(_read(src_path) if os.path.exists(src_path) else []):
        raw = {k: _s(v) for k, v in raw.items()}
        s = attempt(_build, Source, raw, "sources.yaml[{}]".format(i))
        if s:
            if s.id in ds.sources:
                ds.errors.append("duplicate source id '{}'".format(s.id))
            ds.sources[s.id] = s

    places = os.path.join(data_dir, "places")
    _list_file(os.path.join(places, "countries.yaml"), "country", Country,
               "places/countries.yaml", ds, attempt)
    _list_file(os.path.join(places, "regions.yaml"), "region", Region,
               "places/regions.yaml", ds, attempt, _dates)
    _mapping_files(os.path.join(data_dir, "materials"), "material", Material, "materials", ds,
                   attempt, _numbers)
    _mapping_files(os.path.join(data_dir, "companies"), "company", Company, "companies", ds,
                   attempt, _company_raw)
    _list_file(os.path.join(data_dir, "facilities.yaml"), "facility", Facility,
               "facilities.yaml", ds, attempt, _facility_raw)

    sites_dir = os.path.join(data_dir, "sites")
    if os.path.isdir(sites_dir):
        for fname in sorted(os.listdir(sites_dir)):
            if not fname.endswith(".yaml"):
                continue
            material = fname[:-5]
            for i, raw in enumerate(_read(os.path.join(sites_dir, fname))):
                n = attempt(_site, raw, material, "sites/{}[{}]".format(fname, i))
                if n:
                    _add_node(ds, n)
    for n in ds.of_kind("site"):
        if not n.name:
            n.name = _site_name(ds, n)

    edges_dir = os.path.join(data_dir, "edges")
    seen = set()
    for fname in sorted(os.listdir(edges_dir)) if os.path.isdir(edges_dir) else []:
        if not fname.endswith(".yaml"):
            continue
        etype = fname[:-5]
        if etype not in EDGE_TYPES:
            ds.errors.append("edges/{}: unknown edge type '{}'".format(fname, etype))
            continue
        for i, raw in enumerate(_read(os.path.join(edges_dir, fname))):
            e = attempt(_edge, raw, etype, "edges/{}[{}]".format(fname, i))
            if e:
                if e.id in seen:
                    ds.errors.append("duplicate edge id '{}'".format(e.id))
                seen.add(e.id)
                ds.edges.append(e)

    feeds_path = os.path.join(data_dir, "feeds.yaml")
    for i, raw in enumerate(_read(feeds_path) if os.path.exists(feeds_path) else []):
        f = attempt(_build, Feed, dict(raw), "feeds.yaml[{}]".format(i))
        if f:
            if f.id in ds.feeds:
                ds.errors.append("duplicate feed id '{}'".format(f.id))
            ds.feeds[f.id] = f

    obs_dir = os.path.join(data_dir, "obs")
    if os.path.isdir(obs_dir):
        for material in sorted(os.listdir(obs_dir)):
            mdir = os.path.join(obs_dir, material)
            if not os.path.isdir(mdir):
                continue
            for fname in sorted(os.listdir(mdir)):
                if fname.endswith(".yaml"):
                    attempt(_obs_file, ds, os.path.join(mdir, fname), material,
                            "obs/{}/{}".format(material, fname))

    check(ds)
    return ds


def _site_name(ds, s):
    m = ds.nodes.get(s.material)
    where = ds.nodes.get(s.facility or s.company or "")
    place = where.name if where else (s.facility or s.company or s.country)
    return "{} @ {}".format(m.name if m else s.material, place)


def _site_place(ds: Dataset, s: Site) -> Optional[str]:
    """The country a site produces in, if known."""
    if s.facility:
        return getattr(ds.nodes.get(s.facility), "country", None) or None
    return s.country


def operator_at(f: Facility, at: Optional[str] = None) -> Optional[str]:
    """The facility's primary operator at `at`: the first listed whose window
    contains it. Without `at`, the first current one (no valid_to)."""
    if at:
        for o in f.operators:
            if within(at, o.valid_from, o.valid_to):
                return o.company
    current = [o for o in f.operators if not o.valid_to]
    if current:
        return current[0].company
    return f.operators[-1].company if f.operators else None


def company_of(ds: Dataset, nid: str, at: Optional[str] = None) -> Optional[str]:
    """The company behind a node: itself, a facility's operator, or a site's company
    (given, else its facility's operator). None for a sector-level site."""
    n = ds.nodes.get(nid)
    if n is None:
        return nid
    if n.kind == "facility":
        return operator_at(n, at)
    if n.kind == "site":
        if n.company:
            return n.company
        f = ds.nodes.get(n.facility or "")
        return operator_at(f, at) if f is not None and f.kind == "facility" else None
    return nid


def find_site(ds: Dataset, ref: str, material: str) -> Optional[Site]:
    """The site of `material` a company, facility or site id refers to."""
    n = ds.nodes.get(ref)
    if n is None:
        return None
    if n.kind == "site":
        return n if n.material == material else None
    for s in ds.sites_of(material):
        if n.kind == "facility" and s.facility == ref:
            return s
        if n.kind == "company" and s.company == ref and not s.facility:
            return s
        if n.kind == "country" and s.country == ref and not s.company and not s.facility:
            return s
    return None


# ---------------------------------------------------------------- release files

OBS_FIELDS = {"shares": _share, "output": _quantity, "capacity": _quantity,
              "share_of_company": _share}
FILE_KEYS = {"source", "period", "notes", "forecast", "estimated", "total", "covers", "market",
             "rows"}
ROW_KEYS = {"from", "quote", "notes", "estimated", "forecast"}


def _obs_file(ds: Dataset, path: str, material: str, where: str):
    """One release: shared defaults at the top, one row per producer.

        source: trendforce-foundry-2q25
        period: 2025-Q2
        shares: {basis: revenue, denominator: global foundry revenue}
        output: {unit: USD}
        rows:
          - {from: tsmc, shares: 0.702, output: 30.239e9}

    A row value can be a bare number (the file's defaults fill in the rest) or a
    full observation that overrides them. `from` names a company, facility or site,
    as the source reports it, and the row attaches to that one's site for this
    material in data/sites/<material>.yaml.
    """
    raw = _read(path)
    if not isinstance(raw, dict):
        raise DataError("{}: expected a mapping with `rows`".format(where))
    stray = set(raw) - FILE_KEYS - set(OBS_FIELDS)
    if stray:
        raise DataError("{}: unknown field(s) {}".format(where, sorted(stray)))
    period, source = _s(raw.get("period")), _s(raw.get("source"))
    if not period:
        raise DataError("{}: needs a `period`".format(where))
    if not os.path.basename(path).startswith(period):
        raise DataError("{}: file name must start with its period '{}'".format(where, period))
    total = _quantity(raw["total"], where + ".total") if raw.get("total") else None
    if total and total.period is None:
        total.period = period
    market = _quantity(raw["market"], where + ".market") if raw.get("market") else None
    rec = ObsFile(path=path, product=material, period=period, source=source, total=total,
                  covers=raw.get("covers"), market=market)
    for i, row in enumerate(raw.get("rows") or []):
        rw = "{}.rows[{}]".format(where, i)
        stray = set(row) - ROW_KEYS - set(OBS_FIELDS)
        if stray:
            raise DataError("{}: unknown field(s) {}".format(rw, sorted(stray)))
        site = find_site(ds, row.get("from"), material)
        if site is None:
            ds.errors.append("{}: no site of '{}' for '{}'; add it to sites/{}.yaml "
                             "first".format(rw, material, row.get("from"), material))
            continue
        parsed = {"from": row["from"]}
        for f, parse in OBS_FIELDS.items():
            if f not in row:
                continue
            v = row[f]
            obs = dict(raw.get(f) or {})
            obs.update(v if isinstance(v, dict) else {"value": v})
            obs.setdefault("period", period)
            obs.setdefault("source", source)
            for flag in ("estimated", "forecast"):
                if row.get(flag) or raw.get(flag):
                    obs.setdefault(flag, True)
            if row.get("quote"):
                obs.setdefault("quote", row["quote"])
            o = parse(obs, "{}.{}".format(rw, f))
            getattr(site, f).append(o)
            parsed[f] = o
        rec.rows.append(parsed)
    ds.obs_files.append(rec)


# ---------------------------------------------------------------- checks

def _observations(o):
    """(field, observation) for every number on an edge, site or material."""
    for k in sorted(QUANTITY_LISTS | SHARE_LISTS):
        for obs in getattr(o, k, None) or []:
            yield k, obs
    if getattr(o, "qty_per_unit", None):
        yield "qty_per_unit", o.qty_per_unit
    t = getattr(o, "transport", None)
    if t and t.cost_per_unit:
        yield "transport.cost_per_unit", t.cost_per_unit


def check(ds: Dataset):
    err, warn = ds.errors.append, ds.warnings.append
    kind = lambda nid: getattr(ds.nodes.get(nid or ""), "kind", None)

    for s in ds.sources.values():
        if s.published and s.retrieved and s.published > s.retrieved:
            err("source '{}' published after it was retrieved".format(s.id))
        if s.feed and s.feed not in ds.feeds:
            err("source '{}': unknown feed '{}'".format(s.id, s.feed))

    for f in ds.feeds.values():
        if f.cadence not in CADENCES:
            err("feed '{}': cadence must be one of {}".format(f.id, CADENCES))
        for mid in f.materials:
            if kind(mid) != "material":
                err("feed '{}': '{}' isn't a known material".format(f.id, mid))

    for n in ds.nodes.values():
        vf, vt = getattr(n, "valid_from", None), getattr(n, "valid_to", None)
        if vf and vt and period_start(vf) > period_end(vt):
            err("{} '{}': valid_from is after valid_to".format(n.kind, n.id))

    def known_country(code, where):
        if code and kind(code) != "country":
            err("{}: country '{}' isn't in places/countries.yaml".format(where, code))

    for r in ds.of_kind("region"):
        if r.type not in REGION_TYPES:
            err("region '{}': type must be one of {}".format(r.id, REGION_TYPES))
        if r.type == "group" and not r.countries:
            err("region '{}': a group needs countries".format(r.id))
        if r.type == "area" and not r.boundary:
            err("region '{}': an area needs a boundary".format(r.id))
        for c in r.countries:
            known_country(c, "region '{}'".format(r.id))

    for c in ds.of_kind("company"):
        known_country(c.hq_country, "company '{}'".format(c.id))
        if c.parent_company and kind(c.parent_company) != "company":
            err("company '{}': parent_company '{}' isn't a known company".format(c.id, c.parent_company))
        seen_listing = set()
        for li in c.listings:
            where = "company '{}': listing {}:{}".format(c.id, li.exchange, li.ticker)
            if not re.fullmatch(r"[A-Z0-9]{4}", li.exchange or ""):
                err("{}: exchange must be an ISO 10383 MIC like XNYS".format(where))
            if li.currency and not re.fullmatch(r"[A-Z]{3}", li.currency):
                err("{}: currency must be an ISO 4217 code".format(where))
            if li.valid_from and li.valid_to and li.valid_from > li.valid_to:
                err("{}: valid_from is after valid_to".format(where))
            if (li.exchange, li.ticker) in seen_listing:
                err("{}: listed twice".format(where))
            seen_listing.add((li.exchange, li.ticker))
        if c.listings and not any(li.primary for li in c.listings):
            warn("company '{}': no listing is marked primary".format(c.id))
        for m in c.known_for:
            if kind(m) != "material":
                err("company '{}': known_for '{}' isn't a known material".format(c.id, m))
            elif any(company_of(ds, s.id) == c.id for s in ds.sites_of(m)):
                err("company '{}': known_for '{}' is already shown by its sites; "
                    "remove the tag".format(c.id, m))

    for n in ds.of_kind("facility"):
        if not n.operators:
            err("facility '{}': needs at least one operator".format(n.id))
        for o in n.operators:
            if kind(o.company) != "company":
                err("facility '{}': operator '{}' isn't a known company".format(n.id, o.company))
            if o.share is not None and not 0 < o.share <= 1:
                err("facility '{}': operator share must be in (0, 1]".format(n.id))
            if o.valid_from and o.valid_to and period_start(o.valid_from) > period_end(o.valid_to):
                err("facility '{}': operator '{}' valid_from is after valid_to".format(n.id, o.company))
        current = [o.share or 0 for o in n.operators if not o.valid_to]
        if sum(current) > 1 + SHARE_TOLERANCE:
            err("facility '{}': current operators' shares add up to {:.0%}".format(n.id, sum(current)))
        known_country(n.country, "facility '{}'".format(n.id))
        if n.area and getattr(ds.nodes.get(n.area), "type", None) != "area":
            err("facility '{}': area '{}' isn't a known area region".format(n.id, n.area))
        if (n.lat is None) != (n.lon is None):
            err("facility '{}': give both lat and lon, or neither".format(n.id))
        elif n.lat is not None and not (-90 <= n.lat <= 90 and -180 <= n.lon <= 180):
            err("facility '{}': lat/lon out of range".format(n.id))
        if n.lat is not None and n.location_precision not in ("site", "city", "country"):
            err("facility '{}': location_precision must be site, city or country".format(n.id))
        for sid in n.sources:
            if sid not in ds.sources:
                err("facility '{}': unknown source '{}'".format(n.id, sid))

    for n in ds.of_kind("material"):
        seen, cur = [n.id], n
        while cur.parent:
            p = ds.nodes.get(cur.parent)
            if not p or p.kind != "material":
                err("material '{}': parent '{}' isn't a known material".format(cur.id, cur.parent))
                break
            if p.id in seen:
                err("material parent cycle: {}".format(" -> ".join(seen + [p.id])))
                break
            seen.append(p.id)
            cur = p

    for s in ds.of_kind("site"):
        w = "site '{}'".format(s.id)
        if kind(s.material) != "material":
            err("{}: '{}' isn't a known material".format(w, s.material))
        if s.company and kind(s.company) != "company":
            err("{}: company '{}' isn't a known company".format(w, s.company))
        if s.facility and kind(s.facility) != "facility":
            err("{}: facility '{}' isn't a known facility".format(w, s.facility))
        if s.facility and s.country:
            err("{}: a plant site takes its country from the facility; drop `country`".format(w))
        known_country(s.country, w)
        if s.company and kind(s.facility) == "facility":
            ops = {o.company for o in ds.nodes[s.facility].operators}
            if s.company not in ops:
                err("{}: '{}' doesn't operate '{}'".format(w, s.company, s.facility))
        if s.confidence not in CONFIDENCE:
            err("{}: confidence must be one of {}".format(w, CONFIDENCE))
        if s.alt_choice and not any(e.type == "input_of" and e.dst == s.material and
                                    e.src == s.alt_choice and e.alt_group for e in ds.edges):
            err("{}: alt_choice '{}' isn't an alt_group input of '{}'".format(
                w, s.alt_choice, s.material))
        for sid in s.sources:
            if sid not in ds.sources:
                err("{}: unknown source '{}'".format(w, sid))

    share_totals = defaultdict(float)
    newest_share = defaultdict(list)    # (site, basis, denominator, period) -> versions
    seen_obs = set()
    company_split = defaultdict(float)   # (company, material, basis, period) -> sum of fractions
    levels = defaultdict(set)   # (company, material, field, key) -> {"company", "facility"}

    for e in ds.edges:
        spec = EDGE_TYPES[e.type]
        for end, allowed in (("src", spec["src"]), ("dst", spec["dst"])):
            nid = getattr(e, end)
            node = ds.nodes.get(nid)
            if not node:
                err("{}: unknown node '{}'".format(e.id, nid))
            elif node.kind not in allowed:
                err("{}: {} '{}' is a {}, expected {}".format(e.id, end, nid, node.kind,
                                                            "/".join(allowed)))
        if e.type in ("supplies", "qualified_for"):
            if not e.material:
                err("{}: '{}' edges need 'material'".format(e.id, e.type))
            elif kind(e.material) != "material":
                err("{}: material '{}' isn't a known material".format(e.id, e.material))
            elif kind(e.src) == "site" and ds.nodes[e.src].material != e.material:
                err("{}: site '{}' makes '{}', not '{}'".format(
                    e.id, e.src, ds.nodes[e.src].material, e.material))
        if e.type == "by_product_of" and kind(e.src) == kind(e.dst) == "site":
            a, b = ds.nodes[e.src], ds.nodes[e.dst]
            if a.material == b.material:
                err("{}: a by-product must be a different material from the main product".format(e.id))
            pa, pb = _site_place(ds, a), _site_place(ds, b)
            if not (a.facility and a.facility == b.facility) and pa and pb and pa != pb:
                err("{}: '{}' ({}) and '{}' ({}) share neither a plant nor a country".format(
                    e.id, a.id, pa, b.id, pb))
        if e.type == "supplies" and kind(e.material) == "material" and kind(e.dst) in SUPPLY_ENDS:
            if kind(e.dst) == "site":
                buyer_sites = [ds.nodes[e.dst]]
            else:
                buyer = company_of(ds, e.dst)
                buyer_sites = [st for st in ds.of_kind("site") if company_of(ds, st.id) == buyer
                               and (kind(e.dst) != "facility" or st.facility == e.dst)]
            made = {st.material for st in buyer_sites}
            # The buyer uses it if it's in the recipe of something the buyer makes, or
            # something the buyer makes (or one of its sites) depends on it.
            users = made | {st.id for st in buyer_sites}
            used = any((x.type == "input_of" and x.src == e.material and x.dst in made) or
                       (x.type == "depends_on" and x.dst == e.material and x.src in users)
                       for x in ds.edges)
            if made and not used:
                err("{}: '{}' isn't an input of anything '{}' makes ({})".format(
                    e.id, e.material, e.dst, ", ".join(sorted(made))))
        if e.type == "depends_on" and e.dependency not in DEPENDENCY_KINDS:
            err("{}: dependency must be one of {}".format(e.id, DEPENDENCY_KINDS))
        if e.confidence not in CONFIDENCE:
            err("{}: confidence must be one of {}".format(e.id, CONFIDENCE))
        for sid in e.sources:
            if sid not in ds.sources:
                err("{}: unknown source '{}'".format(e.id, sid))
        if e.valid_from and e.valid_to and period_start(e.valid_from) > period_end(e.valid_to):
            err("{}: valid_from is after valid_to".format(e.id))
        if e.transport:
            for pid in e.transport.route:
                if kind(pid) not in ("country", "region"):
                    err("{}: route stop '{}' isn't a known place".format(e.id, pid))
        if e.type == "supplies" and e.src in ds.nodes and e.dst in ds.nodes:
            same = company_of(ds, e.src) == company_of(ds, e.dst)
            if same and not e.captive:
                err("{}: supplier and buyer are the same company; set captive: true".format(e.id))
            if e.captive and not same:
                err("{}: captive supply must stay within one company".format(e.id))

    for o in ds.with_numbers():
        oid = o.id
        is_site = getattr(o, "kind", None) == "site"
        for k, obs in _observations(o):
            if is_site:
                key = (obs.basis, obs.denominator) if isinstance(obs, Share) else (obs.unit,)
                levels[(company_of(ds, oid), o.material, k, key + (obs.period,))].add(
                    "facility" if o.facility else "company")
            where = "{}.{}".format(oid, k)
            key = (oid, k, obs.period, obs.source,
                   (obs.basis, obs.denominator) if isinstance(obs, Share) else (obs.unit,))
            if key in seen_obs:
                err("{}: the same number ({}, {}) is recorded twice from one source".format(
                    where, obs.period, obs.source))
            seen_obs.add(key)
            vf, vt = getattr(o, "valid_from", None), getattr(o, "valid_to", None)
            if obs.period and (vf or vt) and not (
                    (not vt or period_start(obs.period) <= period_end(vt)) and
                    (not vf or period_end(obs.period) >= period_start(vf))):
                warn("{}: number for {} falls outside the valid_from/valid_to".format(
                    where, obs.period))
            if obs.forecast and obs.source in ds.sources and obs.period and \
                    ds.sources[obs.source].published > period_end(obs.period):
                warn("{}: marked forecast, but its source came out after {} ended".format(
                    where, obs.period))
            if obs.source is None and not obs.estimated:
                err("{}: number has no source (add one, or mark it estimated: true)".format(where))
            elif obs.source and obs.source not in ds.sources:
                err("{}: unknown source '{}'".format(where, obs.source))
            if k in DAY_LISTS:
                if obs.unit != "days":
                    err("{}: unit must be days, not '{}'".format(where, obs.unit))
                if obs.value < 0 or (k == "shipment_interval_days" and obs.value == 0):
                    err("{}: {} days isn't a valid {}".format(where, obs.value, k))
            if isinstance(obs, Share):
                if obs.basis not in SHARE_BASES:
                    err("{}: basis must be one of {}".format(where, SHARE_BASES))
                if not 0 <= obs.value <= 1:
                    err("{}: share {} must be between 0 and 1".format(where, obs.value))
                if k == "shares" and is_site:
                    newest_share[(oid, obs.basis, obs.denominator, obs.period)].append(obs)
                if k == "share_of_company":
                    if not (is_site and o.facility):
                        err("{}: share_of_company only goes on plant sites".format(where))
                    company_split[(company_of(ds, oid), o.material, obs.basis, obs.period)] += obs.value

    for (company, mat, k, key), lv in levels.items():
        if len(lv) > 1:
            err("'{}' {} of '{}' for {} is recorded at both company and facility level; "
                "it would be counted twice. Keep the facility numbers.".format(
                    company, k, mat, key[-1]))

    for (company, mat, basis, period), total in company_split.items():
        if total > 1 + SHARE_TOLERANCE:
            err("'{}' plants' share_of_company for '{}' ({}, {}) adds up to {:.1%}".format(
                company, mat, basis, period, total))

    published = lambda o: ds.sources[o.source].published if o.source in ds.sources else ""
    latest_share = {}
    for (sid, basis, denom, period), versions in newest_share.items():
        o = max(versions, key=published)    # a revision replaces the figure it revises
        latest_share[(sid, basis, denom, period)] = o
        share_totals[(ds.nodes[sid].material, basis, denom, period)] += o.value

    for (mat, basis, denom, period), total in share_totals.items():
        if total > 1 + SHARE_TOLERANCE:
            err("shares of '{}' ({}, {}, {}) add up to {:.1%}".format(
                mat, basis, denom, period, total))

    _check_jumps(latest_share, warn)
    for f in ds.obs_files:
        _reconcile(f, warn)

    # A material can't (transitively) be an input to itself.
    children = defaultdict(list)
    for e in ds.edges:
        if e.type == "input_of":
            children[e.src].append(e.dst)
    state = {}

    def visit(n, path):
        state[n] = "open"
        for m in children[n]:
            if state.get(m) == "open":
                err("input_of cycle: {}".format(" -> ".join(path + [n, m])))
            elif m not in state:
                visit(m, path + [n])
        state[n] = "done"

    for n in list(children):
        if n not in state:
            visit(n, [])

    made = {s.material for s in ds.of_kind("site")}
    for n in ds.of_kind("material"):
        has_inputs = any(e.type == "input_of" and e.dst == n.id for e in ds.edges)
        is_parent = any(getattr(m, "parent", None) == n.id for m in ds.nodes.values())
        if not has_inputs and n.id not in made and not is_parent:
            warn("material '{}' has no inputs or producers yet".format(n.id))


# ---------------------------------------------------------------- reconciliation
# Warnings, not errors: they flag a number to double-check against its source.

JUMP = 0.10          # a share moving more than 10 points in one quarter
IMPLIED_TOL = 0.05   # a row's revenue / share more than 5% off the file's typical total
ROUNDING = 0.02      # listed shares vs the coverage the source states


def _check_jumps(latest_share, warn):
    series = defaultdict(dict)
    for (eid, basis, denom, period), o in latest_share.items():
        if period and len(period) == 7 and period[5] == "Q":
            series[(eid, basis, denom)][period] = o.value
    for (eid, basis, denom), by_q in series.items():
        for q, v in by_q.items():
            nxt = next_quarter(q)
            if nxt in by_q and abs(by_q[nxt] - v) > JUMP:
                warn("{}: share moves {:+.1%} from {} to {}; check it against the "
                     "source".format(eid, by_q[nxt] - v, q, nxt))


def _reconcile(f: ObsFile, warn):
    """Do the release's numbers agree with each other? Revenue / share should
    give the same market total for every row, and the rows should add up to
    whatever total and coverage the source prints."""
    where = os.path.relpath(f.path, os.path.dirname(os.path.dirname(f.path)))
    shares = [r["shares"] for r in f.rows if "shares" in r]
    outputs = [r["output"] for r in f.rows if "output" in r]
    if f.covers is not None and shares:
        listed = sum(s.value for s in shares)
        if abs(listed - f.covers) > ROUNDING:
            warn("obs/{}: listed shares add up to {:.1%}, but the source says they "
                 "cover {:.1%}".format(where, listed, f.covers))
    if f.total and outputs and len(outputs) == len(f.rows):
        listed = sum(o.value for o in outputs)
        if abs(listed - f.total.value) > 0.01 * f.total.value:
            warn("obs/{}: listed output adds up to {:.4g}, but `total` says {:.4g}".format(
                where, listed, f.total.value))
    implied = [(r["from"], r["output"].value / r["shares"].value, _rounding(r["shares"].value))
               for r in f.rows if "output" in r and "shares" in r and r["shares"].value >= 0.05
               and not r["shares"].estimated]
    if len(implied) >= 2:
        mid = median(v for _, v, _ in implied)
        for who, v, step in implied:
            f_share = next(r["shares"].value for r in f.rows if r["from"] == who)
            tol = IMPLIED_TOL + step / 2 / f_share    # a share rounded to 1% can be off by 0.5 points
            if abs(v - mid) > tol * mid:
                warn("obs/{}: {}'s revenue / share implies a market of {:.4g}, vs "
                     "{:.4g} for the other rows".format(where, who, v, mid))
        stated = f.market.value if f.market else (
            f.total.value / f.covers if f.total and f.covers else None)
        if stated and abs(stated - mid) > IMPLIED_TOL * mid:
            warn("obs/{}: the source's market total is {:.4g}, but revenue / share "
                 "implies {:.4g}".format(where, stated, mid))


def _rounding(share: float) -> float:
    """How coarsely a share was rounded: 0.36 -> 0.01, 0.702 -> 0.001."""
    pct = round(share * 100, 6)
    for step in (1, 0.1, 0.01):
        if abs(pct / step - round(pct / step)) < 1e-6:
            return step / 100
    return 0.0001
