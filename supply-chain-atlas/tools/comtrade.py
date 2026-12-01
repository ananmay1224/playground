"""Fetch annual exports by country for an HS code from UN Comtrade's free preview
API (no key), and write them as trade release files. See docs/model/trade.md.

  .venv/bin/python tools/comtrade.py 2023 854232 854231     # one year, some codes
  .venv/bin/python tools/comtrade.py 2020-2024               # every code in data/materials/

Writes data/trade/<hs>/<year>.yaml and prints the `sources.yaml` entry for each year
(add it by hand if it isn't there yet). Only this script touches the network;
the atlas reads the files.
"""
import json
import os
import sys
import time
import urllib.request

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://comtradeapi.un.org/public/v1"
QUERY = "partnerCode=0&customsCode=C00&motCode=0"   # to World, all customs regimes, all transport
# Comtrade has no ISO code for Taiwan: it reports as 490, "Other Asia, nes".
OVERRIDES = {490: ("TW", "reported as 'Other Asia, nes' (Comtrade 490)")}


def get(path):
    for attempt in range(5):
        try:
            with urllib.request.urlopen(API + path, timeout=60) as r:
                d = json.load(r)
            if "data" in d:
                return d["data"]
        except Exception as e:          # noqa: BLE001  (429s come back as HTTP errors)
            d = {"error": str(e)}
        time.sleep(2 + 2 * attempt)
    raise SystemExit("comtrade: gave up on {}: {}".format(path, d))


def reporters():
    with urllib.request.urlopen(API.replace("/public/v1", "") + "/files/v1/app/reference/Reporters.json",
                                timeout=60) as r:
        rows = json.load(r)["results"]
    out = {r["reporterCode"]: (r.get("reporterCodeIsoAlpha2"), "") for r in rows}
    out.update(OVERRIDES)
    return out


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
        time.sleep(1.5)
    return _DA[year].get(reporter)


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    a, _, b = argv[0].partition("-")
    years = list(range(int(a), int(b or a) + 1))
    codes = argv[1:] or codes_in_materials()
    iso = reporters()
    for y in years:
        released = []
        for hs in codes:
            released += fetch(y, hs, iso)
            time.sleep(1.5)
        dates = sorted(d for d in released if d)
        if dates:
            print("""
- id: comtrade-exports-{y}
  title: "UN Comtrade: {y} exports by reporter, HS {codes}"
  url: {api}/preview/C/A/HS?period={y}&flowCode=X&{q}
  publisher: UN Comtrade
  published: {pub}
  retrieved: {today}
  # published = the first reporter's release; each row carries its own `released` date (last: {last}).
""".format(y=y, codes=", ".join(codes), api=API, q=QUERY, pub=dates[0], last=dates[-1], today=time.strftime("%Y-%m-%d")))


if __name__ == "__main__":
    main(sys.argv[1:])
