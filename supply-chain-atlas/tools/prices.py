"""Fetch price series. See docs/model/prices.md.

  .venv/bin/python tools/prices.py commodities        # World Bank monthly + BLS eggs -> data/prices/
  .venv/bin/python tools/prices.py shares [company..]  # daily share prices -> tools/.cache/prices/ (not committed)
  .venv/bin/python tools/prices.py intraday [--drafts]  # intraday bars around recent events, before Yahoo drops them
  .venv/bin/python tools/prices.py futures             # daily commodity futures -> tools/.cache/prices/futures/ (not committed)

Commodity prices we may republish (World Bank: CC BY 4.0; BLS: US public domain) are
written to data/prices/<id>.csv, with data/prices/series.yaml regenerated from SERIES
below and a source entry per release. Share prices come from Yahoo's chart API,
whose terms don't allow redistribution, so they only ever go to the local cache.
Prints one line per file written.
"""
import argparse
import io
import json
import os
import re
import sys
import time
import zipfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _fetch import FetchError, get, get_json, get_text   # noqa: E402
from _sources import add_source                           # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRICES = os.path.join(ROOT, "data", "prices")
LOCAL = os.path.join(ROOT, "tools", ".cache", "prices")
DAY = 86400

WB_PAGE = "https://www.worldbank.org/en/research/commodity-markets"
WB_LICENCE = "CC BY 4.0 (World Bank Commodity Price Data)"
BLS_LICENCE = "Public domain (US government work)"

# id: (column or series code, material, region, unit, basis, proxy, notes)
SERIES = {
    "wb-natural-gas-europe": ("Natural gas, Europe", "natural-gas", "europe", "USD/mmbtu", "average", "",
                              "Netherlands TTF from 2015; before that, the average import border price into Germany."),
    "wb-natural-gas-us": ("Natural gas, US", "natural-gas", "US", "USD/mmbtu", "average", "",
                          "Henry Hub, Louisiana."),
    "wb-urea": ("Urea", "ammonia", "world", "USD/t", "average",
                "Urea is made from ammonia and is the most traded nitrogen fertiliser. The World Bank has no ammonia price.",
                "Granular, f.o.b. Middle East (Black Sea before mid-2000s)."),
    "wb-wheat-us-hrw": ("Wheat, US HRW", "wheat", "world", "USD/t", "average", "",
                        "US Gulf export price, the usual world benchmark."),
    "wb-maize": ("Maize", "maize", "world", "USD/t", "average", "", "US No. 2 yellow, f.o.b. US Gulf."),
    "wb-soybeans": ("Soybeans", "soybeans", "world", "USD/t", "average", "", "c.i.f. Rotterdam."),
    "wb-soybean-meal": ("Soybean meal", "soybean-meal", "world", "USD/t", "average", "", "c.i.f. Rotterdam."),
    "wb-copper": ("Copper", "copper", "world", "USD/t", "average", "", "LME grade A, settlement price."),
    "wb-aluminium": ("Aluminum", "aluminium", "world", "USD/t", "average", "", "LME primary, 99.7% purity."),
    "wb-potash": ("Potassium chloride", "potash", "world", "USD/t", "average", "", "Standard grade, spot, f.o.b. Vancouver."),
    "wb-coffee-arabica": ("Coffee, Arabica", "coffee-beans", "world", "USD/kg", "average", "",
                          "International Coffee Organization indicator price, other mild arabicas."),
    "wb-coffee-robusta": ("Coffee, Robusta", "coffee-beans", "world", "USD/kg", "average", "",
                          "ICO indicator price, robustas."),
    "wb-cocoa": ("Cocoa", "cocoa-beans", "world", "USD/kg", "average", "",
                 "International Cocoa Organization daily price, average of New York and London futures."),
    "bls-eggs-us": ("APU0000708111", "eggs", "US", "USD/dozen", "retail_average", "",
                    "Grade A large, US city average retail price. Retail lags the wholesale market by weeks."),
}

# Exchange (ISO 10383 MIC) -> (Yahoo suffix, the market index the market model uses)
EXCHANGES = {
    "XNYS": ("", "SPY"), "XNAS": ("", "SPY"), "XOSL": (".OL", "OBX.OL"), "XTAI": (".TW", "^TWII"),
    "ROCO": (".TWO", "^TWII"), "XKRX": (".KS", "^KS11"), "XTKS": (".T", "^N225"),
    "XHKG": (".HK", "^HSI"), "XSHG": (".SS", "000001.SS"), "XMEX": (".MX", "^MXX"),
    "XLON": (".L", "^FTSE"), "XASX": (".AX", "^AXJO"), "XTSE": (".TO", "^GSPTSE"), "XSWX": (".SW", "^SSMI"),
    "XETR": (".DE", "^GDAXI"), "XAMS": (".AS", "^AEX"), "XSES": (".SI", "^STI"), "XTAE": (".TA", "TA35.TA"),
    "XJSE": (".JO", "^J203.JO"), "XPAR": (".PA", "^FCHI"),
}
# Quotes in a currency's minor unit (pence, agorot, cents). Returns are the same either way.
MINOR_UNITS = {"GBp": "GBP", "ILA": "ILS", "ZAc": "ZAR", "USX": "USD"}


def write_csv(path, points, header="date,value"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(header + "\n" + "".join("{},{}\n".format(d, v) for d, v in points))
    print("wrote", os.path.relpath(path, ROOT), "({} rows, {} to {})".format(
        len(points), points[0][0] if points else "-", points[-1][0] if points else "-"))


# ---------------------------------------------------------------- commodities

def _xlsx_sheet(blob, name):
    z = zipfile.ZipFile(io.BytesIO(blob))
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    tag = "{%s}t" % ns["m"]
    strings = ["".join(t.text or "" for t in si.iter(tag))
               for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns)]
    sheets = [s.get("name") for s in ET.fromstring(z.read("xl/workbook.xml")).find("m:sheets", ns)]
    sheet = ET.fromstring(z.read("xl/worksheets/sheet{}.xml".format(sheets.index(name) + 1)))
    rows = []
    for r in sheet.find("m:sheetData", ns):
        row = {}
        for c in r:
            v = c.find("m:v", ns)
            if v is not None:
                col = re.match(r"[A-Z]+", c.get("r")).group()
                row[col] = strings[int(v.text)] if c.get("t") == "s" else v.text
        rows.append(row)
    return rows


def worldbank():
    page = get_text(WB_PAGE, ttl=DAY)
    links = sorted(set(re.findall(r"https?://[^\"']+CMO-Historical-Data-Monthly\.xlsx", page)))
    if len(links) != 1:
        raise SystemExit("expected one monthly workbook link on {}, found {}".format(WB_PAGE, links))
    url = links[0]
    rows = _xlsx_sheet(get(url, ttl=DAY), "Monthly Prices")
    header = next(r for r in rows if any((v or "").strip() == "Natural gas, US" for v in r.values()))
    col = {v.strip().rstrip("*").strip(): k for k, v in header.items()}   # "Potassium chloride **"
    out = {}
    for sid, (name, *_rest) in SERIES.items():
        if not sid.startswith("wb-"):
            continue
        k = col.get(name)
        if not k:
            raise SystemExit("column '{}' not in the workbook; check SERIES".format(name))
        pts = []
        for r in rows:
            m = re.fullmatch(r"(\d{4})M(\d\d)", (r.get("A") or "").strip())
            v = r.get(k)
            if m and v and re.fullmatch(r"-?[\d.]+(E-?\d+)?", v):
                pts.append(("{}-{}".format(*m.groups()), round(float(v), 4)))
        out[sid] = pts
    last = max(p[-1][0] for p in out.values())
    y, m = map(int, last.split("-"))
    y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    sid = "worldbank-cmo-monthly-{}".format(last)
    add_source({"id": sid, "title": "World Bank Commodity Price Data (The Pink Sheet), monthly prices to " + last,
                "url": url, "publisher": "World Bank", "published": "{}-{:02d}-02".format(y, m),
                "_comment": "published is estimated: the Pink Sheet comes out on the 2nd working day of the month after its last data month."})
    return out, sid


def bls():
    sid_code = SERIES["bls-eggs-us"][0]
    pts = []
    this_year = int(time.strftime("%Y"))
    for start in range(1980, this_year + 1, 10):
        body = json.dumps({"seriesid": [sid_code], "startyear": str(start),
                           "endyear": str(min(start + 9, this_year))}).encode()
        d = json.loads(get("https://api.bls.gov/publicAPI/v1/timeseries/data/", ttl=DAY, data=body,
                           headers={"Content-Type": "application/json"}))
        if d.get("status") != "REQUEST_SUCCEEDED":
            raise SystemExit("BLS: {} {}".format(d.get("status"), d.get("message")))
        for x in d["Results"]["series"][0]["data"]:
            if re.fullmatch(r"M(0[1-9]|1[0-2])", x["period"]) and x["value"] not in ("-", ""):
                pts.append(("{}-{}".format(x["year"], x["period"][1:]), float(x["value"])))
    pts = sorted(set(pts))
    last = pts[-1][0]
    sid = "bls-cpi-average-price-eggs-{}".format(last)
    add_source({"id": sid, "title": "BLS average price data: eggs, grade A, large, per doz., US city average ({}), to {}".format(sid_code, last),
                "url": "https://data.bls.gov/timeseries/" + sid_code, "publisher": "US Bureau of Labor Statistics",
                "published": "{}-{:02d}-15".format(*((int(last[:4]) + 1, 1) if last[5:] == "12" else (int(last[:4]), int(last[5:]) + 1))),
                "_comment": "published is estimated: average prices come out with the CPI, mid-month after the month they cover."})
    return {"bls-eggs-us": pts}, sid


def cmd_commodities(a):
    wb, wb_src = worldbank()
    eggs, bls_src = bls()
    series = dict(wb, **eggs)
    lines = ["# Generated by tools/prices.py commodities from its SERIES table. Edit that, not this.",
             "# One price series per material and region; the points are in <id>.csv. See docs/model/prices.md.", ""]
    for sid, pts in series.items():
        name, material, region, unit, basis, proxy, notes = SERIES[sid]
        write_csv(os.path.join(PRICES, sid + ".csv"), pts)
        src, lic = (bls_src, BLS_LICENCE) if sid.startswith("bls-") else (wb_src, WB_LICENCE)
        entry = {"id": sid, "name": name if not sid.startswith("bls-") else "Eggs, US retail average",
                 "material": material, "region": region, "unit": unit, "frequency": "monthly",
                 "basis": basis, "source": src, "licence": lic, "proxy": proxy, "notes": notes}
        lines.append("- " + "\n  ".join("{}: {}".format(k, json.dumps(v) if isinstance(v, str) and v else v)
                                       for k, v in entry.items() if v != ""))
    with open(os.path.join(PRICES, "series.yaml"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("wrote data/prices/series.yaml ({} series)".format(len(series)))


# ---------------------------------------------------------------- share prices

def yahoo_daily(symbol):
    now = int(time.time())
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/{}?period1=0&period2={}"
           "&interval=1d&events=div,splits").format(symbol, now - now % DAY)
    r = get_json(url, ttl=DAY)["chart"]["result"][0]
    adj = r["indicators"]["adjclose"][0]["adjclose"]
    pts = [(time.strftime("%Y-%m-%d", time.gmtime(t)), round(v, 6))
           for t, v in zip(r.get("timestamp") or [], adj) if v]
    return pts, r["meta"].get("currency")


def yahoo_symbol(ticker, exchange):
    """Yahoo writes share classes with a hyphen (Teck's TECK.B is TECK-B.TO)."""
    return ticker.replace(".", "-") + EXCHANGES[exchange][0]


def cmd_shares(a):
    sys.path.insert(0, ROOT)
    from atlas.load import load
    ds = load()
    wanted = set(a.companies)
    markets, bad = set(), 0
    for c in ds.of_kind("company"):
        if wanted and c.id not in wanted:
            continue
        for li in c.listings:
            if li.exchange not in EXCHANGES:
                print("# CHECK: {} {}: no Yahoo mapping for exchange {}".format(c.id, li.ticker, li.exchange))
                bad += 1
                continue
            suffix, index = EXCHANGES[li.exchange]
            try:
                pts, ccy = yahoo_daily(yahoo_symbol(li.ticker, li.exchange))
            except (FetchError, KeyError, TypeError) as e:
                print("# CHECK: {} {}: {}".format(c.id, li.ticker, e))
                bad += 1
                continue
            write_csv(os.path.join(LOCAL, li.exchange, li.ticker + ".csv"), pts, "date,adjclose")
            if li.currency and ccy and MINOR_UNITS.get(ccy, ccy).upper() != li.currency:
                print("# CHECK: {} {}: quoted in {}, data says {}".format(c.id, li.ticker, ccy, li.currency))
                bad += 1
            if li.valid_from and pts and pts[0][0] > li.valid_from:
                print("# CHECK: {} {}: prices start {}, listing says {}".format(c.id, li.ticker, pts[0][0], li.valid_from))
            markets.add(li.exchange)
    for mic in sorted(markets):
        pts, _ = yahoo_daily(EXCHANGES[mic][1])
        write_csv(os.path.join(LOCAL, mic, "_market.csv"), pts, "date,adjclose")
    return 2 if bad else 0


# Daily front-month futures, by the material they price. Continuous front-month series
# jump at each roll, which adds noise to single days but not a direction. Exchange
# data, so local only, like share prices. `region` says where the price applies.
# Cocoa is missing: Yahoo's CC=F returns one row and only single contracts (about 18
# months each) have history, so there's no continuous series to build.
FUTURES = {
    "copper": ("HG=F", "world", "COMEX copper"),
    "aluminium": ("ALI=F", "world", "COMEX aluminium"),
    "coffee-beans": ("KC=F", "world", "ICE arabica coffee"),
    "natural-gas": ("NG=F", "US", "NYMEX Henry Hub natural gas"),
    "wheat": ("ZW=F", "world", "CBOT wheat"),
    "maize": ("ZC=F", "world", "CBOT corn"),
    "soybeans": ("ZS=F", "world", "CBOT soybeans"),
    "soybean-meal": ("ZM=F", "world", "CBOT soybean meal"),
}


def yahoo_daily_close(symbol):
    """Daily closes (not adjusted: futures have no dividends). Falls back to range=max,
    which some symbols (cocoa) need."""
    now = int(time.time())
    for q in ("period1=0&period2={}".format(now - now % DAY), "range=max"):
        r = get_json("https://query1.finance.yahoo.com/v8/finance/chart/{}?{}&interval=1d".format(symbol, q),
                     ttl=DAY)["chart"]["result"][0]
        ts = r.get("timestamp") or []
        if ts:
            closes = r["indicators"]["quote"][0]["close"]
            return [(time.strftime("%Y-%m-%d", time.gmtime(t)), round(v, 6)) for t, v in zip(ts, closes) if v]
    return []


def cmd_futures(a):
    bad = 0
    for material, (symbol, _region, name) in FUTURES.items():
        try:
            pts = yahoo_daily_close(symbol)
        except (FetchError, KeyError, TypeError) as e:
            print("# CHECK: {} {}: {}".format(material, symbol, e))
            bad += 1
            continue
        if len(pts) < 100:
            print("# CHECK: {} {}: only {} rows, not written".format(material, symbol, len(pts)))
            bad += 1
            continue
        write_csv(os.path.join(LOCAL, "futures", material + ".csv"), pts, "date,close")
    return 2 if bad else 0


# How far back Yahoo serves each bar size, in days, and the most it gives per request.
INTRADAY = [("1m", 29, 7), ("5m", 59, 59), ("1h", 729, 729)]


def yahoo_bars(symbol, interval, start, end):
    """Bars between two Unix times, in chunks the API accepts. (UTC timestamp, close)."""
    span = dict((i, c) for i, _, c in INTRADAY)[interval] * DAY
    out, t = [], start
    while t < end:
        u = ("https://query1.finance.yahoo.com/v8/finance/chart/{}?period1={}&period2={}&interval={}"
             .format(symbol, int(t), int(min(end, t + span)), interval))
        r = get_json(u, ttl=None)["chart"]["result"][0]   # bars for a past window don't change
        closes = r["indicators"]["quote"][0]["close"]
        out += [(time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(ts)), round(v, 6))
                for ts, v in zip(r.get("timestamp") or [], closes) if v]
        t += span
    return sorted(set(out))


def cmd_intraday(a):
    """For every event recent enough that Yahoo still has intraday bars, record the
    finest bars available for the companies the impact model links to it, plus their
    markets, from 5 days before to 20 after (or now). Recorded once, kept: 1-minute
    bars vanish after about 30 days."""
    import datetime as dt
    sys.path.insert(0, ROOT)
    from atlas.backtest import predict_event, primary_listing
    from atlas.events import load_events
    from atlas.graph import Atlas
    from atlas.impact import impact
    from atlas.load import load
    from atlas.trade import load_trade
    ds = load()
    events, _ = load_events(ds, drafts=a.drafts)
    trade, _ = load_trade(ds)
    now = time.time()
    done = 0
    for ev in sorted(events.values(), key=lambda e: e.start):
        t0 = dt.datetime.strptime(ev.start, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()
        age = (now - t0) / DAY
        res = next(((i, back) for i, back, _ in INTRADAY if age + 5 <= back), None)
        if not res:
            continue
        interval = res[0]
        atlas = Atlas(ds, as_of=ev.start)
        preds = predict_event(atlas, impact(ev, atlas, 3, trade))
        if not preds:
            print("{}: nothing in the atlas exposed, skipped".format(ev.id))
            continue
        start, end = t0 - 7 * DAY, min(now, t0 + 30 * DAY)
        mics = set()
        for p in preds:
            li = primary_listing(ds, p.company)
            if li.exchange not in EXCHANGES:
                continue
            bars = yahoo_bars(yahoo_symbol(li.ticker, li.exchange), interval, start, end)
            write_csv(os.path.join(LOCAL, "intraday", ev.id, interval, li.exchange, li.ticker + ".csv"), bars, "time,close")
            mics.add(li.exchange)
        for mic in sorted(mics):
            bars = yahoo_bars(EXCHANGES[mic][1], interval, start, end)
            write_csv(os.path.join(LOCAL, "intraday", ev.id, interval, mic, "_market.csv"), bars, "time,close")
        done += 1
    if not done:
        print("No event is recent enough for intraday bars (Yahoo keeps 1h bars for about 730 days). "
              "Run this soon after a new event lands, ideally within a week for 1-minute bars.")
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("commodities")
    s = sub.add_parser("shares")
    s.add_argument("companies", nargs="*", help="company ids (default: every listed company)")
    i = sub.add_parser("intraday")
    i.add_argument("--drafts", action="store_true", help="also unreviewed drafts from ingestion")
    sub.add_parser("futures")
    a = p.parse_args()
    return {"commodities": cmd_commodities, "shares": cmd_shares, "intraday": cmd_intraday,
            "futures": cmd_futures}[a.cmd](a) or 0


if __name__ == "__main__":
    sys.exit(main())
