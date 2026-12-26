"""Shared panel builder for the diagnostics. Read-only on the repo.

Builds, for every predicted (signed) pair, one row per signal month k with the
forecast-v1 signal and target plus oracle and futures variants. Also exposes
helpers (clustered SEs, Spearman) in pure Python (no numpy in the venv).
Cached to tools/.cache/research/panel.pkl (git-ignored: it holds per-company abnormal returns,
which are derived from share prices and stay local, like the prices themselves).

Run from the project folder: `.venv/bin/python tools/research/d1_oracle.py` (and d2..d6b).
See docs/research/diagnostics.md for what each script found.
"""
import math, os, pickle, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
CACHE = os.path.join(REPO, "tools", ".cache", "research")
sys.path.insert(0, REPO)
os.chdir(REPO)

from atlas.load import load
from atlas.graph import Atlas
from atlas.prices import load_series, share_prices, market_prices, month_end, futures_prices
from atlas import backtest as bt
from atlas.backtest import log_changes, _next_month, START, FORECAST_BETA_MONTHS, ols_hac

IND_ORDER = [("copper-concentrate", "copper"), ("aluminium", "aluminium"), ("alumina", "aluminium"),
             ("bauxite", "aluminium"), ("ammonia", "nitrogen"), ("potash", "potash"), ("eggs", "eggs"),
             ("bread", "bread"), ("bakers-yeast", "bread"), ("chocolate", "cocoa"), ("cocoa-products", "cocoa"),
             ("roasted-coffee", "coffee")]

# WB series -> daily futures material (proxy where the contract differs)
FUT = {"wb-copper": "copper", "wb-aluminium": "aluminium", "wb-coffee-arabica": "coffee-beans",
       "wb-coffee-robusta": "coffee-beans", "wb-natural-gas-us": "natural-gas", "wb-wheat-us-hrw": "wheat",
       "wb-maize": "maize", "wb-soybeans": "soybeans", "wb-soybean-meal": "soybean-meal"}


def industry(makes):
    for m, ind in IND_ORDER:
        if m in makes:
            return ind
    return "chips" if makes else "retail"


def context():
    ds = load()
    atlas = Atlas(ds)
    series, _ = load_series(ds)
    preds = bt.predict_links(ds, atlas, series)
    prof = bt.company_profiles(atlas, sorted({p.company for p in preds}))
    ind = {c: industry(v["makes"]) for c, v in prof.items()}
    return ds, atlas, series, preds, ind


def company_returns(ds, company):
    li = bt.primary_listing(ds, company)
    sp, mp = share_prices(li.exchange, li.ticker), market_prices(li.exchange)
    if not sp or not mp:
        return None
    stock = {k: v for k, v in month_end(sp).items() if not li.valid_from or k > li.valid_from[:7]}
    market = month_end(mp)
    rs, rm = log_changes(stock), log_changes(market)
    ks = [k for k in sorted(rs) if k in rm]
    ab, abf = {}, {}
    for i, k in enumerate(ks):
        if i < FORECAST_BETA_MONTHS:
            continue
        past = ks[i - FORECAST_BETA_MONTHS:i]
        beta, _, _ = ols_hac([rs[d] for d in past], [[1.0, rm[d]] for d in past], lags=0)
        ab[k] = rs[k] - beta[0] - beta[1] * rm[k]
        nxt = _next_month(k)
        if nxt in rs and nxt in rm:   # forecast_link's own: beta from the 60 months before k
            abf[k] = rs[nxt] - beta[0] - beta[1] * rm[nxt]
    return {"rs": rs, "rm": rm, "ks": ks, "ab": ab, "abf": abf}


def futures_monthly():
    out = {}
    for m in set(FUT.values()):
        pts = futures_prices(m)
        if pts:
            me = month_end(pts)
            avg = defaultdict(list)
            for d, v in pts:
                avg[d[:7]].append(v)
            out[m] = {"me": log_changes(me), "avg": log_changes({k: sum(v) / len(v) for k, v in avg.items()})}
    return out


def build(force=False):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, "panel.pkl")
    if os.path.exists(path) and not force:
        with open(path, "rb") as f:
            return pickle.load(f)
    ds, atlas, series, preds, ind = context()
    rp = {sid: log_changes(month_end(s.points)) for sid, s in series.items()}
    fut = futures_monthly()
    comp = {}
    for c in sorted({p.company for p in preds}):
        comp[c] = company_returns(ds, c)
    rows = []          # signed pairs, forecast-v1 rows
    for p in preds:
        cr = comp.get(p.company)
        if not cr:
            continue
        r = rp[p.series]
        ks = cr["ks"]
        for i, k in enumerate(ks):
            nxt = _next_month(k)
            # exactly forecast_link's filter
            if k < START or i < FORECAST_BETA_MONTHS or nxt not in cr["rs"] or nxt not in cr["rm"] or not r.get(k):
                continue
            ab = cr["abf"].get(k)
            if ab is None or ab == 0:
                continue
            fm = FUT.get(p.series)
            f = fut.get(fm) if fm else None
            rows.append({
                "company": p.company, "series": p.series, "sign": p.sign, "role": p.role, "depth": p.depth,
                "ind": ind[p.company], "k": k, "nxt": nxt,
                "rp_k": r[k], "rp_km1": r.get(bt._shift_month(k, -1)), "rp_n": r.get(nxt),
                "rp_n2": r.get(_next_month(nxt)),
                "ab_n": ab, "ab_k": cr["ab"].get(k),
                "fme_k": f["me"].get(k) if f else None, "fme_n": f["me"].get(nxt) if f else None,
                "favg_k": f["avg"].get(k) if f else None,
            })
    out = {"rows": rows, "rp": rp, "fut": fut, "ind": ind,
           "ab": {c: v["ab"] for c, v in comp.items() if v},
           "preds": [(p.company, p.series, p.sign, p.role) for p in preds]}
    with open(path, "wb") as f:
        pickle.dump(out, f)
    return out


# ------------------------------------------------------------------ stats helpers

def mean(x):
    return sum(x) / len(x)


def clustered_mean_se(vals, clusters):
    """SE of the mean of vals with cluster-robust (CR0, small-sample corrected) variance."""
    n = len(vals)
    m = mean(vals)
    g = defaultdict(float)
    for v, c in zip(vals, clusters):
        g[c] += v - m
    G = len(g)
    var = sum(s * s for s in g.values()) / n ** 2 * (G / (G - 1) if G > 1 else 1)
    return m, math.sqrt(var), G


def ranks(x):
    order = sorted(range(len(x)), key=lambda i: x[i])
    r = [0.0] * len(x)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and x[order[j + 1]] == x[order[i]]:
            j += 1
        for t in range(i, j + 1):
            r[order[t]] = (i + j) / 2 + 1
        i = j + 1
    return r


def corr(a, b):
    ma, mb = mean(a), mean(b)
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((x - mb) ** 2 for x in b))
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb) if sa and sb else float("nan")


def spearman(a, b):
    return corr(ranks(a), ranks(b))


def ic_by_month(rows, sigf, tgt="ab_n"):
    """Cross-sectional rank IC per month, then mean/t across months (Fama-MacBeth style)."""
    by = defaultdict(list)
    for r in rows:
        s = sigf(r)
        if s is None:
            continue
        by[r["k"]].append((s, r[tgt]))
    ics = []
    for k, v in sorted(by.items()):
        if len(v) >= 5:
            ics.append(spearman([a for a, _ in v], [b for _, b in v]))
    ics = [x for x in ics if x == x]
    m = mean(ics)
    sd = math.sqrt(sum((x - m) ** 2 for x in ics) / (len(ics) - 1))
    return m, m / (sd / math.sqrt(len(ics))), len(ics)


if __name__ == "__main__":
    P = build(force="--force" in sys.argv)
    rows = [r for r in P["rows"] if r["sign"]]
    hits = sum((r["ab_n"] > 0) == (r["sign"] * r["rp_k"] > 0) for r in rows)
    print("rows", len(rows), "hit rate", round(hits / len(rows), 4))
    ds, atlas, series, preds, ind = context()
    f = bt.forecast_links(ds, preds, series)
    print("forecast_links official:", f["calls"], f["hit_rate"], f["p"], "big", f["big_calls"], f["big_hit_rate"])
