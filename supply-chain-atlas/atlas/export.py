"""Export the dataset, plus the analyses, for the web page (index.html).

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
    return {"products": products, "companies": companies,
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
