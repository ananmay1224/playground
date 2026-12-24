"""Capture TrendForce quarterly ranking releases (DRAM, NAND, foundry) without reading them by eye.

  .venv/bin/python tools/trendforce.py                  # every quarter `atlas due` says is missing
  .venv/bin/python tools/trendforce.py dram 3Q26        # one feed and quarter
  .venv/bin/python tools/trendforce.py --url <release>  # one release; the feed comes from its title
  options: --pages N (index pages to scan, default 12)  --force (overwrite an existing file)

For each release it crawls the press index (five titles a page, newest first), reads
the ranking table image with the Mac's own OCR (tools/extract.swift), checks the
numbers against each other, and writes data/obs/<material>/<period>.yaml plus the
sources.yaml entry. Checks: listed revenues plus Others add up to Total; every row's
revenue / share gives the same market size; each row's QoQ matches its two revenue
columns. A file that fails a check is still written, with `# CHECK:` lines at the
top, and the script prints the image path: look at that image, fix the file, delete
the CHECK lines. The prior-quarter column is compared with what we already have and
any restatement is printed, not written (store it as `<period>-restated.yaml`).

Output is one line per release on success, so running this costs almost no context.
"""
import argparse
import difflib
import glob
import html
import os
import re
import sys
from datetime import date

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _extract import crop, number, ocr_boxes, ocr_rows   # noqa: E402
from _fetch import FetchError, download, get_text   # noqa: E402
from _sources import add_source                     # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
BASE = "https://www.trendforce.com"
INDEX = BASE + "/presscenter/news/Semiconductors?page={}"

# feed id -> (material, slug for source ids, title must match)
FEEDS = {
    "trendforce-dram-quarterly": ("dram", "dram", re.compile(r"\bDRAM\b(?!.*NAND)", re.I)),
    "trendforce-nand-quarterly": ("nand-flash", "nand", re.compile(r"\bNAND\b", re.I)),
    "trendforce-foundry-quarterly": ("logic-wafer", "foundry", re.compile(r"\bfoundr(y|ies)\b", re.I)),
}
SLUG = {v[1]: k for k, v in FEEDS.items()}
REVENUE = re.compile(r"revenue|ranking", re.I)


# ------------------------------------------------------------------ quarters
def tf_label(period):          # 2026-Q3 -> 3Q26
    y, q = period.split("-Q")
    return "{}Q{}".format(q, y[2:])


def period_of(label):          # 3Q26 -> 2026-Q3
    return "20{}-Q{}".format(label[2:], label[0])


def prev_period(period):
    y, q = int(period[:4]), int(period[-1])
    return "{}-Q{}".format(y - 1, 4) if q == 1 else "{}-Q{}".format(y, q - 1)


def quarter_in(title):
    m = re.search(r"\b([1-4])Q(\d{2})\b", title)
    if m:
        return "20{}-Q{}".format(m.group(2), m.group(1))
    m = re.search(r"\b(first|second|third|fourth) quarter of (20\d\d)", title, re.I)
    if m:
        return "{}-Q{}".format(m.group(2), ["first", "second", "third", "fourth"].index(m.group(1).lower()) + 1)
    return None


# ------------------------------------------------------------------ press index
def index_items(pages):
    """Yield (url, title, date) newest first. Pages are cached for six hours."""
    for n in range(1, pages + 1):
        try:
            page = get_text(INDEX.format(n), ttl=6 * 3600)
        except FetchError as e:
            print("  index page {}: {}".format(n, e))
            return
        items = re.findall(r'href="(/presscenter/news/(\d{8})-\d+\.html)"[^>]*>\s*<strong>([^<]+)</strong>', page)
        if not items:
            return
        for path, d, title in items:
            yield BASE + path, html.unescape(title).strip(), "{}-{}-{}".format(d[:4], d[4:6], d[6:])


def find_releases(wanted, pages):
    """wanted: {(feed, period)} -> {(feed, period): url}. Stops once all are found or
    the index is older than every wanted quarter."""
    found, oldest = {}, min(p for _, p in wanted)
    # A quarter's ranking can't come out before the quarter ends.
    y, q = int(oldest[:4]), int(oldest[-1])
    floor = "{}-{:02d}-01".format(y + (q == 4), 1 if q == 4 else 3 * q + 1)
    for url, title, d in index_items(pages):
        q = quarter_in(title)
        if q and REVENUE.search(title):
            for feed, (_, _, pat) in FEEDS.items():
                if (feed, q) in wanted and (feed, q) not in found and pat.search(title):
                    found[(feed, q)] = url
        if len(found) == len(wanted) or d < floor:
            break
    return found


# ------------------------------------------------------------------ release
def read_release(url):
    page = get_text(url)
    title = html.unescape(re.search(r'<meta property="og:title" content="([^"]*)"', page).group(1)).strip()
    pub = re.search(r'"datePublished":\s*"(\d{4}-\d\d-\d\d)', page)
    art = page[page.find('<article'):page.find('</article>')]
    imgs = re.findall(r'<img[^>]+src="(https://img\.trendforce\.com/[^"]+)"', art)
    return {"url": url, "title": title, "published": pub.group(1) if pub else None, "images": imgs}


# ------------------------------------------------------------------ table
QLABEL = re.compile(r"^[1-4]Q\d{2}$")
QOQ = re.compile(r"^Q[O0o]Q\b", re.I)        # "QoQ", "QoQ (%)", OCR's "Q0Q"
# OCR often reads the Q in a column header as 0, O or D ("1026" for 1Q26).
HEADQ = re.compile(r"^([1-4])[Q0OD](\d{2})$")


def head_label(text):
    m = HEADQ.match(text.replace(" ", ""))
    return "{}Q{}".format(m.group(1), m.group(2)) if m else None


def parse_table(path, period, scale=1):
    boxes = ocr_boxes(path, scale)
    rows = ocr_rows(boxes)
    text = " ".join(b.text for b in boxes)
    # OCR reads "US$" as "USS" or "US5" at times.
    unit = (1e9 if re.search(r"US\S? ?B\b|billion", text, re.I)
            else 1e6 if re.search(r"US\S? ?M\b|million", text, re.I) else None)
    head_i = next((i for i, r in enumerate(rows) if sum(bool(head_label(b.text)) for b in r) >= 2), None)
    if head_i is None:
        return None
    heads = [b for b in rows[head_i] if head_label(b.text) or QOQ.match(b.text)]
    cols = [{"label": "QoQ" if QOQ.match(b.text) else head_label(b.text), "x": (b.x0 + b.x1) / 2, "vals": {}} for b in heads]
    left = min(c["x"] for c in cols) - 60
    width = min(abs(a["x"] - b["x"]) for a, b in zip(cols, cols[1:])) / 2 if len(cols) > 1 else 60
    table, low, caption = [], [], ""
    for r in rows[head_i + 1:]:
        cells = [(b, number(b.text)) for b in r]
        nums = [(b, v) for b, v in cells if v is not None and (b.x0 + b.x1) / 2 > left]
        if not nums:
            # A name on its own line above its numbers, a caption under one
            # ("(SK hynix + Solidigm)"), or notes. Keep it in case the next row has no name.
            caption = " ".join(b.text for b in r if (b.x0 + b.x1) / 2 <= left)
            continue
        name = " ".join(b.text for b, v in cells if (b.x0 + b.x1) / 2 <= left and not re.fullmatch(r"\d{1,2}\.?", b.text))
        if not name.strip() and caption and not caption.startswith("("):
            name = caption
        caption = ""
        row = {"name": name.strip(), "cells": {}, "y": (min(b.y0 for b in r), max(b.y1 for b in r)),
               "x": (min(b.x0 for b in r), max(b.x1 for b in r))}
        for b, v in nums:
            c = min(cols, key=lambda c: abs(c["x"] - (b.x0 + b.x1) / 2))
            if abs(c["x"] - (b.x0 + b.x1) / 2) <= width:
                row["cells"][id(c)] = (b.text, v)
                if b.conf < 0.5:
                    low.append("{} {}".format(name, b.text))
        table.append(row)
        if _norm(row["name"]).startswith("total"):
            break              # "Total" or "Total of Top 10": the last row
    # A quarter column holds shares if its cells are percentages, revenue otherwise.
    cur, prev = tf_label(period), tf_label(prev_period(period))
    spec = {}
    for c in cols:
        pct = [t.endswith("%") for r in table for k, (t, _) in r["cells"].items() if k == id(c)]
        kind = "qoq" if c["label"] == "QoQ" else ("share" if pct and sum(pct) > len(pct) / 2 else "rev")
        which = "cur" if c["label"] == cur else "prev" if c["label"] == prev else c["label"]
        spec.setdefault("{}_{}".format(kind, which) if kind != "qoq" else "qoq", id(c))
    out = []
    for r in table:
        get = lambda k: r["cells"].get(spec.get(k), (None, None))[1]   # noqa: E731
        out.append({"name": r["name"], "box": (r["x"][0], r["y"][0], r["x"][1], r["y"][1]), "rev": get("rev_cur"), "rev_prev": get("rev_prev"),
                    "share": get("share_cur"), "share_prev": get("share_prev"), "qoq": get("qoq")})
    return {"rows": out, "unit": unit, "low_conf": low, "has": sorted(spec), "header": [c["label"] for c in cols]}


# ------------------------------------------------------------------ companies
# Cyrillic letters OCR sometimes returns for Latin look-alikes ("Kiоxіa").
HOMOGLYPHS = str.maketrans("аеіорсухкмтвнАЕІОРСХКМТВН", "aeiopcyxkmtbhAEIOPCXKMTBH")


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", s.translate(HOMOGLYPHS).lower())


def match_company(name, idx):
    """(company id, via_alias) for a name as printed, or None. Exact first, then a
    prefix either way ("SK hynix Group", "Toshiba" for "Toshiba Memory"), then a close
    spelling (OCR's "GlobalFoundres")."""
    n = _norm(name)
    if not n:
        return None
    if n in idx:
        return idx[n]
    pre = {idx[k] for k in idx if len(k) >= 4 and len(n) >= 4 and (n.startswith(k) or k.startswith(n))}
    if len(pre) == 1:
        return pre.pop()
    close = difflib.get_close_matches(n, list(idx), n=1, cutoff=0.8)
    return idx[close[0]] if close else None


def company_index():
    idx = {}
    for p in glob.glob(os.path.join(ROOT, "data", "companies", "*.yaml")):
        with open(p) as f:
            c = yaml.safe_load(f)
        keys = [(c["id"], False), (c.get("name", ""), False)] + [(a, True) for a in c.get("aliases") or []]
        first = c.get("name", "").split()[0] if c.get("name") else ""
        if len(first) > 3:
            keys.append((first, False))
        for k, alias in keys:
            idx.setdefault(_norm(k), (c["id"], alias))
    return idx


# ------------------------------------------------------------------ checks
def check(t):
    problems = []
    rows = t["rows"]
    total = next((r for r in rows if _norm(r["name"]).startswith("total")), None)
    others = next((r for r in rows if _norm(r["name"]).startswith("other")), None)
    firms = [r for r in rows if r not in (total, others)]
    if t["unit"] is None:
        problems.append("revenue unit not found in the image (assumed US$M)")
    if t["low_conf"]:
        problems.append("low OCR confidence: " + ", ".join(t["low_conf"]))
    if not all(k in t["has"] for k in ("rev_cur", "share_cur")):
        problems.append("couldn't find current-quarter revenue and share columns (header: {})".format(t["header"]))
        return problems, total, others, firms
    for r in firms:
        if r["rev"] is None or r["share"] is None:
            problems.append("{}: missing revenue or share".format(r["name"]))
    if total and total["rev"]:
        s = sum(r["rev"] or 0 for r in firms) + (others["rev"] or 0 if others else 0)
        if abs(s - total["rev"]) > max(2, 0.003 * total["rev"]):
            problems.append("rows add up to {:,.0f}, Total says {:,.0f}".format(s, total["rev"]))
    # Every row's revenue / share should give the same market size (shares are rounded,
    # so allow for half a unit of the last printed digit).
    big = [r for r in firms if r["rev"] and r["share"] and r["share"] >= 0.05]
    if big:
        mkt = sum(r["rev"] for r in big) / sum(r["share"] for r in big)
        for r in firms:
            if r["rev"] and r["share"]:
                if abs(r["rev"] / mkt - r["share"]) > 0.0006 + 0.003 * r["share"]:
                    problems.append("{}: share {:.1%} but revenue implies {:.2%}".format(r["name"], r["share"], r["rev"] / mkt))
    for r in firms + ([others] if others else []) + ([total] if total else []):
        if r["rev"] and r["rev_prev"] and r["qoq"] is not None:
            got = r["rev"] / r["rev_prev"] - 1
            if abs(got - r["qoq"]) > 0.0015 + 1 / r["rev_prev"]:
                problems.append("{}: QoQ says {:.1%}, revenues give {:.1%}".format(r["name"], r["qoq"], got))
    return problems, total, others, firms


# ------------------------------------------------------------------ writing
def previous_file(material, period):
    files = sorted(p for p in glob.glob(os.path.join(ROOT, "data", "obs", material, "20??-Q?.yaml"))
                   if os.path.basename(p)[:7] < period)
    return files[-1] if files else None


def carried_lines(path):
    """`shares:`/`output:` lines and product notes from the last quarter's file."""
    if not path:
        return [], {}
    notes, keys = [], {}
    with open(path) as f:
        lines = f.read().splitlines()
    for i, l in enumerate(lines):
        if l.startswith("# ") and i > 0 and not re.search(r"Transcribed|Taken from|prior-quarter|CHECK", l):
            notes.append(l)
        m = re.match(r"(shares|output): (.*)", l)
        if m:
            keys[m.group(1)] = l
    return notes, keys


def num(v):
    """6.0981e+10 style: PyYAML only reads a float with a dot and a signed exponent."""
    mant, exp = "{:.5e}".format(v).split("e")
    mant = mant.rstrip("0").rstrip(".")
    if "." not in mant:
        mant += ".0"
    return "{}e{}{:02d}".format(mant, "+" if int(exp) >= 0 else "-", abs(int(exp)))


def compare_prior(material, period, firms, cidx):
    path = os.path.join(ROOT, "data", "obs", material, "{}.yaml".format(period))
    if not os.path.exists(path):
        return ["no {} file yet; the prior-quarter column could fill it".format(period)]
    with open(path) as f:
        have = {r["from"]: r.get("shares") for r in yaml.safe_load(f).get("rows", [])}
    out = []
    # The prior-quarter column isn't checked like the current one, so only trust a
    # share that agrees with its own revenue (an OCR slip would read as a restatement).
    big = [r for r in firms if r["rev_prev"] and r["share_prev"] and r["share_prev"] >= 0.05]
    mkt = sum(r["rev_prev"] for r in big) / sum(r["share_prev"] for r in big) if big else None
    for r in firms:
        if r["share_prev"] is not None and not 0 <= r["share_prev"] <= 1:
            continue
        if mkt and r["rev_prev"] and r["share_prev"] and \
                abs(r["rev_prev"] / mkt - r["share_prev"]) > 0.0006 + 0.003 * r["share_prev"]:
            continue
        cid = (match_company(r["name"], cidx) or (None,))[0]
        old = have.get(cid)
        old = old.get("value") if isinstance(old, dict) else old
        if cid and old is not None and r["share_prev"] is not None and abs(old - r["share_prev"]) > 0.0015:
            out.append("{} {:.1%} -> {:.1%}".format(cid, old, r["share_prev"]))
    return ["{} restated: {}".format(period, ", ".join(out))] if out else []


def capture(feed, period, url, force=False):
    material, slug, _ = FEEDS[feed]
    out = os.path.join(ROOT, "data", "obs", material, "{}.yaml".format(period))
    rel_out = os.path.relpath(out, ROOT)
    if os.path.exists(out) and not force:
        print("  {}: already there (--force to overwrite)".format(rel_out))
        return 0
    rel = read_release(url)
    table, img = None, None
    for u in rel["images"]:
        img = download(u)
        table = parse_table(img, period)
        if table and table["rows"]:
            break
    if not table or not table["rows"]:
        print("  {} {}: no ranking table found in {} image(s) of {}".format(slug, period, len(rel["images"]), url))
        return 2
    # Vision misreads small digits now and then (7 as 1); an upscaled pass usually
    # reads them right. Keep the first pass whose numbers agree with each other.
    for scale in (1, 2, 3):
        t = table if scale == 1 else parse_table(img, period, scale)
        if not t or not t["rows"]:
            continue
        res = check(t)
        if scale == 1 or len(res[0]) < len(problems):
            table, (problems, total, others, firms) = t, res
        if not problems:
            break
    unit = table["unit"] or 1e6
    cidx = company_index()
    rows = []
    for r in firms:
        hit = match_company(r["name"], cidx)
        if not hit:
            problems.append("unknown company '{}' (add it to data/companies/ or an alias)".format(r["name"]))
            continue
        cid, alias = hit
        bits = ["from: {}".format(cid)]
        if r["share"] is not None:
            bits.append("shares: {}".format(round(r["share"], 4)))
        if r["rev"] is not None:
            bits.append("output: {}".format(num(r["rev"] * unit)))
        if alias:
            bits.append('notes: "{}"'.format(r["name"]))
        rows.append("  - {" + ", ".join(bits) + "}")
    notes, keys = carried_lines(previous_file(material, period))
    sid = "trendforce-{}-{}".format(slug, tf_label(period).lower())
    lines = ["# CHECK: " + p for p in problems]
    lines += ["# " + re.sub(r",? Says TrendForce$", "", rel["title"]) + ", Says TrendForce",
              "# Read from the ranking table image by tools/trendforce.py (OCR, cross-checked)."]
    lines += notes
    lines += ["source: " + sid, "period: " + period,
              keys.get("shares", "shares: {basis: revenue, denominator: unstated}"),
              keys.get("output", "output: {unit: USD}")]
    if total and total["rev"]:
        if others:
            lines.append("market: {{value: {}, unit: USD}}".format(num(total["rev"] * unit)))
        else:
            lines.append("total: {{value: {}, unit: USD}}".format(num(total["rev"] * unit)))
            lines.append("covers: {}".format(round(sum(r["share"] or 0 for r in firms), 4)))
    lines += ["rows:"] + rows
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        f.write("\n".join(lines) + "\n")
    added = add_source({"id": sid, "title": re.sub(r",? Says TrendForce$", "", rel["title"]), "url": url,
                        "publisher": "TrendForce", "published": rel["published"], "feed": feed})
    restated = compare_prior(material, prev_period(period), firms, cidx)
    msg = "  wrote {} ({} rows{}){}".format(rel_out, len(rows), ", source added" if added else "",
                                          "" if not problems else "  NEEDS REVIEW")
    print(msg)
    for p in problems:
        print("    check: " + p)
    for p in restated:
        print("    note: " + p)
    if problems:
        # Crop just the rows named in the problems: a strip costs far less to look at
        # than the whole table.
        named = [r for r in firms + [x for x in (others, total) if x] if any(r["name"] in p for p in problems)]
        for r in named or []:
            strip = crop(img, r["box"], "{}-{}.png".format(img, _norm(r["name"])))
            print("    look at: {}  ({})".format(strip, r["name"]))
        print("    whole table: " + img)
    return 2 if problems else 0


def wanted_from_due():
    from atlas.feeds import due
    from atlas.load import load
    ds = load()
    out = set()
    for r in due(ds, date.today()):
        if r["feed"] in FEEDS:
            out |= {(r["feed"], g) for g in r["gaps"]}
            if r["status"] in ("due", "overdue"):
                out.add((r["feed"], r["next"]))
    return out


def main(argv):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("feed", nargs="?", choices=sorted(SLUG))
    p.add_argument("quarter", nargs="?", help="e.g. 3Q26")
    p.add_argument("--url")
    p.add_argument("--pages", type=int, default=12)
    p.add_argument("--force", action="store_true")
    a = p.parse_args(argv)
    if a.url:
        rel = read_release(a.url)
        q = quarter_in(rel["title"])
        feed = SLUG.get(a.feed) or next((f for f, (_, _, pat) in FEEDS.items() if pat.search(rel["title"])), None)
        if not (q and feed):
            raise SystemExit("can't tell the feed or quarter from: " + rel["title"])
        return capture(feed, q, a.url, a.force)
    if a.feed:
        if not (a.quarter and QLABEL.match(a.quarter)):
            raise SystemExit("give a quarter like 3Q26")
        wanted = {(SLUG[a.feed], period_of(a.quarter))}
    else:
        wanted = wanted_from_due()
    if not wanted:
        print("  nothing due from TrendForce")
        return 0
    found = find_releases(wanted, a.pages)
    rc = 0
    for feed, period in sorted(wanted, key=lambda w: (w[1], w[0])):
        if (feed, period) not in found:
            print("  {} {}: not in the first {} index pages yet".format(FEEDS[feed][1], tf_label(period), a.pages))
            continue
        rc = max(rc, capture(feed, period, found[(feed, period)], a.force))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
