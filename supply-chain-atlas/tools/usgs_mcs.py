"""Write production release files for minerals from the USGS Mineral Commodity Summaries
data release (one CSV of every chapter's tables), instead of reading the PDFs.

  .venv/bin/python tools/usgs_mcs.py 2026                 # every material in MATERIALS, both years
  .venv/bin/python tools/usgs_mcs.py 2026 salt            # one material
  .venv/bin/python tools/usgs_mcs.py 2026 --find lithium  # what the CSV has for a commodity

Each MCS edition (e.g. 2026, published February 2026) has world production for the two
years before it. Writes data/obs/<material>/<year>.yaml with every country USGS names,
as sector-level sites (`<material>@<CC>`), their output, and their share of the rounded
world total (marked estimated). 'Other countries' isn't a site. Prints the sites that
data/sites/<material>.yaml still needs, and adds the source to sources.yaml if missing.
The CSV (about 3 MB) is cached in tools/.cache/. See docs/model/observations.md.
"""
import argparse
import csv
import io
import os
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _fetch import get, get_json   # noqa: E402
from _sources import add_source    # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# edition -> (ScienceBase item of "Commodity Salient U.S. and World Statistics", publication date)
EDITIONS = {
    2026: ("69837e43b66b01367d7ec7c7", "2026-02-06"),
}
# material -> (MCS chapter, Statistics_detail for countries, chapter name for titles,
#              denominator, unit, multiplier from the CSV's thousand metric tons)
MATERIALS = {
    "salt": ("SALT", "Mine production", "Salt", "world salt production", "t", 1e3),
    "potash": ("POTASH", "Mine production", "Potash", "world potash production (K2O equivalent)", "t K2O", 1e3),
    "ammonia": ("NITROGEN", "Plant production", "Nitrogen (fixed) - ammonia", "world ammonia production (N content)", "t N", 1e3),
}
# Country names as USGS writes them -> ISO 3166-1 alpha-2. The script stops on any it doesn't know.
ISO = {
    "Algeria": "DZ", "Argentina": "AR", "Australia": "AU", "Austria": "AT", "Bahrain": "BH", "Bangladesh": "BD",
    "Belarus": "BY", "Belgium": "BE", "Bolivia": "BO", "Brazil": "BR", "Bulgaria": "BG", "Burma": "MM",
    "Canada": "CA", "Chile": "CL", "China": "CN", "Colombia": "CO", "Congo (Kinshasa)": "CD", "Cuba": "CU",
    "Egypt": "EG", "Finland": "FI", "France": "FR", "Germany": "DE", "Greece": "GR", "India": "IN",
    "Indonesia": "ID", "Iran": "IR", "Iraq": "IQ", "Israel": "IL", "Italy": "IT", "Japan": "JP",
    "Jordan": "JO", "Kazakhstan": "KZ", "Korea, Republic of": "KR", "Kuwait": "KW", "Laos": "LA", "Libya": "LY",
    "Lithuania": "LT", "Malaysia": "MY", "Mexico": "MX", "Morocco": "MA", "Netherlands": "NL",
    "New Zealand": "NZ", "Nigeria": "NG", "Norway": "NO", "Oman": "OM", "Pakistan": "PK", "Peru": "PE",
    "Philippines": "PH", "Poland": "PL", "Portugal": "PT", "Qatar": "QA", "Romania": "RO", "Russia": "RU",
    "Saudi Arabia": "SA", "Senegal": "SN", "South Africa": "ZA", "Spain": "ES", "Sweden": "SE",
    "Switzerland": "CH", "Taiwan": "TW", "Thailand": "TH", "Trinidad and Tobago": "TT", "Tunisia": "TN",
    "Turkey": "TR", "Turkmenistan": "TM", "Ukraine": "UA", "United Arab Emirates": "AE",
    "United Kingdom": "GB", "United States": "US", "Uzbekistan": "UZ", "Venezuela": "VE", "Vietnam": "VN",
}
SKIP = {"World total", "Other countries"}


def rows_for(edition):
    item, _ = EDITIONS[edition]
    meta = get_json("https://www.sciencebase.gov/catalog/item/{}?format=json".format(item))
    f = next(f for f in meta["files"] if f["name"].endswith("_Commodities_Data.csv"))
    text = get(f["url"]).decode("utf-8-sig", "replace").replace("�", "-")
    return list(csv.DictReader(io.StringIO(text)))


def value(s):
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return None          # "W" (withheld), "NA", "—"


def write(edition, material, rows):
    chapter, detail, name, denom, unit, mult = MATERIALS[material]
    world = [r for r in rows if r["MCS chapter"].startswith(chapter) and r["Section"].startswith("World")]
    if not world:
        raise SystemExit("usgs_mcs: no world table for chapter {} in MCS {}".format(chapter, edition))
    sid = "usgs-mcs-{}-{}".format(edition, chapter.lower())
    seen = []
    for year in sorted({r["Year"] for r in world}):
        yr = [r for r in world if r["Year"] == year]
        tot = [r for r in yr if r["Country"] == "World total"]
        tot = next((r for r in tot if "rounded" in r["Statistics_detail"]), tot[0] if tot else None)
        total = value(tot["Value"]) * mult if tot else None
        countries = []
        for r in yr:
            if r["Statistics_detail"] != detail or r["Country"] in SKIP:
                continue
            v = value(r["Value"])
            if v is None:
                continue
            cc = ISO.get(r["Country"])
            if not cc:
                raise SystemExit("usgs_mcs: add '{}' to ISO".format(r["Country"]))
            countries.append((cc, v * mult))
        countries.sort(key=lambda c: -c[1])
        other = next((value(r["Value"]) for r in yr if r["Country"] == "Other countries"
                      and r["Statistics_detail"] == detail), None)
        estimated = sum("Estimated" in r["Notes"] for r in yr if r["Country"] not in SKIP)
        lines = [
            "# USGS Mineral Commodity Summaries {}, {}: {} by country.".format(edition, name.lower(), detail.lower()),
            "# Written by tools/usgs_mcs.py from the MCS data release CSV. Every country USGS names;",
            "# 'Other countries'{} isn't a site. Shares are output / the rounded world total, so marked estimated.".format(
                " (about {:.0%})".format(other * mult / total) if other and total else ""),
            "# {} of {} country figures are USGS estimates.".format(estimated, len(countries)),
            "source: " + sid,
            "period: \"{}\"".format(year),
            "shares: {{basis: volume, denominator: {}, estimated: true}}".format(denom),
            "output: {{unit: {}}}".format(unit),
        ]
        if total:
            lines.append("market: {{value: {:.6g}, unit: {}}}".format(total, unit))
        lines.append("rows:")
        for cc, v in countries:
            share = ", shares: {:.4f}".format(v / total) if total else ""
            lines.append("  - {{from: \"{}@{}\"{}, output: {:.6g}}}".format(material, cc, share, v))
            seen.append(cc)
        path = os.path.join(ROOT, "data", "obs", material, "{}.yaml".format(year))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write("\n".join(lines) + "\n")
        print("  wrote {} ({} countries, world {:.4g} {})".format(os.path.relpath(path, ROOT), len(countries), total or 0, unit))
    added = add_source({"id": sid, "title": "Mineral Commodity Summaries {}: {}".format(edition, name),
                        "url": "https://pubs.usgs.gov/periodicals/mcs{0}/mcs{0}-{1}.pdf".format(edition, chapter.lower()),
                        "publisher": "U.S. Geological Survey", "published": EDITIONS[edition][1]})
    if added:
        print("  added source " + sid)
    return set(seen)


def main(argv):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("edition", type=int, choices=sorted(EDITIONS))
    p.add_argument("materials", nargs="*")
    p.add_argument("--find", help="list what the CSV has for commodities matching this text")
    a = p.parse_args(argv)
    rows = rows_for(a.edition)
    if a.find:
        hits = sorted({(r["MCS chapter"], r["Commodity"], r["Statistics_detail"], r["Unit"]) for r in rows
                       if a.find.lower() in (r["Commodity"] + r["MCS chapter"]).lower() and r["Section"].startswith("World")})
        for h in hits:
            print("  " + " | ".join(h))
        return
    for m in a.materials or sorted(MATERIALS):
        need = write(a.edition, m, rows)
        sites_file = os.path.join(ROOT, "data", "sites", "{}.yaml".format(m))
        have = set()
        if os.path.exists(sites_file):
            with open(sites_file) as f:
                have = {s.get("country") for s in (yaml.safe_load(f) or []) if not s.get("facility")}
        missing = sorted(need - have)
        if missing:
            print("  {} sites still needed in data/sites/{}.yaml: {}".format(m, m, ", ".join(missing)))


if __name__ == "__main__":
    main(sys.argv[1:])
