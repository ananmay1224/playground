"""Find press releases in SEC filings by text, and pull quotable sentences from them.

  .venv/bin/python tools/efts.py search '"Grasberg" mud' --forms 8-K --from 2025-09-01 --to 2025-09-30
  .venv/bin/python tools/efts.py grep <url> "suspend|halt|force majeure" [--max 8]
  .venv/bin/python tools/efts.py add <url> <source-id> "<title>" "<publisher>" <published>

EDGAR full-text search (efts.sec.gov) covers filings since 2001, exhibits included, so
company press releases filed as 8-K or 6-K exhibits (Freeport, Alcoa, Century, Southern
Copper, Rio Tinto, BHP, Teck) are searchable by date. Needs ATLAS_USER_AGENT with a
contact, like tools/sec.py. Prints one line per hit or sentence.
"""
import argparse
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _fetch import get_json, get_text   # noqa: E402
from _sources import add_source          # noqa: E402
from sec import plain                    # noqa: E402

DAY = 86400


def search(q, forms="", start="", end=""):
    params = {"q": q}
    if start or end:
        params.update(dateRange="custom", startdt=start or "2001-01-01", enddt=end or "2030-01-01")
    if forms:
        params["forms"] = forms
    d = get_json("https://efts.sec.gov/LATEST/search-index?" + urllib.parse.urlencode(params), ttl=7 * DAY)
    out = []
    for h in d.get("hits", {}).get("hits", []):
        s = h["_source"]
        acc, fname = h["_id"].split(":", 1)
        cik = str(int(s["ciks"][0]))
        out.append({"date": s.get("file_date"), "form": s.get("form") or s.get("root_forms", [""])[0],
                    "who": (s.get("display_names") or [""])[0],
                    "url": "https://www.sec.gov/Archives/edgar/data/{}/{}/{}".format(cik, acc.replace("-", ""), fname)})
    return sorted(out, key=lambda x: x["date"] or "")


def sentences(url):
    text = plain(get_text(url))
    text = re.sub(r"[ \t\xa0]*\n(?:[ \t\xa0]*\n)+[ \t\xa0]*", "\n\n", text)
    text = re.sub(r"(?<!\n)[ \t\xa0]*\n[ \t\xa0]*(?!\n)", " ", text)
    text = re.sub(r"[ \t\xa0]{2,}", " ", text)
    return [s.strip() for s in re.split(r"(?<=[.;])\s+|\n\n+", text) if len(s.strip()) > 20]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("q")
    s.add_argument("--forms", default="")
    s.add_argument("--from", dest="start", default="")
    s.add_argument("--to", dest="end", default="")
    g = sub.add_parser("grep")
    g.add_argument("url")
    g.add_argument("pattern")
    g.add_argument("--max", type=int, default=8)
    a_ = sub.add_parser("add")
    for k in ("url", "id", "title", "publisher", "published"):
        a_.add_argument(k)
    a = p.parse_args()
    if a.cmd == "search":
        for h in search(a.q, a.forms, a.start, a.end):
            print(h["date"], h["form"], h["who"][:40], h["url"])
    elif a.cmd == "grep":
        pat = re.compile(a.pattern, re.I)
        hits = [x for x in sentences(a.url) if pat.search(x)]
        for x in hits[:a.max]:
            print("  - " + (x if len(x) < 420 else x[:420] + " ..."))
    else:
        print("added" if add_source({"id": a.id, "title": a.title, "url": a.url, "publisher": a.publisher,
                                     "published": a.published}) else "exists", a.id)


if __name__ == "__main__":
    sys.exit(main())
