"""Wikipedia as it stood on a date: for sourcing facts that backtests must see early.

  .venv/bin/python tools/wikipedia.py grep "Nutrien" 2018-06-01 "potash|mine"   # sentences from that revision
  .venv/bin/python tools/wikipedia.py add "Nutrien" 2018-06-01 --as wikipedia-nutrien-2018

A fact cited only to a 2026 source is invisible to an `--as-of 2014` backtest (see
docs/model/time.md). The revision of an article that was live on a date was public on
that date, so it can stand as evidence then. `add` writes a sources.yaml entry whose
url is the revision's permanent link and whose `published` is the revision's own date.
All fetches go through _fetch.py (cached).
"""
import argparse
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _fetch import get_json      # noqa: E402
from _sources import add_source  # noqa: E402

API = "https://en.wikipedia.org/w/api.php?"


def revision(title, date):
    """The revision live at the end of `date` (YYYY-MM-DD): (revid, timestamp, title)."""
    q = {"action": "query", "prop": "revisions", "titles": title, "rvlimit": "1", "rvdir": "older",
         "rvstart": date + "T23:59:59Z", "rvprop": "ids|timestamp", "format": "json", "redirects": "1"}
    d = get_json(API + urllib.parse.urlencode(q), ttl=None)
    page = next(iter(d["query"]["pages"].values()))
    if "revisions" not in page:
        raise SystemExit("no revision of '{}' on or before {}".format(title, date))
    r = page["revisions"][0]
    return r["revid"], r["timestamp"][:10], page["title"]


def text(revid):
    q = {"action": "parse", "oldid": str(revid), "prop": "text", "format": "json"}
    html = get_json(API + urllib.parse.urlencode(q), ttl=None)["parse"]["text"]["*"]
    html = re.sub(r"<(script|style|sup)[^>]*>.*?</\1>", " ", html, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", html)
    t = re.sub(r"&#160;|&nbsp;", " ", t)
    t = re.sub(r"&amp;", "&", t)
    return re.sub(r"\s+", " ", t)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("grep")
    g.add_argument("title"); g.add_argument("date"); g.add_argument("pattern")
    g.add_argument("--max", type=int, default=8)
    a_ = sub.add_parser("add")
    a_.add_argument("title"); a_.add_argument("date"); a_.add_argument("--as", dest="sid", required=True)
    a = p.parse_args()
    revid, ts, title = revision(a.title, a.date)
    if a.cmd == "grep":
        sentences = re.split(r"(?<=[.!?])\s+", text(revid))
        pat = re.compile(a.pattern, re.I)
        hits = [s for s in sentences if pat.search(s)]
        print("{} (revision {}, {}): {} matching sentences".format(title, revid, ts, len(hits)))
        for s in hits[:a.max]:
            print("  - " + (s if len(s) < 350 else s[:350] + " ..."))
        return 0
    ok = add_source({"id": a.sid, "title": "Wikipedia: {} (revision {})".format(title, revid),
                     "url": "https://en.wikipedia.org/w/index.php?title={}&oldid={}".format(
                         urllib.parse.quote(title.replace(" ", "_")), revid),
                     "publisher": "Wikipedia", "published": ts,
                     "_comment": "The revision live on {}; published = that revision's date.".format(a.date)})
    print(("added " if ok else "exists ") + a.sid + " ({}, revision {})".format(ts, revid))
    return 0


if __name__ == "__main__":
    sys.exit(main())
