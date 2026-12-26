"""SEC EDGAR without reading filings: list them, pull XBRL figures, grep the text, add sources.

  .venv/bin/python tools/sec.py filings INTC                      # recent 10-Ks: date, period, URL
  .venv/bin/python tools/sec.py facts INTC InventoryNet CostOfGoodsAndServicesSold
  .venv/bin/python tools/sec.py grep INTC "wafer fab|assembly and test" [--fy 2025] [--max 12]
  .venv/bin/python tools/sec.py add INTC 2025 --as intel          # sources.yaml entry for that 10-K
  options: --form 10-K (default; 20-F for foreign filers, 10-Q for quarters)

`facts` prints one line per concept and fiscal year (the value as filed in that year's
annual report, with its filing date for `published`). `grep` prints only the sentences
that match, so a 300-page 10-K costs a few hundred tokens instead of being read. All
responses are cached in tools/.cache/ (filings forever, indexes for a day).
"""
import argparse
import glob
import html
import os
import re
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _fetch import FetchError, get_json, get_text   # noqa: E402
from _sources import add_source         # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAY = 86400


# Tickers we use, so the common case needs no lookup. Anything else goes through
# SEC's ticker file, or pass the CIK itself.
KNOWN = {"INTC": 50863, "AMD": 2488, "MU": 723125, "WDC": 106040, "SNDK": 2023554, "GFS": 1709048, "TSM": 1046179}


def cik_of(who):
    if who.isdigit():
        return int(who)
    if who.upper() in KNOWN:
        return KNOWN[who.upper()]
    for r in get_json("https://www.sec.gov/files/company_tickers.json", ttl=30 * DAY).values():
        if r["ticker"].upper() == who.upper():
            return int(r["cik_str"])
    raise SystemExit("no SEC ticker " + who)


def filings(cik, form):
    sub = get_json("https://data.sec.gov/submissions/CIK{:010d}.json".format(cik), ttl=DAY)
    rec = sub["filings"]["recent"]
    out = []
    for i, f in enumerate(rec["form"]):
        if f == form:
            acc = rec["accessionNumber"][i]
            out.append({"form": f, "filed": rec["filingDate"][i], "period": rec["reportDate"][i],
                        "fy": int(rec["reportDate"][i][:4]) if rec["reportDate"][i] else None,
                        "url": "https://www.sec.gov/Archives/edgar/data/{}/{}/{}".format(
                            cik, acc.replace("-", ""), rec["primaryDocument"][i])})
    return sub["name"], out


def pick(fl, fy):
    if fy is None:
        return fl[0]
    for f in fl:
        if f["fy"] == fy:
            return f
    raise SystemExit("no filing for fiscal year {} (have {})".format(fy, ", ".join(str(f["fy"]) for f in fl)))


def cmd_filings(a):
    name, fl = filings(cik_of(a.who), a.form)
    print(name)
    for f in fl[:a.max]:
        print("  FY{}  period {}  filed {}  {}".format(f["fy"], f["period"], f["filed"], f["url"]))


def cmd_facts(a):
    facts = get_json("https://data.sec.gov/api/xbrl/companyfacts/CIK{:010d}.json".format(cik_of(a.who)), ttl=DAY)
    print(facts["entityName"])
    for concept in a.concepts:
        node = next((facts["facts"][ns][concept] for ns in facts["facts"] if concept in facts["facts"][ns]), None)
        if not node:
            close = sorted(c for ns in facts["facts"] for c in facts["facts"][ns] if concept.lower() in c.lower())
            print("  {}: not reported{}".format(concept, "; similar: " + ", ".join(close[:8]) if close else ""))
            continue
        for unit, vals in node["units"].items():
            # The value as first filed in a full-year report for that fiscal year.
            seen = {}
            for v in vals:
                if v.get("form") != a.form or v.get("fp") not in ("FY", None):
                    continue
                if a.form in ("10-K", "20-F") and "start" in v and (int(v["end"][:4]) - int(v["start"][:4])) * 12 + \
                        int(v["end"][5:7]) - int(v["start"][5:7]) < 11:
                    continue      # a quarter tagged inside the annual report
                key = v["end"]
                if key not in seen or v["filed"] < seen[key]["filed"]:
                    seen[key] = v
            for end in sorted(seen, reverse=True)[:a.max]:
                v = seen[end]
                print("  {:34} {} {:>18,.0f} {}  filed {}  {}".format(concept, end, v["val"], unit, v["filed"], v["accn"]))


def plain(doc):
    doc = re.sub(r"(?is)<(script|style|ix:header).*?</\1>", " ", doc)
    doc = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d)>", "\n", doc)
    doc = html.unescape(re.sub(r"<[^>]+>", " ", doc))
    return re.sub(r"[ \t\xa0]+", " ", doc)


def cmd_grep(a):
    name, fl = filings(cik_of(a.who), a.form)
    f = pick(fl, a.fy)
    text = plain(get_text(f["url"]))
    # Some filings (Cal-Maine's) break the line after nearly every word. Treat a single
    # line break as a space and only a blank line as a paragraph break.
    text = re.sub(r"[ \t\xa0]*\n(?:[ \t\xa0]*\n)+[ \t\xa0]*", "\n\n", text)
    text = re.sub(r"(?<!\n)[ \t\xa0]*\n[ \t\xa0]*(?!\n)", " ", text)
    text = re.sub(r"[ \t\xa0]{2,}", " ", text)
    sentences = re.split(r"(?<=[.;])\s+|\n\n+", text)
    pat = re.compile(a.pattern, re.I)
    hits = [s.strip() for s in sentences if pat.search(s) and len(s.strip()) > 20]
    print("{} {} FY{} (filed {}): {} matching sentences{}".format(
        name, a.form, f["fy"], f["filed"], len(hits), ", first {}".format(a.max) if len(hits) > a.max else ""))
    for s in hits[:a.max]:
        print("  - " + (s if len(s) < 400 else s[:400] + " ..."))


def cmd_add(a):
    name, fl = filings(cik_of(a.who), a.form)
    f = pick(fl, a.fy)
    cid = a.as_ or a.who.lower()
    cfile = os.path.join(ROOT, "data", "companies", cid + ".yaml")
    if os.path.exists(cfile):
        with open(cfile) as fh:
            name = yaml.safe_load(fh).get("name", name)
    feeds = {x["id"] for x in yaml.safe_load(open(os.path.join(ROOT, "data", "feeds.yaml")))}
    sid = "{}-{}-{}".format(cid, a.form.lower().replace("-", ""), f["fy"])
    entry = {"id": sid, "title": "{} Form {}, fiscal year {}".format(name, a.form, f["fy"]), "url": f["url"],
             "publisher": "SEC EDGAR", "published": f["filed"]}
    feed = "{}-{}".format(cid, a.form.lower().replace("-", ""))
    if feed in feeds:
        entry["feed"] = feed
    print(("added " if add_source(entry) else "already there: ") + sid)


def main(argv):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = p.add_subparsers(dest="cmd", required=True)
    for n in ("filings", "facts", "grep", "add"):
        s = sp.add_parser(n)
        s.add_argument("who", help="ticker or CIK")
        s.add_argument("--form", default="10-K")
        s.add_argument("--max", type=int, default=5 if n != "grep" else 12)
        if n == "facts":
            s.add_argument("concepts", nargs="+")
        if n == "grep":
            s.add_argument("pattern")
            s.add_argument("--fy", type=int)
        if n == "add":
            s.add_argument("fy", type=int)
            s.add_argument("--as", dest="as_", help="company id in data/companies/")
    a = p.parse_args(argv)
    {"filings": cmd_filings, "facts": cmd_facts, "grep": cmd_grep, "add": cmd_add}[a.cmd](a)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except FetchError as e:
        if "HTTP 403" in str(e):
            raise SystemExit("SEC refused the request (403). SEC asks automated clients to name a contact: "
                             "set ATLAS_USER_AGENT, e.g. 'supply-chain-atlas you@example.com'.\n" + str(e))
        raise
