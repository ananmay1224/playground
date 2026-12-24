"""Fetch annual exports by country for an HS code from UN Comtrade's free preview
API (no key), and write them as trade release files. See docs/model/trade.md.

  .venv/bin/python tools/comtrade.py 2023 854232 854231     # one year, some codes
  .venv/bin/python tools/comtrade.py 2020-2024               # every code in data/materials/
  .venv/bin/python tools/comtrade.py partners 2024 100199    # who exports to whom (needs the world file first)

Writes data/trade/<hs>/<year>.yaml and adds the `sources.yaml` entry for each year if
it isn't there. Responses are cached for a week in tools/.cache/, so a re-run after a
quota stop picks up where it left off. Only this script touches the network; the
atlas reads the files.
"""
import json
import os
import sys
import time

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _fetch import FetchError, get_json   # noqa: E402
from _sources import add_source           # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://comtradeapi.un.org/public/v1"
QUERY = "partnerCode=0&customsCode=C00&motCode=0"   # to World, all customs regimes, all transport
PARTNER_QUERY = "customsCode=C00&motCode=0"         # every partner, all customs regimes, all transport
# Comtrade has no ISO code for Taiwan: it reports as 490, "Other Asia, nes".
OVERRIDES = {490: ("TW", "reported as 'Other Asia, nes' (Comtrade 490)")}


QUOTA_WAIT = 75 * 60   # the free preview's call quota refills within the hour


CACHE_TTL = 7 * 86400  # Comtrade revises past years, but not within a week; re-runs hit the cache


def get(path):
    # tools/_fetch.py paces calls (Comtrade allows about one a second), retries, waits
    # out the hourly quota instead of giving up halfway through a run, and caches.
    try:
        d = get_json(API + path, ttl=CACHE_TTL, quota_wait=QUOTA_WAIT)
    except FetchError as e:
        raise SystemExit("comtrade: gave up: {}".format(e))
    if "data" not in d:
        raise SystemExit("comtrade: no data in {}: {}".format(path, str(d)[:200]))
    return d["data"]


def reporters():
    rows = get_json(API.replace("/public/v1", "") + "/files/v1/app/reference/Reporters.json",
                    ttl=30 * 86400)["results"]
    out = {r["reporterCode"]: (r.get("reporterCodeIsoAlpha2"), "") for r in rows}
    out.update(OVERRIDES)
    # ISO -> the code a country reports under today. Old codes share the ISO code
    # (USA 841 until 1980, India 356 until 1974) and must not shadow the current ones.
    CURRENT.clear()
    CURRENT.update({r["reporterCodeIsoAlpha2"]: r["reporterCode"] for r in rows
                    if r.get("reporterCodeIsoAlpha2") and not r.get("entryExpiredDate") and not r.get("isGroup")})
    CURRENT.update({v[0]: k for k, v in OVERRIDES.items()})
    return out


CURRENT = {}


def codes_in_materials():
    d = os.path.join(ROOT, "data", "materials")
    codes = set()
    for fname in os.listdir(d):
        if fname.endswith(".yaml"):
            with open(os.path.join(d, fname)) as f:
                codes |= set(yaml.safe_load(f).get("hs_codes", []))
    return sorted(codes)


def fetch(year, hs, iso):
    rows = get("/preview/C/A/HS?period={}&cmdCode={}&flowCode=X&{}".format(year, hs, QUERY))
    rows = [r for r in rows if r["primaryValue"]]
    if not rows:
        print("  {} {}: no data".format(hs, year))
        return []
    world = sum(r["primaryValue"] for r in rows)
    desc = rows[0].get("cmdDesc") or ""
    lines = [
        "# UN Comtrade, exports to World, as reported by each exporter. Written by tools/comtrade.py.",
        "# released: when that reporter first published this year (as_of uses it).",
        "source: comtrade-exports-{}".format(year),
        "hs: \"{}\"".format(hs),
    ]
    if desc:
        lines.append("description: {}".format(json.dumps(desc)))
    lines += ["period: \"{}\"".format(year), "flow: export", "unit: USD", "rows:"]
    dates = []
    for r in sorted(rows, key=lambda r: -r["primaryValue"]):
        cc, note = iso.get(r["reporterCode"], (None, ""))
        rel = released_on(year, r["reporterCode"])
        dates.append(rel)
        # Quoted: unquoted NO (Norway) is YAML for false.
        who = "country: \"{}\"".format(cc) if cc else "reporter: {}".format(r["reporterCode"])
        lines.append("  - {{{}, value: {:.4g}{}{}}}".format(
            who, r["primaryValue"], ", released: {}".format(rel) if rel else "",
            ", notes: \"{}\"".format(note) if note else ""))
    path = os.path.join(ROOT, "data", "trade", hs, "{}.yaml".format(year))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("  wrote {} ({} reporters, world {:.3g} USD)".format(os.path.relpath(path, ROOT), len(rows), world))
    return [d for d in dates if d]


_DA = {}


def released_on(year, reporter):
    if year not in _DA:
        _DA[year] = {r["reporterCode"]: r["firstReleased"][:10]
                     for r in get("/getDA/C/A/HS?period={}".format(year))}
    return _DA[year].get(reporter)


# ---------------------------------------------------------------- partner flows
# Who exports to whom. One file per HS code and year, data/trade/<hs>/<year>-partners.yaml,
# next to the world totals. See docs/model/flows.md.
COVER = 0.95        # query the biggest exporters until they cover this share of world exports
MAX_EXPORTERS = 30
# Countries that stopped reporting: their exports come from their partners' import
# reports instead (marked mirror: valued CIF at the border, so a few percent high).
MIRROR = {"RU": 643}


def partner_rows(rows, iso, who):
    """Comtrade rows -> {(exporter, importer): row}, totals only, ISO partners only."""
    out, skipped = {}, 0.0
    for r in rows:
        if r.get("customsCode", "C00") != "C00" or r.get("motCode", 0) != 0 or r.get("partner2Code", 0) != 0:
            continue
        if not r["primaryValue"] or r["partnerCode"] == 0:
            continue
        rep = iso.get(r["reporterCode"], (None, ""))[0]
        par = iso.get(r["partnerCode"], (None, ""))[0]
        if not rep or not par:
            skipped += r["primaryValue"]
            continue
        exp, imp = (rep, par) if who == "exporter" else (par, rep)
        if exp == imp:
            continue
        out[(exp, imp)] = {"value": r["primaryValue"], "weight": r.get("netWgt") or 0,
                           "reporter": r["reporterCode"]}
    return out, skipped


def fetch_partners(year, hs, iso):
    world_file = os.path.join(ROOT, "data", "trade", hs, "{}.yaml".format(year))
    if not os.path.exists(world_file):
        print("  {} {}: fetch world exports first".format(hs, year))
        return []
    import yaml
    with open(world_file) as f:
        world = yaml.safe_load(f)
    for r in world["rows"]:
        r["value"] = float(r["value"])     # PyYAML reads 6e+08 as a string
    total = sum(r["value"] for r in world["rows"])
    code_of = CURRENT
    exporters, cum = [], 0.0
    for r in sorted(world["rows"], key=lambda r: -r["value"]):
        if cum >= COVER * total or len(exporters) >= MAX_EXPORTERS:
            break
        if r.get("country") in code_of:
            exporters.append(r["country"])
            cum += r["value"]
    flows, skipped = {}, 0.0
    for cc in exporters:
        # The filters matter: without them some reporters (the US) return every
        # transport mode and customs regime, past the preview's 500-row cap.
        rows = get("/preview/C/A/HS?period={}&reporterCode={}&cmdCode={}&flowCode=X&{}".format(
            year, code_of[cc], hs, PARTNER_QUERY))
        got, s = partner_rows(rows, iso, "exporter")
        if not got:
            print("  warning: {} {} {}: no partner rows from an exporter worth {:.3g} USD".format(
                hs, year, cc, next(r["value"] for r in world["rows"] if r.get("country") == cc)), flush=True)
        flows.update(got)
        skipped += s
    reporting = {r.get("country") for r in world["rows"]}
    for cc, code in MIRROR.items():
        if cc in reporting:
            continue
        rows = get("/preview/C/A/HS?period={}&partnerCode={}&cmdCode={}&flowCode=M".format(year, code, hs))
        got, s = partner_rows(rows, iso, "importer")
        for k, v in got.items():
            v["mirror"] = True
            flows.setdefault(k, v)
    if not flows:
        print("  {} {}: no partner data".format(hs, year))
        return []
    lines = [
        "# UN Comtrade, exports by partner. Written by tools/comtrade.py partners.",
        "# Exporters queried until they cover {:.0%} of world exports in {}.yaml ({} of them, {:.0%}).".format(
            COVER, year, len(exporters), cum / total),
        "# mirror: from the importer's report, for exporters that don't report (valued CIF).",
        "# released: when the reporting country first published this year (as_of uses it).",
        "source: comtrade-partners-{}".format(year),
        "hs: \"{}\"".format(hs),
        "period: \"{}\"".format(year),
        "scope: partners",
        "flow: export",
        "unit: USD",
    ]
    if skipped:
        lines.append("notes: \"{:.4g} USD went to partners with no ISO code (areas nes, bunkers) and is left out.\"".format(skipped))
    lines.append("rows:")
    dates = []
    for (exp, imp), v in sorted(flows.items(), key=lambda kv: -kv[1]["value"]):
        rel = released_on(year, v["reporter"])
        dates.append(rel)
        lines.append("  - {{country: \"{}\", partner: \"{}\", value: {:.4g}{}{}{}}}".format(
            exp, imp, v["value"], ", weight: {:.4g}".format(v["weight"]) if v["weight"] else "",
            ", mirror: true" if v.get("mirror") else "", ", released: {}".format(rel) if rel else ""))
    path = os.path.join(ROOT, "data", "trade", hs, "{}-partners.yaml".format(year))
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("  wrote {} ({} flows)".format(os.path.relpath(path, ROOT), len(flows)), flush=True)
    return [d for d in dates if d]


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    if argv[0] == "partners":
        return main_partners(argv[1:])
    a, _, b = argv[0].partition("-")
    years = list(range(int(a), int(b or a) + 1))
    codes = argv[1:] or codes_in_materials()
    iso = reporters()
    for y in years:
        released = []
        for hs in codes:
            released += fetch(y, hs, iso)
        dates = sorted(d for d in released if d)
        if dates:
            report_source({
                "id": "comtrade-exports-{}".format(y),
                "title": "UN Comtrade: {} exports by reporter to World, HS {}".format(y, ", ".join(codes)),
                "url": "{}/preview/C/A/HS?period={}&flowCode=X&{}".format(API, y, QUERY),
                "publisher": "UN Comtrade", "published": dates[0],
                "_comment": "published = the first reporter's release. Each row in data/trade/*/{}.yaml "
                            "has its own `released` date.".format(y)})


def report_source(entry):
    if add_source(entry):
        print("  added source " + entry["id"])
    else:
        print("  source {} already there; update its title if the HS list changed".format(entry["id"]))


def main_partners(argv):
    a, _, b = argv[0].partition("-")
    years = list(range(int(a), int(b or a) + 1))
    iso = reporters()
    for y in years:
        released = []
        for hs in argv[1:]:
            released += fetch_partners(y, hs, iso)
        dates = sorted(released)
        if dates:
            report_source({
                "id": "comtrade-partners-{}".format(y),
                "title": "UN Comtrade: {} exports by partner, HS {}".format(y, ", ".join(argv[1:])),
                "url": "{}/preview/C/A/HS?period={}&flowCode=X".format(API, y),
                "publisher": "UN Comtrade", "published": dates[0],
                "_comment": "published = the first reporter's release. Each row carries its own `released` date."})


if __name__ == "__main__":
    main(sys.argv[1:])
