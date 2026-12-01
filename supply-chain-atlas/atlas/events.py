"""Shock events: what happened, where it landed, and the numbers sources give for it.

An event is a fact, like an edge. Its impact on supply chains is never stored here:
`impact.py` computes it from the event plus the graph, with no LLM involved, so the
same files always give the same answer. See docs/model/events.md.

Layout: data/events/<id>.yaml, one event per file, the file named after its id.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field, fields
from typing import Dict, List, Optional

import yaml

from .load import DATA_DIR, Dataset

# Each footprint kind is a different lookup against the graph (see impact.py).
FOOTPRINT_KINDS = ("area", "countries", "entities", "materials")
# Agreed but not built: they need data the atlas doesn't have yet.
PLANNED_FOOTPRINT_KINDS = {
    "places": "ports, straits and canals need places and routes (#12)",
    "flows": "trade flows between jurisdictions need bilateral trade data (#17)",
}
EVENT_STATUSES = ("developing", "settled")

# Evidence tiers. Numbers written into an event file are tier 0 or 3; tiers 1 and 2
# are only ever set by code, when it finds the exposure itself.
TIERS = {0: "reported", 1: "located", 2: "statistical", 3: "reasoned"}
INPUT_TIERS = (0, 3)

# Range fields on a footprint, and the bounds their values must sit in.
RANGE_FIELDS = {
    "capacity_loss": (0.0, 1.0),       # fraction of the matched output offline
    "share_of_world": (0.0, 1.0),      # fraction of world supply inside the footprint
    "duration_days": (0.0, None),      # until the matched output is back to normal
    "substitution_days": (0.0, None),  # for buyers to switch to another supply
}

_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_COUNTRY = re.compile(r"[A-Z]{2}")


@dataclass
class Range:
    """A number we only know to within bounds, with the evidence for it."""
    low: float
    high: float
    tier: int
    source: Optional[str] = None     # required at tier 0
    quote: str = ""                  # the source's words; required at tier 0
    reason: str = ""                 # the argument; required at tier 3
    notes: str = ""


@dataclass
class Area:
    """A circle on the map. `radius_km` is usually a judgment call, so say how it was chosen."""
    lat: float
    lon: float
    radius_km: float
    source: Optional[str] = None     # for the centre, e.g. a USGS epicentre
    notes: str = ""


@dataclass
class Footprint:
    kind: str                        # one of FOOTPRINT_KINDS
    area: Optional[Area] = None      # kind: area
    countries: List[str] = field(default_factory=list)   # kind: countries (ISO alpha-2)
    entities: List[str] = field(default_factory=list)    # kind: entities (company/facility/site ids)
    materials: List[str] = field(default_factory=list)   # kind: materials; a filter for the rest
    capacity_loss: Optional[Range] = None
    share_of_world: Optional[Range] = None
    duration_days: Optional[Range] = None
    substitution_days: Optional[Range] = None
    notes: str = ""


@dataclass
class Claim:
    """A statement from a source that isn't a number on a footprint."""
    text: str
    tier: int
    source: Optional[str] = None
    quote: str = ""
    reason: str = ""


@dataclass
class OutOfModel:
    """Something the event hits that the atlas has no node for. It's listed, never
    matched to the nearest node."""
    name: str
    why: str = ""


@dataclass
class Event:
    id: str
    name: str
    start: str                       # date the shock began
    footprints: List[Footprint]
    label: str = ""                  # free text: "earthquake", "export ban", ...
    end: Optional[str] = None
    status: str = "developing"
    sources: List[str] = field(default_factory=list)
    claims: List[Claim] = field(default_factory=list)
    out_of_model: List[OutOfModel] = field(default_factory=list)
    notes: str = ""


# ---------------------------------------------------------------- loading

def _s(v):
    return None if v is None else str(v)


def _build(cls, raw, where, errors):
    if not isinstance(raw, dict):
        errors.append("{}: expected a mapping".format(where))
        return None
    names = {f.name for f in fields(cls)}
    extra = set(raw) - names
    if extra:
        errors.append("{}: unknown field(s) {}".format(where, ", ".join(sorted(extra))))
        return None
    try:
        return cls(**raw)
    except TypeError as e:
        errors.append("{}: {}".format(where, e))
        return None


def _parse(raw, where, errors) -> Optional[Event]:
    raw = dict(raw)
    for k in ("start", "end"):
        if k in raw:
            raw[k] = _s(raw[k])
    fps = []
    for i, f in enumerate(raw.pop("footprints", None) or []):
        w = "{} footprints[{}]".format(where, i)
        if not isinstance(f, dict):
            errors.append("{}: expected a mapping".format(w))
            continue
        f = dict(f)
        if f.get("area") is not None:
            f["area"] = _build(Area, f["area"], w + " area", errors)
        for k in RANGE_FIELDS:
            if f.get(k) is not None:
                f[k] = _build(Range, f[k], "{} {}".format(w, k), errors)
        fp = _build(Footprint, f, w, errors)
        if fp:
            fps.append(fp)
    raw["claims"] = [c for c in (_build(Claim, c, "{} claims[{}]".format(where, i), errors)
                                 for i, c in enumerate(raw.get("claims") or [])) if c]
    raw["out_of_model"] = [o for o in (_build(OutOfModel, o, "{} out_of_model[{}]".format(where, i), errors)
                                       for i, o in enumerate(raw.get("out_of_model") or [])) if o]
    raw["footprints"] = fps
    return _build(Event, raw, where, errors)


def load_events(ds: Dataset, data_dir: str = DATA_DIR):
    """Returns (events by id, errors). Checks every reference against `ds`."""
    events: Dict[str, Event] = {}
    errors: List[str] = []
    d = os.path.join(data_dir, "events")
    if not os.path.isdir(d):
        return events, errors
    for fname in sorted(os.listdir(d)):
        if not fname.endswith(".yaml"):
            continue
        where = "events/" + fname
        with open(os.path.join(d, fname)) as f:
            raw = yaml.safe_load(f)
        ev = _parse(raw or {}, where, errors)
        if not ev:
            continue
        if ev.id != fname[:-5]:
            errors.append("{}: id '{}' doesn't match the filename".format(where, ev.id))
        if ev.id in events:
            errors.append("{}: duplicate event id".format(where))
        errors.extend(check_event(ev, ds, where))
        events[ev.id] = ev
    return events, errors


# ---------------------------------------------------------------- checks

def _check_evidence(o, where, ds):
    errs = []
    if o.tier not in INPUT_TIERS:
        errs.append("{}: tier {} is set by code, not written in event files (use 0 or 3)".format(
            where, o.tier))
    if o.source is not None and o.source not in ds.sources:
        errs.append("{}: unknown source '{}'".format(where, o.source))
    if o.tier == 0 and not (o.source and o.quote):
        errs.append("{}: tier 0 (reported) needs a source and a quote".format(where))
    if o.tier == 3 and not o.reason:
        errs.append("{}: tier 3 (reasoned) needs a reason".format(where))
    return errs


def check_event(ev: Event, ds: Dataset, where: str) -> List[str]:
    errs = []
    if not _ID.fullmatch(ev.id or ""):
        errs.append("{}: id '{}' isn't kebab-case".format(where, ev.id))
    if ev.status not in EVENT_STATUSES:
        errs.append("{}: status must be one of {}".format(where, ", ".join(EVENT_STATUSES)))
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", ev.start or ""):
        errs.append("{}: start must be a date (YYYY-MM-DD)".format(where))
    for s in ev.sources:
        if s not in ds.sources:
            errs.append("{}: unknown source '{}'".format(where, s))
    if not ev.footprints:
        errs.append("{}: needs at least one footprint".format(where))
    for i, c in enumerate(ev.claims):
        errs += _check_evidence(c, "{} claims[{}]".format(where, i), ds)

    for i, fp in enumerate(ev.footprints):
        w = "{} footprints[{}]".format(where, i)
        if fp.kind in PLANNED_FOOTPRINT_KINDS:
            errs.append("{}: kind '{}' isn't built yet: {}".format(w, fp.kind, PLANNED_FOOTPRINT_KINDS[fp.kind]))
            continue
        if fp.kind not in FOOTPRINT_KINDS:
            errs.append("{}: unknown kind '{}'".format(w, fp.kind))
            continue
        need = {"area": fp.area, "countries": fp.countries, "entities": fp.entities,
                "materials": fp.materials}[fp.kind]
        if not need:
            errs.append("{}: kind '{}' needs `{}`".format(w, fp.kind, fp.kind if fp.kind != "area" else "area"))
        if fp.area and fp.kind != "area":
            errs.append("{}: `area` only goes on kind 'area'".format(w))
        if fp.area:
            a = fp.area
            if not (-90 <= a.lat <= 90 and -180 <= a.lon <= 180 and a.radius_km > 0):
                errs.append("{}: area needs a valid lat, lon and a positive radius_km".format(w))
            if a.source is not None and a.source not in ds.sources:
                errs.append("{}: area: unknown source '{}'".format(w, a.source))
        for c in fp.countries:
            if not _COUNTRY.fullmatch(c):
                errs.append("{}: country '{}' isn't an ISO alpha-2 code".format(w, c))
        for e in fp.entities:
            if getattr(ds.nodes.get(e), "kind", None) not in ("company", "facility", "site"):
                errs.append("{}: entity '{}' isn't a known company, facility or site".format(w, e))
        for m in fp.materials:
            if getattr(ds.nodes.get(m), "kind", None) != "material":
                errs.append("{}: '{}' isn't a known material".format(w, m))
        if fp.share_of_world and len(fp.materials) != 1:
            errs.append("{}: share_of_world needs exactly one material in `materials`".format(w))
        for k, (lo, hi) in RANGE_FIELDS.items():
            r = getattr(fp, k)
            if r is None:
                continue
            rw = "{} {}".format(w, k)
            errs += _check_evidence(r, rw, ds)
            if r.low > r.high:
                errs.append("{}: low is above high".format(rw))
            if r.low < lo or (hi is not None and r.high > hi):
                errs.append("{}: must be within {}..{}".format(rw, lo, "" if hi is None else hi))
    return errs
