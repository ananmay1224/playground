"""Shock events: what happened, where it landed, and the numbers sources give for it.

An event is a fact, like an edge. Its impact on supply chains is never stored here:
`impact.py` computes it from the event plus the graph, with no LLM involved, so the
same files always give the same answer. See docs/model/events.md.

Layout: data/events/<id>.yaml, one event per file, the file named after its id.
Drafts written by ingestion (tools/ingest.py) wait in data/events/drafts/<id>.yaml
until a person accepts them with `atlas review`. See docs/model/ingestion.md.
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
class Drafted:
    """Where an event file came from, when ingestion wrote it rather than a person.

    `sources` holds new citations the draft needs, in the `Source` schema. They move
    into data/sources.yaml when the draft is accepted, so an accepted event has none.
    """
    by: str                          # the script that wrote it, e.g. "tools/ingest.py gdelt"
    at: str                          # when (UTC timestamp)
    model: Optional[str] = None      # the model id, or None when no model was involved
    items: List[Dict[str, str]] = field(default_factory=list)   # feed items read: feed, id, url
    sources: List[Dict[str, str]] = field(default_factory=list)  # new Source entries
    checks: List[str] = field(default_factory=list)  # what code changed or dropped in the model's output
    reviewed: Optional[str] = None   # date a person accepted it; required outside drafts/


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
    drafted: Optional[Drafted] = None   # set when ingestion wrote the file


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
    if raw.get("drafted") is not None:
        d = dict(raw["drafted"]) if isinstance(raw["drafted"], dict) else raw["drafted"]
        if isinstance(d, dict):
            for k in ("at", "reviewed"):
                if k in d:
                    d[k] = _s(d[k])
            d["sources"] = [_source_dict(x) for x in (d.get("sources") or [])]
        raw["drafted"] = _build(Drafted, d, where + " drafted", errors)
    return _build(Event, raw, where, errors)


def parse_event(raw, where: str = "event"):
    """Returns (Event or None, errors) for one event mapping, before reference checks."""
    errors: List[str] = []
    return _parse(raw or {}, where, errors), errors


def _source_dict(raw):
    # YAML reads bare dates as date objects; Source dates are strings.
    if not isinstance(raw, dict):
        return raw
    return {k: _s(v) if k in ("published", "retrieved") else v for k, v in raw.items()}


def draft_sources(ev: Event, where: str, errors: List[str]):
    """The Source entries a draft carries, checked against the Source schema."""
    from .model import Source
    out = {}
    for i, raw in enumerate(ev.drafted.sources if ev.drafted else []):
        s = _build(Source, raw, "{} drafted sources[{}]".format(where, i), errors)
        if s:
            out[s.id] = s
    return out


def _load_dir(ds: Dataset, d: str, prefix: str, draft: bool):
    events: Dict[str, Event] = {}
    errors: List[str] = []
    if not os.path.isdir(d):
        return events, errors
    for fname in sorted(os.listdir(d)):
        if not fname.endswith(".yaml"):
            continue
        where = prefix + fname
        with open(os.path.join(d, fname)) as f:
            raw = yaml.safe_load(f)
        ev = _parse(raw or {}, where, errors)
        if not ev:
            continue
        if ev.id != fname[:-5]:
            errors.append("{}: id '{}' doesn't match the filename".format(where, ev.id))
        if ev.id in events:
            errors.append("{}: duplicate event id".format(where))
        extra = draft_sources(ev, where, errors)
        for sid in extra:
            if sid in ds.sources:
                errors.append("{}: drafted source '{}' is already in sources.yaml".format(where, sid))
        if draft:
            if ev.drafted is None:
                errors.append("{}: a draft needs a `drafted` block".format(where))
            elif ev.drafted.reviewed:
                errors.append("{}: a draft can't be `reviewed` yet".format(where))
        elif ev.drafted is not None:
            if not ev.drafted.reviewed:
                errors.append("{}: drafted by {} but not reviewed; drafts belong in "
                              "events/drafts/ until `atlas review --accept`".format(where, ev.drafted.by))
            if extra:
                errors.append("{}: drafted sources must move to sources.yaml when accepted".format(where))
        errors.extend(check_event(ev, ds, where, set(extra)))
        events[ev.id] = ev
    return events, errors


def load_events(ds: Dataset, data_dir: str = DATA_DIR, drafts: bool = False):
    """Returns (events by id, errors). Checks every reference against `ds`.

    With drafts=True, drafts from data/events/drafts/ are included (see load_drafts).
    """
    events, errors = _load_dir(ds, os.path.join(data_dir, "events"), "events/", draft=False)
    if drafts:
        more, more_errors = load_drafts(ds, data_dir)
        errors += more_errors
        for eid, ev in more.items():
            if eid in events:
                errors.append("events/drafts/{}.yaml: an accepted event already has this id".format(eid))
            else:
                events[eid] = ev
    return events, errors


def load_drafts(ds: Dataset, data_dir: str = DATA_DIR):
    """Returns (drafts by id, errors): events ingestion wrote that nobody has reviewed.

    Same checks as load_events, except that sources may also come from the draft's
    own `drafted.sources`.
    """
    return _load_dir(ds, os.path.join(data_dir, "events", "drafts"), "events/drafts/", draft=True)


# ---------------------------------------------------------------- checks

def _check_evidence(o, where, ds, extra=frozenset()):
    errs = []
    if o.tier not in INPUT_TIERS:
        errs.append("{}: tier {} is set by code, not written in event files (use 0 or 3)".format(
            where, o.tier))
    if o.source is not None and o.source not in ds.sources and o.source not in extra:
        errs.append("{}: unknown source '{}'".format(where, o.source))
    if o.tier == 0 and not (o.source and o.quote):
        errs.append("{}: tier 0 (reported) needs a source and a quote".format(where))
    if o.tier == 3 and not o.reason:
        errs.append("{}: tier 3 (reasoned) needs a reason".format(where))
    return errs


def check_event(ev: Event, ds: Dataset, where: str, extra_sources=frozenset()) -> List[str]:
    """Problems with one event. `extra_sources` are source ids a draft carries itself."""
    errs = []
    known = lambda s: s in ds.sources or s in extra_sources  # noqa: E731
    if not _ID.fullmatch(ev.id or ""):
        errs.append("{}: id '{}' isn't kebab-case".format(where, ev.id))
    if ev.status not in EVENT_STATUSES:
        errs.append("{}: status must be one of {}".format(where, ", ".join(EVENT_STATUSES)))
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", ev.start or ""):
        errs.append("{}: start must be a date (YYYY-MM-DD)".format(where))
    for s in ev.sources:
        if not known(s):
            errs.append("{}: unknown source '{}'".format(where, s))
    if not ev.footprints:
        errs.append("{}: needs at least one footprint".format(where))
    for i, c in enumerate(ev.claims):
        errs += _check_evidence(c, "{} claims[{}]".format(where, i), ds, extra_sources)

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
            if a.source is not None and not known(a.source):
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
            errs += _check_evidence(r, rw, ds, extra_sources)
            if r.low > r.high:
                errs.append("{}: low is above high".format(rw))
            if r.low < lo or (hi is not None and r.high > hi):
                errs.append("{}: must be within {}..{}".format(rw, lo, "" if hi is None else hi))
    return errs
