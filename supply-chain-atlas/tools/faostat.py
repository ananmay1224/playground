"""Write production release files for farm materials from FAOSTAT's bulk download
(the FAOSTAT API now needs a login; the bulk files don't). See docs/model/observations.md.

  .venv/bin/python tools/faostat.py 2020-2024            # every material in ITEMS
  .venv/bin/python tools/faostat.py 2024 wheat           # one material
  .venv/bin/python tools/faostat.py /path/qcl.zip 2024   # a zip you downloaded yourself

Writes data/obs/<material>/<year>.yaml with every country in the top TOP of any
year written, as sector-level sites (`<material>@<CC>`), their output in tonnes, and their
share of the World total. FAO prints tonnes, not shares, so shares are marked
estimated. Prints the sites that data/sites/<material>.yaml still needs. The zip
(about 34 MB) is downloaded into tools/.cache/ and reused for 30 days; it stays out of
git. Only this script reads it; the atlas reads the files.
"""
import csv
import io
import os
import sys
import zipfile

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _fetch import download   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BULK = "https://bulks-faostat.fao.org/production/Production_Crops_Livestock_E_All_Data_(Normalized).zip"
SOURCE = "faostat-qcl-2025-12"
TOP = 12
DATA = "Production_Crops_Livestock_E_All_Data_(Normalized).csv"

# material id -> (FAO item code, description for the denominator)
ITEMS = {
    "wheat": ("15", "world wheat production"),
    "maize": ("56", "world maize production"),
    "soybeans": ("236", "world soybean production"),
    "eggs": ("1062", "world hen egg production"),
    "coffee-beans": ("656", "world green coffee production"),
    "cocoa-beans": ("661", "world cocoa bean production"),
}
PRODUCTION = "5510"   # element code: Production, tonnes
WORLD = "5000"

# FAO area code -> ISO 3166-1 alpha-2. FAO's "China" (351) adds up mainland, Taiwan,
# Hong Kong and Macao, so it's skipped and the parts are used instead. Add codes here
# when a new country reaches the top; the script stops on any it doesn't know.
ISO = {
    "41": "CN", "214": "TW", "100": "IN", "185": "RU", "231": "US", "33": "CA",
    "10": "AU", "165": "PK", "68": "FR", "230": "UA", "223": "TR", "108": "KZ",
    "79": "DE", "9": "AR", "102": "IR", "229": "GB", "173": "PL", "59": "EG",
    "21": "BR", "138": "MX", "101": "ID", "202": "ZA", "238": "ET", "159": "NG",
    "169": "PY", "19": "BO", "234": "UY", "110": "JP", "16": "BD", "44": "CO",
    "106": "IT", "203": "ES", "183": "RO", "97": "HU", "171": "PH", "237": "VN",
    "216": "TH", "117": "KR", "150": "NL", "131": "MY",
    "107": "CI", "81": "GH", "32": "CM", "58": "EC", "95": "HN", "226": "UG", "170": "PE",
    "89": "GT", "157": "NI", "120": "LA", "56": "DO", "168": "PG", "197": "SL", "217": "TG",
    "48": "CR", "236": "VE", "123": "LR", "29": "BI", "184": "RW", "215": "TZ", "114": "KE", "37": "CF", "90": "GN", "250": "CD",
}
SKIP = {"351"}


def read(zip_path, codes, years):
    out = {}
    with zipfile.ZipFile(zip_path) as z, z.open(DATA) as f:
        for row in csv.DictReader(io.TextIOWrapper(f, "latin-1")):
            if (row["Item Code"] in codes and row["Element Code"] == PRODUCTION
                    and row["Year"] in years and row["Value"]):
                out.setdefault((row["Item Code"], row["Year"]), []).append(row)
    return out


def top_countries(rows):
    countries = [r for r in rows if int(r["Area Code"]) < 5000 and r["Area Code"] not in SKIP]
    return sorted(countries, key=lambda r: -float(r["Value"]))[:TOP]


def write(material, year, rows, keep):
    """`keep`: FAO area codes to list, the top TOP of any year written, so a country
    that drops out of the top doesn't keep showing an older year's share."""
    item, denominator = ITEMS[material]
    world = [r for r in rows if r["Area Code"] == WORLD]
    if not world:
        raise SystemExit("faostat: no World total for {} {}".format(material, year))
    total = float(world[0]["Value"])
    countries = [r for r in rows if r["Area Code"] in keep]
    countries.sort(key=lambda r: -float(r["Value"]))
    lines = [
        "# FAOSTAT crops and livestock production (QCL), {}. Written by tools/faostat.py.".format(year),
        "# Countries in the top {} in any year written, as sector-level sites. FAO prints tonnes; shares are".format(TOP),
        "# output / World total, so they're marked estimated. `flag` is FAO's: A official,",
        "# E estimated, I imputed, X from an international organisation.",
        "source: {}".format(SOURCE),
        "period: \"{}\"".format(year),
        "shares: {{basis: volume, denominator: {}, estimated: true}}".format(denominator),
        "output: {unit: t}",
        "market: {{value: {:.6g}, unit: t}}".format(total),
        "rows:",
    ]
    cc_seen = []
    for r in countries:
        cc = ISO.get(r["Area Code"])
        if not cc:
            raise SystemExit("faostat: add FAO area {} ({}) to ISO".format(r["Area Code"], r["Area"]))
        v = float(r["Value"])
        cc_seen.append(cc)
        lines.append("  - {{from: \"{m}@{cc}\", shares: {s:.4f}, output: {v:.6g}, notes: \"flag {f}\"}}".format(
            m=material, cc=cc, s=v / total, v=v, f=r["Flag"] or "A"))
    path = os.path.join(ROOT, "data", "obs", material, "{}.yaml".format(year))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("  wrote {} ({} countries = {:.0%} of {:.4g} t)".format(
        os.path.relpath(path, ROOT), len(cc_seen),
        sum(float(r["Value"]) for r in countries) / total, total))
    return cc_seen


def main(argv):
    if argv and not argv[0].endswith(".zip"):
        argv = [download(BULK, ttl=30 * 86400)] + argv
    if len(argv) < 2:
        raise SystemExit(__doc__)
    a, _, b = argv[1].partition("-")
    years = [str(y) for y in range(int(a), int(b or a) + 1)]
    materials = argv[2:] or sorted(ITEMS)
    data = read(argv[0], {ITEMS[m][0] for m in materials}, set(years))
    for m in materials:
        sites_file = os.path.join(ROOT, "data", "sites", "{}.yaml".format(m))
        have = set()
        if os.path.exists(sites_file):
            with open(sites_file) as f:
                have = {s.get("country") for s in (yaml.safe_load(f) or []) if not s.get("facility")}
        keep = {r["Area Code"] for y in years for r in top_countries(data.get((ITEMS[m][0], y), []))}
        need = set()
        for y in years:
            need |= set(write(m, y, data.get((ITEMS[m][0], y), []), keep))
        missing = sorted(need - have)
        if missing:
            print("  {} sites still needed in data/sites/{}.yaml: {}".format(m, m, ", ".join(missing)))


if __name__ == "__main__":
    main(sys.argv[1:])
