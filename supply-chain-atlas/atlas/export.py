"""Export the dataset, plus the analyses, for the web pages (index.html, chain.html,
backtest.html).

Writes web/data.js as `window.ATLAS = {...}` so the page also works when opened
straight from disk (file://), where fetch() of a JSON file is blocked.
The page does no analysis of its own beyond walking the graph: shares, roll-ups,
parent fallback and HHI all come from graph.py, so the page and CLI agree.

The page still calls materials "products": `_page_keys` renames `material` keys to
`product` (and `materials` to `products`) on the way out, in this one place. Values
and ids are untouched.
"""
from __future__ import annotations

import json
import os

from .graph import Atlas
from .load import Dataset, _observations, operator_at
from .periods import period_end, period_start, quarters

WEB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
DATA_JS = os.path.join(WEB_DIR, "data.js")
COLOR_SLOTS = 8   # categorical palette size; companies past this fold into "Other"


def _share(s):
    if s is None:
        return None
    out = {"value": s.value, "basis": s.basis, "denominator": s.denominator,
           "period": s.period, "source": s.source, "estimated": s.estimated}
    if s.forecast:
        out["forecast"] = True
    return out


def _page_keys(v):
    """Rename `material(s)` keys to the page's `product(s)`, recursively."""
    if isinstance(v, dict):
        return {{"material": "product", "materials": "products"}.get(k, k): _page_keys(x)
                for k, x in v.items()}
    if isinstance(v, list):
        return [_page_keys(x) for x in v]
    return v


def view(atlas: Atlas, material_ids) -> dict:
    """Everything on the page that depends on time: who makes what with which
    share, concentration, sites, links and countries, as `atlas` sees them."""
    products = {}
    for pid in material_ids:
        via, market = atlas.market_producers(pid)
        market_share = {r.company: r.share for r in market}
        makers = atlas.producers(pid)
        # Companies only in the parent's market data (e.g. no child edge) are left out.
        companies = [r.company for r in makers] or [r.company for r in market]
        rows = []
        for company in companies:
            share = market_share.get(company)
            row = next((r for r in makers if r.company == company), None)
            captive = any(e.captive and e.material == pid
                          for e in atlas.edges("supplies", src=company))
            rows.append({"company": company, "share": _share(share),
                         "facilities": row.facilities if row else [],
                         "captive": captive})
        rows.sort(key=lambda r: -(r["share"]["value"] if r["share"] else -1))
        products[pid] = {"producers": rows, "via": via if via != pid else None,
                         "concentration": atlas.concentration(pid)}
    return {"products": products,
            "sites": {pid: atlas.sites(pid) for pid in material_ids},
            "site_links": atlas.site_links(),
            "countries": atlas.countries()}


def timeline_quarters(ds: Dataset):
    """From the first quarter any number describes to the quarter of the newest
    source. Fixed by the data, not today's date, so data.js is reproducible."""
    periods = [o.period for e in ds.with_numbers() for _, o in _observations(e) if o.period]
    if not periods:
        return []
    first = min(periods, key=period_start)
    last = max(s.published for s in ds.sources.values())
    return quarters(first, last)


def _slim(v: dict) -> dict:
    """Timeline snapshots drop what doesn't change over time (a site's place),
    since the page can look it up in `facilities`."""
    for sites in v["sites"].values():
        for st in sites:
            for k in ("lat", "lon", "country", "city"):
                st.pop(k, None)
    return v


def _newest(obs):
    """The observation for the latest period (undated ones count as oldest)."""
    o = max(obs, key=lambda o: period_start(o.period) or "", default=None)
    return o and {"value": o.value, "period": o.period, "source": o.source,
                  "estimated": o.estimated}


def _timing(e) -> dict:
    """How fast and how often goods move on a supply edge, for the map's moving
    dots. Latest numbers only: the timeline doesn't slice timing yet."""
    return {"mode": e.transport.mode if e.transport else None,
            "lead_time_days": _newest(e.lead_time_days),
            "buffer_days": _newest(e.buffer_days),
            "shipment_interval_days": _newest(e.shipment_interval_days)}


FLOWS_PER_YEAR = 15   # country flows per material and year on the map, biggest first


def trade_flows(ds: Dataset, atlas: Atlas) -> dict:
    """Country-to-country flows for the map: per material, the biggest flows of each
    year with partner data, plus any flow with company links inside it. The page
    picks the year for the quarter it shows. See docs/model/flows.md."""
    from .flows import flows
    from .trade import load_trade
    partners, _ = load_trade(ds, scope="partners")
    out = {}
    for m in sorted(ds.of_kind("material"), key=lambda n: n.id):
        years = sorted({r.period for hs in m.hs_codes for r in partners.get(hs, [])})
        rows = []
        for y in years:
            res = flows(atlas, partners, m.id, until=y)
            if res["period"] != y:
                continue
            keep = [f for i, f in enumerate(res["flows"]) if f.value > 0 and (i < FLOWS_PER_YEAR or f.parts)]
            rows += [{"from": f.exporter, "to": f.importer, "period": f.period,
                      "value": round(f.value), "weight": None if f.weight is None else round(f.weight),
                      "mirror": f.mirror, "released": f.released, "sources": f.sources,
                      "parts": f.parts, "unknown_parts": f.unknown_parts, "over": f.over,
                      "remainder_value": None if f.remainder_value is None else round(f.remainder_value)}
                     for f in keep]
        if rows:
            out[m.id] = rows
    return out


# Cut-offs for the backtest page, in days after an event starts. The page can't run
# impact itself, so it gets one result per cut-off: "what the model said" with only
# what had been published by then. None is everything published so far.
CUTOFF_DAYS = (0, 30, 90, 365)


def _strip_from(v):
    """Drop the per-footprint `from` lists inside impact ranges: the page shows the
    combined range and its tier. (`felt_after_days.from` is a string and stays.)"""
    if isinstance(v, dict):
        return {k: _strip_from(x) for k, x in v.items() if not (k == "from" and isinstance(x, list))}
    if isinstance(v, list):
        return [_strip_from(x) for x in v]
    return v


def _same(a, b) -> bool:
    """Two impact results say the same thing (their `as_of` stamps aside)."""
    strip = lambda r: r and {k: v for k, v in r.items() if k != "as_of"}
    return b is not None and strip(a) == strip(b)


def _plus_days(day: str, n: int) -> str:
    import datetime
    return (datetime.date.fromisoformat(day) + datetime.timedelta(days=n)).isoformat()


def _source_rows(ds: Dataset, ids):
    return [{"id": i, "title": ds.sources[i].title, "url": ds.sources[i].url,
             "published": ds.sources[i].published} for i in ids if i in ds.sources]


def news_item(ds: Dataset, ev, result: dict, reviewed: bool = True) -> dict:
    """One row of the landing page's news list: the event, its sources and a short
    impact summary from everything published so far."""
    summary = (ev.notes or "").strip() or (ev.claims[0].text if ev.claims else "")
    top = [{"material": m["material"], "low": m["world_supply_lost"]["low"],
            "high": m["world_supply_lost"]["high"], "tier": m["world_supply_lost"]["tier"],
            "tier_name": m["world_supply_lost"]["tier_name"]}
           for m in result["materials"][:3]]
    return {"id": ev.id, "name": ev.name, "label": ev.label, "start": ev.start, "end": ev.end,
            "status": ev.status, "reviewed": reviewed, "summary": summary,
            "sources": _source_rows(ds, ev.sources),
            "impact": {"exposed": result["exposed"], "materials": top,
                       "hit": len(result["materials"]), "out_of_model": len(result["out_of_model"])}}


def _with_draft_sources(ds: Dataset, ev) -> Dataset:
    """A draft cites sources that only move into sources.yaml when it's accepted. Give
    impact and the source rows a dataset that has them, without touching `ds`."""
    extra = getattr(getattr(ev, "drafted", None), "sources", None) or []
    if not extra:
        return ds
    import copy
    from .model import Source
    out = copy.copy(ds)
    out.sources = dict(ds.sources)
    for raw in extra:
        src = Source(**{k: (str(v) if v is not None else None) for k, v in raw.items()})
        out.sources.setdefault(src.id, src)
    return out


def events_export(ds: Dataset):
    """News for the landing page and per-cut-off impact for the backtest page.

    Impact comes from impact.py unchanged, with `as_of` set to each cut-off, so the
    backtest page shows only what was published by then (docs/model/time.md).
    Events that fail their checks are left out; `atlas export` refuses to write
    while any do, so this only bites test datasets."""
    from .events import load_drafts, load_events
    from .impact import impact
    from .trade import load_trade
    events, errors = load_events(ds)
    if errors:
        return [], {}
    trade, _ = load_trade(ds)
    newest = max((s.published for s in ds.sources.values()), default=None)
    # Unreviewed drafts from ingestion (docs/model/ingestion.md) are shown, badged, so
    # news reaches the page before a person has checked it. A draft that fails its
    # checks is left out rather than blocking the export.
    drafted, draft_errors = load_drafts(ds)
    drafts = [] if draft_errors else list(drafted.values())
    news, backtests = [], {}
    for ev, reviewed in [(e, True) for e in events.values()] + [(e, False) for e in drafts]:
        ds_ev = _with_draft_sources(ds, ev)
        now = impact(ev, Atlas(ds_ev), 3, trade)
        news.append(news_item(ds_ev, ev, now, reviewed))
        cutoffs, prev = [], None
        for n in CUTOFF_DAYS:
            day = _plus_days(ev.start, n)
            if newest and day > newest:
                break
            r = _strip_from(impact(ev, Atlas(ds_ev, as_of=day), 3, trade))
            cutoffs.append({"as_of": day, "days": n, "same_as_previous": _same(r, prev), "impact": r})
            prev = r
        r = _strip_from(now)
        cutoffs.append({"as_of": None, "days": None, "same_as_previous": _same(r, prev), "impact": r})
        backtests[ev.id] = {"reviewed": reviewed, "cutoffs": cutoffs,
                            "sources": _source_rows(ds_ev, ev.sources)}
    news.sort(key=lambda x: (x["start"], x["id"]), reverse=True)
    return news, backtests


def build(ds: Dataset) -> dict:
    atlas = Atlas(ds)
    pids = sorted(n.id for n in ds.of_kind("material"))
    latest = view(atlas, pids)

    qs = timeline_quarters(ds)
    modes = {
        # What was true at the end of each quarter, using everything published since.
        "true": [_slim(view(Atlas(ds, at=period_end(q)), pids)) for q in qs],
        # What someone could have known at the end of each quarter.
        "known": [_slim(view(Atlas(ds, as_of=period_end(q)), pids)) for q in qs],
    }

    # Color follows the company, never its rank in a view: slots are fixed here,
    # once, from each company's largest share of anything at any time.
    max_share = {}
    for v in [latest] + modes["true"]:
        for p in v["products"].values():
            for r in p["producers"]:
                if r["share"]:
                    max_share[r["company"]] = max(max_share.get(r["company"], 0),
                                                  r["share"]["value"])
    ranked = sorted(max_share, key=lambda c: (-max_share[c], c))
    slot = {c: i + 1 for i, c in enumerate(ranked[:COLOR_SLOTS])}

    products = {}
    for p in sorted(ds.of_kind("material"), key=lambda n: n.id):
        products[p.id] = dict({
            "name": p.name, "category": p.category, "notes": p.notes.strip(),
            "parent": p.parent, "hs_codes": p.hs_codes,
            "inputs": sorted(atlas.inputs(p.id)),
        }, **latest["products"][p.id])

    companies = {}
    for c in sorted(ds.of_kind("company"), key=lambda n: n.id):
        companies[c.id] = {"name": c.name, "hq_country": c.hq_country,
                           "notes": c.notes.strip(), "slot": slot.get(c.id, 0),
                           "valid_from": c.valid_from, "valid_to": c.valid_to}

    supplies = {e.id: {"from": e.src, "to": e.dst, "product": e.material, "captive": e.captive,
                       "confidence": e.confidence, "notes": e.notes.strip(),
                       "sources": list(e.sources), "timing": _timing(e)}
                for e in atlas.edges("supplies")}
    sources = {s.id: {"title": s.title, "url": s.url, "publisher": s.publisher,
                      "published": s.published, "feed": s.feed}
               for s in ds.sources.values()}
    news, backtests = events_export(ds)
    return {"products": products, "companies": companies, "news": news, "events": backtests,
            "facilities": {f.id: {"name": f.name, "operator": operator_at(f),
                                  "operators": [vars(o) for o in f.operators],
                                  "country": f.country, "city": f.city,
                                  "lat": f.lat, "lon": f.lon,
                                  "location_precision": f.location_precision,
                                  "notes": f.notes.strip(), "sources": list(f.sources)}
                           for f in ds.of_kind("facility")},
            "sites": latest["sites"],
            "site_links": latest["site_links"],
            "countries": latest["countries"],
            "supplies": supplies, "sources": sources, "flows": trade_flows(ds, atlas),
            "timeline": {"quarters": qs, "modes": modes}}


def render(ds: Dataset) -> str:
    data = _page_keys(build(ds))
    timeline = data.pop("timeline")
    body = json.dumps(data, indent=1, sort_keys=True)
    # The timeline is most of the file and nobody reads it by eye: keep it compact,
    # one quarter per line so diffs stay readable.
    tl = ["window.ATLAS.timeline = {\"quarters\": " + json.dumps(timeline["quarters"]) +
          ", \"modes\": {}};"]
    for mode, views in sorted(timeline["modes"].items()):
        tl.append("window.ATLAS.timeline.modes[{}] = [".format(json.dumps(mode)))
        tl += [json.dumps(v, sort_keys=True, separators=(",", ":")) + "," for v in views]
        tl.append("];")
    return ("// Generated by `python -m atlas export`. Don't edit by hand.\n"
            "window.ATLAS = " + body + ";\n" + "\n".join(tl) + "\n")


def write(ds: Dataset, path=DATA_JS) -> bool:
    """Write data.js. Returns True if it changed."""
    text = render(ds)
    old = open(path).read() if os.path.exists(path) else None
    if text == old:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    return True
