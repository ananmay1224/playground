"""Turn hazard feeds and news into drafted event files: data/events/drafts/<id>.yaml.

    .venv/bin/python tools/ingest.py --dry-run               # what passes the filter, and the prompts; no API call
    .venv/bin/python tools/ingest.py --feeds usgs,gdacs      # hazard drafts, written by code alone (no key needed)
    ANTHROPIC_API_KEY=... .venv/bin/python tools/ingest.py   # also drafts news through Claude
    .venv/bin/python -m atlas review                         # then a person accepts or rejects each draft

Two kinds of feed, handled differently (docs/model/ingestion.md):

- Hazards (USGS earthquakes, GDACS cyclones, floods, volcanoes, fires, droughts) are
  structured. Code turns each one into an `area` or `countries` footprint with no model.
- News (GDELT) is text. A prefilter in code keeps only articles naming something in
  the store, then one fresh model call per article fills the event schema. Code then
  checks the answer: every tier-0 quote must be in the article, ids must resolve or go
  to `out_of_model`, and only tiers 0 and 3 are allowed. Whatever it changes is listed
  in `drafted.checks`.

The model sees the article, the store's ids and names, and the names and dates of
events already on file (to spot duplicates). It never sees computed impact.

The API key is read from ANTHROPIC_API_KEY by the Anthropic SDK and never printed or
written. `pip install -r tools/requirements-ingest.txt` installs the SDK.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import os
import re
import sys
import urllib.parse
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from typing import Dict, List, Optional, Tuple

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from _fetch import FetchError, get  # noqa: E402
from atlas.events import (FOOTPRINT_KINDS, INPUT_TIERS, RANGE_FIELDS, check_event,  # noqa: E402
                          draft_sources, load_drafts, load_events, parse_event)
from atlas.load import DATA_DIR, Dataset, load  # noqa: E402
from atlas.review import load_ledger, save_ledger  # noqa: E402

DEFAULT_MODEL = "claude-opus-5-5"
FEEDS = ("usgs", "gdacs", "gdelt")
MAX_TEXT = 12000            # characters of article text sent to the model
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0),
          "claude-haiku-5-5": (0.10, 0.50), "claude-fable-5-2": (8.0, 40.0)}   # USD per million tokens

# Words that mark a supply shock. A country name alone passes the news filter only
# next to one of these.
SHOCK_TERMS = ("fire", "explosion", "outage", "shutdown", "shut down", "halt", "halted", "strike",
               "flood", "flooding", "earthquake", "typhoon", "hurricane", "cyclone", "drought",
               "contamination", "sanctions", "export ban", "export controls", "tariff", "embargo",
               "shortage", "blockade", "outbreak", "bird flu", "avian influenza", "recall",
               "force majeure", "power cut", "blackout", "landslide", "war")

# Earthquake radius: a judgment call for "strong shaking reaches plants here", by
# magnitude, interpolated. Hualien 2024 (M7.4) was entered by hand at 170 km.
EQ_RADIUS = [(6.0, 50), (6.5, 80), (7.0, 130), (7.5, 200), (8.0, 300), (8.5, 450)]
EQ_DEEP_KM = 70             # deeper quakes shake the surface less: radius x 0.7
EQ_SKIP_DEPTH_KM = 300
GDACS_RADIUS = {"TC": 250, "FL": 100, "VO": 30, "WF": 50}
GDACS_LABEL = {"TC": "tropical cyclone", "FL": "flood", "VO": "volcano", "WF": "wildfire",
               "DR": "drought", "EQ": "earthquake"}


@dataclass
class Item:
    """One thing a feed reported: a quake, a cyclone, a news article."""
    feed: str
    id: str                      # feed-scoped, e.g. usgs:us7000m9g4
    title: str
    url: str
    published: str               # YYYY-MM-DD
    publisher: str = ""
    text: str = ""
    label: str = ""
    lat: Optional[float] = None
    lon: Optional[float] = None
    radius_km: Optional[float] = None
    radius_note: str = ""
    countries: List[str] = field(default_factory=list)
    source_id: str = ""


# ---------------------------------------------------------------- the store

def _km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def _pattern(term):
    # Short all-caps names (AMD, VIS, UMC) match case-sensitively; the rest ignore case.
    flags = 0 if (term.isupper() and len(term) <= 5) else re.IGNORECASE
    return re.compile(r"(?<![\w-])" + re.escape(term) + r"(?![\w-])", flags)


class Store:
    """What the prefilter and the prompt need to know about data/."""

    def __init__(self, ds: Dataset):
        self.ds = ds
        self.facilities = [n for n in ds.of_kind("facility") if n.lat is not None]
        self.sector = {}         # country -> materials with a country-level site there
        self.site_countries = set()
        for s in ds.of_kind("site"):
            c = s.country or getattr(ds.nodes.get(s.facility), "country", None)
            if c:
                self.site_countries.add(c)
            if s.country and not s.company and not s.facility:
                self.sector.setdefault(s.country, set()).add(s.material)
        self.terms = []          # (pattern, kind, id)
        for c in ds.of_kind("company"):
            for t in [c.name] + list(c.aliases):
                self.terms.append((_pattern(t), "company", c.id))
        for m in ds.of_kind("material"):
            if m.utility:
                continue
            for t in material_terms(m):
                self.terms.append((_pattern(t), "material", m.id))
        self.country_terms = [(_pattern(c.name), c.id) for c in ds.of_kind("country")]
        self.shock = [_pattern(t) for t in SHOCK_TERMS]
        self.names = {}          # lowercased name or alias -> id, for resolving the model's names
        for n in ds.nodes.values():
            if n.kind in ("company", "facility", "site", "material", "country"):
                self.names.setdefault(n.name.lower(), n.id)
                for a in getattr(n, "aliases", []) or []:
                    self.names.setdefault(a.lower(), n.id)

    def kind(self, nid):
        return getattr(self.ds.nodes.get(nid), "kind", None)

    def resolve(self, ref, kinds) -> Optional[str]:
        """An id of one of `kinds` for what the model wrote (an id or a name), or None."""
        ref = (ref or "").strip()
        for cand in (ref, ref.lower(), ref.upper(), self.names.get(ref.lower())):
            if cand and self.kind(cand) in kinds:
                return cand
        return None

    def text_matches(self, text) -> Dict[str, List[str]]:
        found = {"company": set(), "material": set(), "country": set(), "shock": set()}
        for pat, kind, nid in self.terms:
            if pat.search(text):
                found[kind].add(nid)
        for pat, cc in self.country_terms:
            if pat.search(text):
                found["country"].add(cc)
        for pat in self.shock:
            m = pat.search(text)
            if m:
                found["shock"].add(m.group(0).lower())
        return {k: sorted(v) for k, v in found.items()}

    def catalogue(self) -> str:
        """Every id the model may use, with its name. Stable, so the prompt caches."""
        rows = []
        for kind in ("material", "company", "facility", "country"):
            for n in sorted(self.ds.of_kind(kind), key=lambda n: n.id):
                extra = ""
                if kind == "company" and n.aliases:
                    extra = " (also: {})".format(", ".join(n.aliases))
                if kind == "facility":
                    ops = ", ".join(o.company for o in n.operators)
                    extra = " ({}, {}{})".format(n.city or "?", n.country, "; " + ops if ops else "")
                rows.append("{} | {} | {}{}".format(kind, n.id, n.name, extra))
        return "\n".join(rows)


def material_terms(m) -> List[str]:
    """Names to search news for: 'Maize (corn)' gives 'Maize' and 'corn'."""
    out = []
    base = re.sub(r"\s*\(.*?\)", "", m.name).strip()
    if base:
        out.append(base)
    for inner in re.findall(r"\((.*?)\)", m.name):
        if len(inner) <= 20 and not re.search(r"\d", inner):
            out.append(inner)
    spaced = m.id.replace("-", " ")
    if spaced.lower() != base.lower():
        out.append(spaced)
    return out


# ---------------------------------------------------------------- feeds

def _day(ts_ms=None, iso=None):
    if ts_ms is not None:
        return datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).date().isoformat()
    return iso[:10]


def _eq_radius(mag, depth):
    pts = EQ_RADIUS
    if mag <= pts[0][0]:
        r = pts[0][1]
    elif mag >= pts[-1][0]:
        r = pts[-1][1]
    else:
        for (m0, r0), (m1, r1) in zip(pts, pts[1:]):
            if m0 <= mag <= m1:
                r = r0 + (r1 - r0) * (mag - m0) / (m1 - m0)
                break
    if depth is not None and depth > EQ_DEEP_KM:
        r *= 0.7
    return round(r)


def fetch_usgs(since: str, until: str, min_mag=6.0) -> List[Item]:
    url = ("https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&orderby=time"
           "&starttime={}&endtime={}&minmagnitude={}".format(since, until, min_mag))
    data = json.loads(get(url, ttl=3600))
    out = []
    for f in data.get("features", []):
        p, (lon, lat, depth) = f["properties"], f["geometry"]["coordinates"][:3]
        if depth is not None and depth > EQ_SKIP_DEPTH_KM:
            continue
        eid = f["id"]
        out.append(Item(
            feed="usgs", id="usgs:" + eid, title=p.get("title") or "M {} earthquake".format(p.get("mag")),
            url=p.get("url") or "", published=_day(ts_ms=p["time"]), publisher="USGS",
            label="earthquake", lat=lat, lon=lon, radius_km=_eq_radius(p.get("mag") or 6.0, depth),
            radius_note=("Centre is the USGS epicentre (depth {:.0f} km). The radius is a rule of thumb "
                         "by magnitude in tools/ingest.py (EQ_RADIUS), not a shaking map: check it "
                         "against the USGS ShakeMap before relying on it.").format(depth or 0),
            source_id="usgs-" + eid))
    return out


def fetch_gdacs(since: str, until: str) -> List[Item]:
    url = ("https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?fromdate={}&todate={}"
           "&alertlevel=Orange;Red".format(since, until))
    data = json.loads(get(url, ttl=3600))
    out = []
    for f in data.get("features", []):
        p = f["properties"]
        kind = p.get("eventtype")
        if kind == "EQ":
            continue                  # USGS is the earthquake feed
        lon, lat = f["geometry"]["coordinates"][:2]
        countries = sorted({c["iso2"] for c in p.get("affectedcountries") or [] if c.get("iso2")})
        sev = (p.get("severitydata") or {}).get("severitytext", "")
        it = Item(feed="gdacs", id="gdacs:{}-{}".format(kind, p["eventid"]),
                  title="{} ({} alert{})".format(p.get("name") or p.get("eventname"), p.get("alertlevel"),
                                                 ", " + sev if sev else ""),
                  url=(p.get("url") or {}).get("report", ""), published=_day(iso=p["fromdate"]),
                  publisher="GDACS", label=GDACS_LABEL.get(kind, kind.lower()), countries=countries,
                  source_id="gdacs-{}-{}".format(kind.lower(), p["eventid"]))
        if kind in GDACS_RADIUS:
            it.lat, it.lon, it.radius_km = lat, lon, GDACS_RADIUS[kind]
            it.radius_note = ("Centre is the point GDACS gives for the event; the radius is a fixed rule "
                              "for a {} in tools/ingest.py (GDACS_RADIUS). GDACS publishes the real "
                              "outline at its geometry link: check it.").format(it.label)
        out.append(it)
    return out


# GDELT rejects long queries ("too short or too long"), so the query uses a short list
# of shock words and a few names at a time. The code filter afterwards uses SHOCK_TERMS.
GDELT_SHOCK = ("fire", "explosion", "outage", "shutdown", "strike", "flood", "earthquake",
               "sanctions", "export ban", "shortage", "outbreak")
GDELT_MAX_QUERY = 250


def gdelt_queries(store: Store) -> List[str]:
    """Store names OR'd together, AND one of the shock words, English only."""
    names = [c.name for c in sorted(store.ds.of_kind("company"), key=lambda n: n.id)]
    for m in sorted(store.ds.of_kind("material"), key=lambda n: n.id):
        if not m.utility:
            names.append(min(material_terms(m), key=len))   # "eggs", not "Hen eggs"
    names = [n for n in dict.fromkeys(names) if len(n) >= 3]
    q = lambda t: '"{}"'.format(t) if " " in t else t   # noqa: E731
    tail = " ({}) sourcelang:english".format(" OR ".join(q(t) for t in GDELT_SHOCK))
    out, batch = [], []
    for n in names:
        if batch and len("({})".format(" OR ".join(batch + [q(n)]))) + len(tail) > GDELT_MAX_QUERY:
            out.append("({}){}".format(" OR ".join(batch), tail))
            batch = []
        batch.append(q(n))
    if batch:
        out.append("({}){}".format(" OR ".join(batch), tail))
    return out


def fetch_gdelt(store: Store, days: int, per_query=25) -> List[Item]:
    out, seen = [], set()
    for query in gdelt_queries(store):
        url = "https://api.gdeltproject.org/api/v2/doc/doc?" + urllib.parse.urlencode(
            {"query": query, "mode": "artlist", "format": "json", "maxrecords": per_query,
             "timespan": "{}d".format(max(1, min(days, 90)))})
        try:
            body = get(url, ttl=3 * 3600).decode("utf-8", "replace")
        except FetchError as e:
            print("  gdelt: skipped a query ({})".format(str(e)[-60:]), file=sys.stderr)
            continue
        try:
            data = json.loads(body, strict=False)
        except ValueError:
            print("  gdelt: skipped a query, it answered: {}".format(body.strip()[:100]), file=sys.stderr)
            continue
        for a in data.get("articles", []):
            key = re.sub(r"\W+", " ", a.get("title", "").lower()).strip()
            if a.get("url") in seen or key in seen:
                continue
            seen |= {a.get("url"), key}
            sd = a.get("seendate", "")
            out.append(Item(feed="gdelt", id="gdelt:" + hashlib.sha1(a["url"].encode()).hexdigest()[:12],
                            title=html.unescape(a.get("title", "")).strip(), url=a["url"],
                            published="{}-{}-{}".format(sd[:4], sd[4:6], sd[6:8]) if len(sd) >= 8 else "",
                            publisher=a.get("domain", "")))
    return out


class _Text(HTMLParser):
    """Paragraph text from an article page. Good enough for news sites; no JS."""
    SKIP = {"script", "style", "noscript", "nav", "header", "footer", "aside", "form"}

    def __init__(self):
        super().__init__()
        self.depth, self.in_p, self.paras, self.all, self.buf = 0, False, [], [], []

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.depth += 1
        elif tag == "p":
            self.in_p, self.buf = True, []

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.depth:
            self.depth -= 1
        elif tag == "p" and self.in_p:
            self.in_p = False
            t = " ".join("".join(self.buf).split())
            if t:
                self.paras.append(t)

    def handle_data(self, data):
        if self.depth:
            return
        self.all.append(data)
        if self.in_p:
            self.buf.append(data)


def article_text(raw: bytes) -> str:
    p = _Text()
    try:
        p.feed(raw.decode("utf-8", "replace"))
    except Exception:            # noqa: BLE001  (broken markup)
        pass
    text = "\n".join(p.paras)
    if len(text) < 300:
        text = " ".join(" ".join(p.all).split())
    return text


def fill_text(item: Item) -> Optional[str]:
    """Fetches the article. Returns why it couldn't, or None."""
    try:
        item.text = article_text(get(item.url, ttl=None, retries=2))
        return None
    except FetchError as e:
        return str(e)[-80:]


# ---------------------------------------------------------------- prefilter

def hazard_matches(item: Item, store: Store) -> Dict[str, List[str]]:
    """Facilities inside the hazard's circle, or countries with sites in the store."""
    out = {"facilities": [], "countries": []}
    if item.lat is not None and item.radius_km:
        out["facilities"] = sorted(f.id for f in store.facilities
                                   if _km(item.lat, item.lon, f.lat, f.lon) <= item.radius_km)
    elif item.countries:
        out["countries"] = sorted(c for c in item.countries if c in store.site_countries)
    return out


def news_passes(m: Dict[str, List[str]]) -> bool:
    return bool(m["company"] or m["material"] or (m["country"] and m["shock"]))


# ---------------------------------------------------------------- drafts

def slug(text, n=50):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:n].rstrip("-") or "event"


def unique_id(base, taken):
    eid, i = base, 2
    while eid in taken:
        eid, i = "{}-{}".format(base, i), i + 1
    taken.add(eid)
    return eid


def source_entry(item: Item, today: str) -> Dict[str, str]:
    sid = item.source_id or "{}-{}-{}".format(
        slug(re.sub(r"^www\.", "", item.publisher or "news"), 30), item.published.replace("-", ""),
        hashlib.sha1(item.url.encode()).hexdigest()[:6])
    item.source_id = sid
    return {"id": sid, "title": item.title, "url": item.url, "publisher": item.publisher,
            "published": item.published, "retrieved": today}


def _drafted(item, by, model, now, sources, checks):
    return {"by": by, "at": now, "model": model,
            "items": [{"feed": item.feed, "id": item.id, "url": item.url}],
            "sources": sources, "checks": checks}


def hazard_draft(item: Item, matches, store: Store, taken, today, now) -> Dict:
    """An event file for a hazard, written by code alone."""
    src = source_entry(item, today)
    year = item.published[:4]
    title = re.sub(r"^M [\d.]+ - ", "", item.title.split("(")[0])
    base = slug(title if item.label.lower() in title.lower() else item.label + " " + title)
    eid = unique_id(base if year in base else "{}-{}".format(base, year), taken)
    if matches["facilities"]:
        fp = {"kind": "area", "area": {"lat": round(item.lat, 4), "lon": round(item.lon, 4),
                                       "radius_km": item.radius_km, "source": src["id"],
                                       "notes": item.radius_note},
              "notes": "Facilities inside the circle: {}. No loss figure yet.".format(", ".join(matches["facilities"]))}
    else:
        mats = sorted(set().union(*(store.sector.get(c, set()) for c in matches["countries"])))
        fp = {"kind": "countries", "countries": matches["countries"],
              "notes": "GDACS lists these countries as affected. A country footprint marks all of a "
                       "country's sites, which overstates a regional {}.".format(item.label)}
        if mats:
            fp["materials"] = mats
            fp["notes"] += " Limited to materials with country-level (crop and livestock) sites there."
    return {"id": eid, "name": item.title, "label": item.label, "start": item.published,
            "status": "developing", "sources": [src["id"]], "footprints": [fp],
            "drafted": _drafted(item, "tools/ingest.py " + item.feed, None, now, [src], [])}


# The model's answer. Every field is required; empty strings and lists mean "none".
_STR = {"type": "string"}
_IDS = {"type": "array", "items": _STR}
_RANGE = {"type": "object", "additionalProperties": False,
          "required": ["low", "high", "tier", "source_item", "quote", "reason", "notes"],
          "properties": {"low": {"type": "number"}, "high": {"type": "number"},
                         "tier": {"type": "integer", "enum": list(INPUT_TIERS)},
                         "source_item": _STR, "quote": _STR, "reason": _STR, "notes": _STR}}
_AREA = {"type": "object", "additionalProperties": False, "required": ["lat", "lon", "radius_km", "notes"],
         "properties": {"lat": {"type": "number"}, "lon": {"type": "number"},
                        "radius_km": {"type": "number"}, "notes": _STR}}
_FOOTPRINT = {"type": "object", "additionalProperties": False,
              "required": ["kind", "area", "countries", "entities", "materials", "notes"] + list(RANGE_FIELDS),
              "properties": dict({"kind": {"type": "string", "enum": list(FOOTPRINT_KINDS)},
                                  "area": {"anyOf": [_AREA, {"type": "null"}]},
                                  "countries": _IDS, "entities": _IDS, "materials": _IDS, "notes": _STR},
                                 **{k: {"anyOf": [_RANGE, {"type": "null"}]} for k in RANGE_FIELDS})}
_CLAIM = {"type": "object", "additionalProperties": False,
          "required": ["text", "tier", "source_item", "quote", "reason"],
          "properties": {"text": _STR, "tier": {"type": "integer", "enum": list(INPUT_TIERS)},
                         "source_item": _STR, "quote": _STR, "reason": _STR}}
_OOM = {"type": "object", "additionalProperties": False, "required": ["name", "why"],
        "properties": {"name": _STR, "why": _STR}}
_EVENT = {"type": "object", "additionalProperties": False,
          "required": ["name", "label", "start", "end", "footprints", "claims", "out_of_model", "notes"],
          "properties": {"name": _STR, "label": _STR, "start": _STR, "end": _STR,
                         "footprints": {"type": "array", "items": _FOOTPRINT},
                         "claims": {"type": "array", "items": _CLAIM},
                         "out_of_model": {"type": "array", "items": _OOM}, "notes": _STR}}
SCHEMA = {"type": "object", "additionalProperties": False,
          "required": ["relevant", "why", "duplicate_of", "event"],
          "properties": {"relevant": {"type": "boolean"}, "why": _STR, "duplicate_of": _STR,
                         "event": {"anyOf": [_EVENT, {"type": "null"}]}}}

SYSTEM = """You turn one news article into a draft supply-shock event for a supply-chain atlas. A person reviews every draft before it counts, and code checks your answer, so leave out anything the article doesn't support.

An event is a fact: what happened, where, and the numbers a source gives. Don't estimate its knock-on effects on supply chains; separate code works those out from the facts.

Relevant means the article reports a disruption that is happening or has happened (a fire, outage, strike, disaster, export ban, sanction, disease outbreak, shortage) to the production or shipping of something in the catalogue below. Market commentary, earnings, forecasts and opinion aren't events: answer relevant=false with a one-line `why`. If an event in the existing list is the same disruption, give its id in `duplicate_of`.

Footprints say what the event touches. Each has one `kind`:
- `entities`: company, facility or site ids from the catalogue.
- `countries`: ISO alpha-2 codes. Use this for national measures (bans, sanctions) or country-wide disasters.
- `area`: a circle (lat, lon, radius_km) for a local disaster. Say in its notes how you chose the centre and radius.
- `materials`: material ids, for an event that hits a material wherever it's made.
On the other kinds, `materials` narrows the footprint to those materials. Put null for `area` unless the kind is `area`. Use ids exactly as the catalogue writes them. If the article names a company, plant or material that isn't in the catalogue, put it in `out_of_model` with a short `why`; never substitute the nearest id.

Numbers are ranges (low, high) on a footprint: `capacity_loss` (fraction 0..1 of the matched output offline), `duration_days` (until output is back to normal), `substitution_days` (for buyers to switch supply), `share_of_world` (fraction 0..1 of world supply inside the footprint, with exactly one material). Use null for any number the article doesn't give.

Evidence tiers. Tier 0 ("reported"): the article states it. Give `source_item` (the article's item id) and a `quote` copied exactly, word for word, from the article text; code rejects quotes it can't find. Tier 3 ("reasoned"): a plausible reading the article doesn't state; give a `reason` and leave `quote` empty. No other tiers. Claims are sourced statements that aren't numbers, with the same tier rules.

`start` is the date the disruption began (YYYY-MM-DD), `end` the date it ended or an empty string. `label` is a short free-text kind of event ("factory fire", "export ban"). `name` is a short headline. Keep notes brief.

Catalogue (kind | id | name):
"""


def build_prompt(store: Store) -> str:
    return SYSTEM + store.catalogue()


def user_message(item: Item, key: str, known_events: List[Tuple[str, str, str]], matches) -> str:
    events = "\n".join("{} | {} | {}".format(i, s, n) for i, s, n in known_events) or "(none)"
    text = item.text or ""
    cut = len(text) > MAX_TEXT
    hint = ", ".join(matches["company"] + matches["material"]) or "none"
    return ("Events already on file (id | start | name):\n{}\n\n"
            "Article, item id {}:\nTitle: {}\nURL: {}\nPublisher: {}\nSeen: {}\n"
            "Catalogue names it mentions: {}\n\nText{}:\n{}").format(
        events, key, item.title, item.url, item.publisher, item.published, hint,
        " (first {} characters of {})".format(MAX_TEXT, len(text)) if cut else "",
        text[:MAX_TEXT] if text else "(the page couldn't be fetched; only the title is available)")


class ModelError(Exception):
    pass


def call_model(client, model: str, system: str, user: str, effort: str, fallback=True):
    """One fresh request. Returns (parsed answer, usage). No temperature: current models reject it."""
    kw = dict(model=model, max_tokens=16000,
              system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
              messages=[{"role": "user", "content": user}],
              output_config={"effort": effort, "format": {"type": "json_schema", "schema": SCHEMA}})
    if fallback:
        resp = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kw)
    else:
        resp = client.messages.create(**kw)
    if resp.stop_reason == "refusal":
        raise ModelError("the model declined this article")
    if resp.stop_reason == "max_tokens":
        raise ModelError("the answer was cut off at max_tokens")
    text = next((b.text for b in resp.content if getattr(b, "type", "") == "text"), None)
    if text is None:
        raise ModelError("no text in the answer")
    try:
        return json.loads(text), getattr(resp, "usage", None)
    except ValueError as e:
        raise ModelError("answer isn't JSON: {}".format(e))


_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-",
                         "—": "-", " ": " "})


def norm(text: str) -> str:
    """For quote checks: same characters, but quotes, dashes, entities and spacing unified."""
    return " ".join(html.unescape(text or "").translate(_QUOTES).split())


def check_evidence(o: Dict, where: str, key: str, src_id: str, haystack: str, checks: List[str]) -> Optional[Dict]:
    """Applies the tier rules to one range or claim from the model. None means dropped."""
    tier, quote, reason = o.get("tier"), (o.get("quote") or "").strip(), (o.get("reason") or "").strip()
    out = {k: o[k] for k in ("low", "high", "text") if k in o}
    notes = (o.get("notes") or "").strip()
    if tier not in INPUT_TIERS:
        checks.append("{}: dropped, tier {} isn't allowed in event files".format(where, tier))
        return None
    if o.get("source_item") and o["source_item"] != key:
        checks.append("{}: unknown source item '{}', treated as none".format(where, o["source_item"]))
    cited = o.get("source_item") == key
    if tier == 0:
        found = bool(quote) and cited and norm(quote) in haystack
        if not found:
            why = "no quote" if not quote else "not cited to the article" if not cited else \
                "quote not found in the article"
            if reason:
                checks.append("{}: tier 0 -> 3, {}: \"{}\"".format(where, why, quote))
                tier = 3
                notes = (notes + " " if notes else "") + "The model's quote wasn't found in the article."
                quote = ""
            else:
                checks.append("{}: dropped, {} and no reason: \"{}\"".format(where, why, quote))
                return None
    if tier == 3 and not reason:
        checks.append("{}: dropped, tier 3 with no reason".format(where))
        return None
    out["tier"] = tier
    if cited:
        out["source"] = src_id
    if tier == 0:
        out["quote"] = quote
    if tier == 3:
        out["reason"] = reason
    if notes and "text" not in o:
        out["notes"] = notes
    return out


def news_draft(answer: Dict, item: Item, key: str, store: Store, taken: set, today: str, now: str,
               model: str) -> Tuple[Optional[Dict], str, List[str]]:
    """Checks the model's answer and builds the draft. Returns (raw event or None, outcome, notes)."""
    checks: List[str] = []
    if answer.get("duplicate_of"):
        return None, "duplicate", ["same as {}".format(answer["duplicate_of"])]
    ev = answer.get("event")
    if not answer.get("relevant") or not ev:
        return None, "irrelevant", [answer.get("why") or "not a supply shock"]
    src = source_entry(item, today)
    haystack = norm(item.title + "\n" + (item.text or ""))
    oom = [{"name": o["name"], "why": o.get("why", "")} for o in ev.get("out_of_model") or [] if o.get("name")]
    kinds = {"entities": ("company", "facility", "site"), "materials": ("material",), "countries": ("country",)}
    fps = []
    for i, f in enumerate(ev.get("footprints") or []):
        w = "footprints[{}]".format(i)
        kind = f.get("kind")
        if kind not in FOOTPRINT_KINDS:
            checks.append("{}: dropped, unknown kind '{}'".format(w, kind))
            continue
        fp = {"kind": kind}
        for fld, ok in kinds.items():
            kept = []
            for ref in f.get(fld) or []:
                nid = store.resolve(ref, ok)
                if nid:
                    if nid != ref:
                        checks.append("{} {}: '{}' resolved to {}".format(w, fld, ref, nid))
                    kept.append(nid)
                else:
                    checks.append("{} {}: '{}' isn't in the atlas, moved to out_of_model".format(w, fld, ref))
                    oom.append({"name": ref, "why": "not in the atlas ({})".format(fld)})
            if kept:
                fp[fld] = sorted(set(kept))
        a = f.get("area")
        if kind == "area":
            if a and -90 <= a.get("lat", 99) <= 90 and -180 <= a.get("lon", 999) <= 180 and a.get("radius_km", 0) > 0:
                fp["area"] = {"lat": a["lat"], "lon": a["lon"], "radius_km": a["radius_km"], "source": src["id"],
                              "notes": ((a.get("notes") or "").strip() +
                                        " Centre and radius are the model's reading of the article; check them.").strip()}
            checks.append("{}: area placed by the model; check the centre and radius".format(w))
        elif a:
            checks.append("{}: dropped an area on a '{}' footprint".format(w, kind))
        if not fp.get(kind if kind != "area" else "area"):
            checks.append("{}: dropped, nothing left for kind '{}'".format(w, kind))
            continue
        for k, (lo, hi) in RANGE_FIELDS.items():
            r = f.get(k)
            if not r:
                continue
            rw = "{} {}".format(w, k)
            if r["low"] > r["high"] or r["low"] < lo or (hi is not None and r["high"] > hi):
                checks.append("{}: dropped, {}..{} is out of bounds".format(rw, r["low"], r["high"]))
                continue
            if k == "share_of_world" and len(fp.get("materials", [])) != 1:
                checks.append("{}: dropped, needs exactly one material".format(rw))
                continue
            got = check_evidence(r, rw, key, src["id"], haystack, checks)
            if got:
                fp[k] = got
        if f.get("notes"):
            fp["notes"] = f["notes"].strip()
        fps.append(fp)
    claims = []
    for i, c in enumerate(ev.get("claims") or []):
        got = check_evidence(c, "claims[{}]".format(i), key, src["id"], haystack, checks)
        if got:
            claims.append({"text": c["text"], **{k: v for k, v in got.items() if k != "text"}})
    if not fps:
        return None, "out-of-model", checks + ["nothing it touches is in the atlas: " +
                                               ", ".join(o["name"] for o in oom)]
    start = ev.get("start") or ""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", start):
        checks.append("start '{}' isn't a date; used the article's date".format(start))
        start = item.published
    name = (ev.get("name") or item.title).strip()
    base = slug(name)
    raw = {"id": unique_id(base if start[:4] in base else "{}-{}".format(base, start[:4]), taken),
           "name": name, "label": (ev.get("label") or "").strip(), "start": start}
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", ev.get("end") or ""):
        raw["end"] = ev["end"]
    raw.update({"status": "developing", "sources": [src["id"]], "footprints": fps})
    if claims:
        raw["claims"] = claims
    seen = set()
    oom = [o for o in oom if not (o["name"] in seen or seen.add(o["name"]))]
    if oom:
        raw["out_of_model"] = oom
    if (ev.get("notes") or "").strip():
        raw["notes"] = ev["notes"].strip()
    raw["drafted"] = _drafted(item, "tools/ingest.py " + item.feed, model, now, [src], checks)
    return raw, "drafted", checks


def validate_draft(raw: Dict, ds: Dataset) -> List[str]:
    """The loader's own checks, run before the file is written."""
    ev, errors = parse_event(raw, "draft " + raw.get("id", "?"))
    if not ev:
        return errors
    extra = draft_sources(ev, "draft", errors)
    return errors + check_event(ev, ds, "draft " + ev.id, set(extra))


def write_draft(raw: Dict, data_dir: str) -> str:
    d = os.path.join(data_dir, "events", "drafts")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, raw["id"] + ".yaml")
    with open(path, "w") as f:
        f.write("# Drafted by {}. Not a fact until `python -m atlas review --accept {}`.\n".format(
            raw["drafted"]["by"], raw["id"]))
        f.write(yaml.safe_dump(raw, sort_keys=False, allow_unicode=True, width=100))
    return path


# ---------------------------------------------------------------- run

def make_client():
    """The Anthropic client, which reads ANTHROPIC_API_KEY itself."""
    try:
        import anthropic
    except ImportError:
        raise SystemExit("news drafting needs the Anthropic SDK: .venv/bin/pip install -r tools/requirements-ingest.txt")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("set ANTHROPIC_API_KEY to draft news, or run with --dry-run or --feeds usgs,gdacs")
    return anthropic.Anthropic()


def run(args, ds: Optional[Dataset] = None, client=None, items: Optional[List[Item]] = None, out=print):
    data_dir = args.data_dir
    ds = ds or load(data_dir)
    if ds.errors:
        raise SystemExit("data has errors; run `python -m atlas validate`")
    store = Store(ds)
    today = args.today or date.today().isoformat()
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    since = (date.fromisoformat(today) - timedelta(days=args.days)).isoformat()
    feeds = args.feeds
    if "gdelt" in feeds and not args.dry_run and client is None:
        client = make_client()

    ledger = load_ledger(data_dir)
    handled = {r["item"] for r in ledger}
    events, _ = load_events(ds, data_dir)
    drafts, _ = load_drafts(ds, data_dir)
    known = [(e.id, e.start, e.name) for e in sorted(list(events.values()) + list(drafts.values()),
                                                      key=lambda e: e.start)]
    taken = set(events) | set(drafts)
    src_ids = {s for e in list(events.values()) + list(drafts.values()) for s in e.sources}

    if items is None:
        items = []
        for name, fn in (("usgs", lambda: fetch_usgs(since, today)), ("gdacs", lambda: fetch_gdacs(since, today)),
                         ("gdelt", lambda: fetch_gdelt(store, args.days))):
            if name in feeds:
                try:
                    got = fn()
                except (FetchError, ValueError) as e:
                    out("{}: feed failed ({})".format(name, str(e)[-80:]))
                    continue
                out("{}: {} items since {}".format(name, len(got), since))
                items += got

    stats = {"drafted": 0, "calls": 0, "in": 0, "out": 0, "cached": 0}
    system = build_prompt(store)
    if args.dry_run and any(i.feed == "gdelt" for i in items):
        out("\n--- system prompt ({} characters, cached across calls) ---\n{}\n---".format(len(system), system))
    news_budget = args.max_items
    for item in items:
        if item.id in handled:
            continue
        if item.feed != "gdelt":
            src = item.source_id
            if src in src_ids:
                out("known {}  {}  (already cited by an event or draft)".format(item.id, item.title))
                continue
            m = hazard_matches(item, store)
            if not (m["facilities"] or m["countries"]):
                continue
            raw = hazard_draft(item, m, store, taken, today, now)
            out("pass  {}  {}  -> {}".format(item.id, item.title, ", ".join(m["facilities"] or m["countries"])))
            _finish(raw, "drafted", [], item, ds, data_dir, args, ledger, stats, out, None)
            known.append((raw["id"], raw["start"], raw["name"]))
            continue

        m = store.text_matches(item.title)
        if not (news_passes(m) or m["shock"]):
            continue                  # the query matched body text only; the title says nothing relevant
        if news_budget <= 0:
            continue
        news_budget -= 1
        why = fill_text(item)
        m = store.text_matches(item.title + "\n" + item.text)
        if not news_passes(m):
            continue
        out("pass  {}  {}  [{}]{}".format(item.id, item.title, ", ".join(m["company"] + m["material"] + m["country"]),
                                          "  (text: {})".format(why) if why else ""))
        key = "a1"
        user = user_message(item, key, known, m)
        if args.dry_run:
            stats["in"] += (len(system) + len(user)) // 4
            stats["calls"] += 1
            out("--- prompt for {} ---\n{}\n---".format(item.id, user))
            continue
        try:
            answer, usage = call_model(client, args.model, system, user, args.effort, not args.no_fallback)
        except ModelError as e:
            out("  skipped: {}".format(e))
            continue
        stats["calls"] += 1
        if usage is not None:
            stats["in"] += getattr(usage, "input_tokens", 0) or 0
            stats["cached"] += getattr(usage, "cache_read_input_tokens", 0) or 0
            stats["out"] += getattr(usage, "output_tokens", 0) or 0
        raw, outcome, notes = news_draft(answer, item, key, store, taken, today, now, args.model)
        _finish(raw, outcome, notes, item, ds, data_dir, args, ledger, stats, out, args.model)
        if raw and outcome == "drafted":
            known.append((raw["id"], raw["start"], raw["name"]))

    if not args.dry_run:
        save_ledger(ledger, data_dir)
    price = PRICES.get(args.model)
    if stats["calls"]:
        est_out = stats["out"] or 2000 * stats["calls"]
        cost = ""
        if price:
            usd = (stats["in"] * price[0] + stats["cached"] * price[0] * 0.1 + est_out * price[1]) / 1e6
            cost = ", about ${:.2f}{}".format(usd, " if each answer is ~2k tokens" if not stats["out"] else "")
        out("{} model call{}{}: {} input tokens{}, {} output{}".format(
            stats["calls"], "s" if stats["calls"] != 1 else "", " (dry run: estimated)" if args.dry_run else "",
            stats["in"], ", {} cached".format(stats["cached"]) if stats["cached"] else "", est_out, cost))
    out("{} draft{} written".format(stats["drafted"], "" if stats["drafted"] == 1 else "s") if not args.dry_run
        else "dry run: nothing written")
    return stats


def _finish(raw, outcome, notes, item, ds, data_dir, args, ledger, stats, out, model):
    row = {"item": item.id, "url": item.url, "title": item.title, "seen": args.today or date.today().isoformat(),
           "outcome": outcome}
    if raw and outcome == "drafted":
        errs = validate_draft(raw, ds)
        if errs:
            row["outcome"] = "invalid"
            out("  invalid draft, not written: " + "; ".join(errs))
        elif args.dry_run:
            out("  would write events/drafts/{}.yaml:".format(raw["id"]))
            out("    " + yaml.safe_dump(raw, sort_keys=False, allow_unicode=True, width=100).rstrip().replace("\n", "\n    "))
        else:
            write_draft(raw, data_dir)
            stats["drafted"] += 1
            out("wrote events/drafts/{}.yaml".format(raw["id"]))
            row["event"] = raw["id"]
    else:
        out("  {}: {}".format(outcome, "; ".join(notes)[:200]))
    if model:
        row["model"] = model
    ledger.append(row)


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--feeds", default=",".join(FEEDS), help="comma-separated: " + ", ".join(FEEDS))
    p.add_argument("--days", type=int, default=7, help="look back this many days (default 7)")
    p.add_argument("--today", help="pretend it's this date (YYYY-MM-DD)")
    p.add_argument("--dry-run", action="store_true", help="print what passes the filter and the prompts; call no API, write nothing")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    p.add_argument("--max-items", type=int, default=30, help="most news articles to fetch and send per run")
    p.add_argument("--no-fallback", action="store_true", help="don't send the server-side refusal fallback")
    p.add_argument("--data-dir", default=DATA_DIR, help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    a.feeds = [f.strip() for f in a.feeds.split(",") if f.strip()]
    bad = [f for f in a.feeds if f not in FEEDS]
    if bad:
        p.error("unknown feed(s): " + ", ".join(bad))
    return a


if __name__ == "__main__":
    run(parse_args())
