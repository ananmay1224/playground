"""Backtests against market prices: does the graph say which way a company's shares
move when a price it depends on moves? See docs/model/backtests.md.

Two steps, kept apart so the test can't be tuned to its answer:

1. `predict_links` reads only the graph (sites, recipes, places) and writes down, for
   every listed company and price series, the sign the company's shares should load
   on that price: + for what it sells, - for what it buys, 0 for no link. It never
   sees a price.
2. `test_links` measures each loading from monthly returns and grades it against the
   prediction. Pairs with no predicted link are placebos: they show how often noise
   alone looks significant.

Plain code, no fitted parameters beyond the regression itself, and no model calls.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Tuple

from .graph import Atlas
from .load import Dataset, _site_place
from .model import Site
from .prices import PriceSeries, futures_prices, market_prices, month_end, region_covers, share_prices

# Bump when the prediction rule changes, so results from different rules aren't mixed.
LINK_RULE = "links-v2"   # v2: a material with no price series sells at its output's price (miners and copper)
LINK_ROLES = ("sells", "buys", "mixed")
LINK_VERDICTS = ("confirmed", "contradicted", "unclear", "quiet", "spurious", "too_short")
MAX_DEPTH = 2          # buys: an input (1) or an input's input (2), never further
START = "2005-01"      # first month tested, fixed before looking at results
MIN_MONTHS = 36
T_CUTOFF = 2.0
HAC_LAGS = 3           # Newey-West lags for monthly returns


@dataclass
class LinkPrediction:
    company: str
    series: str
    sign: int                      # +1, -1, or 0 (no link or mixed)
    role: str = ""                 # one of LINK_ROLES, empty when there's no link
    depth: Optional[int] = None    # 0 sells; 1 an input; 2 an input's input
    via: List[str] = field(default_factory=list)    # materials from the priced one to what the company makes
    sites: List[str] = field(default_factory=list)  # the company's sites the price applies to


@dataclass
class LinkResult:
    prediction: LinkPrediction
    listing: str                   # MIC:ticker
    verdict: str                   # one of LINK_VERDICTS
    loading: Optional[float] = None   # log-return response to a 1 log-unit price move
    se: Optional[float] = None
    t: Optional[float] = None
    n: int = 0
    r2_market: Optional[float] = None
    r2: Optional[float] = None
    start: str = ""
    end: str = ""
    lags: List[Dict] = field(default_factory=list)   # timing: see lag_profile


# ---------------------------------------------------------------- predictions

def listed_owner(ds: Dataset, company: str) -> Optional[str]:
    """The company itself if it's listed, else its nearest listed parent."""
    seen = set()
    while company and company not in seen:
        seen.add(company)
        c = ds.nodes.get(company)
        if getattr(c, "kind", None) != "company":
            return None
        if c.listings:
            return company
        company = c.parent_company
    return None


def _inputs_by_depth(atlas: Atlas, material: str) -> Dict[str, Tuple[int, List[str]]]:
    """Inputs up to MAX_DEPTH: material id -> (depth, path from it to `material`)."""
    out, frontier = {}, [(material, [material])]
    for depth in range(1, MAX_DEPTH + 1):
        nxt = []
        for m, path in frontier:
            for i in atlas.inputs(m):
                if getattr(atlas.ds.nodes.get(i), "utility", False) or i in out or i == material:
                    continue
                out[i] = (depth, [i] + path)
                nxt.append((i, [i] + path))
        frontier = nxt
    return out


def predict_links(ds: Dataset, atlas: Atlas, series: Dict[str, PriceSeries]) -> List[LinkPrediction]:
    """For every listed company and every series, the predicted sign. Reads the graph
    only. A company that both sells and buys the priced material gets 0 ('mixed')."""
    found: Dict[Tuple[str, str], Dict] = {}
    for nid in atlas.g.nodes:
        s = ds.nodes[nid]
        if s.kind != "site":
            continue
        owner = listed_owner(ds, atlas.company_of(s.id))
        if not owner:
            continue
        country = _site_place(ds, s)
        ups = _inputs_by_depth(atlas, s.material)
        # What it sells at: its own price, or, when nothing prices it, its output's
        # (a mine's copper concentrate sells at a discount to the copper price).
        own = {s.material} if any(p.material == s.material for p in series.values()) else \
            {e.dst for e in atlas.edges("input_of", src=s.material)}
        for p in series.values():
            if not region_covers(ds, p.region, country):
                continue
            if p.material == s.material or (p.material in own and p.material not in ups):
                role, depth, via = "sells", 0, [s.material] if p.material == s.material else [s.material, p.material]
            elif p.material in ups:
                role, (depth, via) = "buys", ups[p.material]
            else:
                continue
            f = found.setdefault((owner, p.id), {"roles": set(), "depth": depth, "via": via, "sites": []})
            f["roles"].add(role)
            if depth < f["depth"]:
                f["depth"], f["via"] = depth, via
            f["sites"].append(s.id)
    out = []
    listed = sorted(c.id for c in ds.of_kind("company") if c.listings)
    for cid in listed:
        for sid in sorted(series):
            f = found.get((cid, sid))
            if not f:
                out.append(LinkPrediction(cid, sid, 0))
                continue
            role = "mixed" if len(f["roles"]) > 1 else next(iter(f["roles"]))
            sign = {"sells": 1, "buys": -1, "mixed": 0}[role]
            out.append(LinkPrediction(cid, sid, sign, role, f["depth"], f["via"], sorted(f["sites"])))
    return out


# ---------------------------------------------------------------- statistics

def _solve(A, b):
    n = len(b)
    M = [list(map(float, row)) + [float(b[i])] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-12:
            raise ValueError("singular")
        M[c], M[p] = M[p], M[c]
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]


def ols_hac(y: List[float], X: List[List[float]], lags: int = HAC_LAGS):
    """OLS with Newey-West standard errors. Returns (beta, covariance, r2)."""
    n, k = len(y), len(X[0])
    XtX = [[sum(X[i][a] * X[i][b] for i in range(n)) for b in range(k)] for a in range(k)]
    beta = _solve(XtX, [sum(X[i][a] * y[i] for i in range(n)) for a in range(k)])
    e = [y[i] - sum(beta[a] * X[i][a] for a in range(k)) for i in range(n)]
    S = [[sum(e[i] ** 2 * X[i][a] * X[i][b] for i in range(n)) for b in range(k)] for a in range(k)]
    for L in range(1, lags + 1):
        w = 1 - L / (lags + 1)
        for a in range(k):
            for b in range(k):
                g = sum(e[i] * e[i - L] * X[i][a] * X[i - L][b] for i in range(L, n))
                g2 = sum(e[i] * e[i - L] * X[i - L][a] * X[i][b] for i in range(L, n))
                S[a][b] += w * (g + g2)
    inv = [_solve(XtX, [1.0 if j == c else 0.0 for j in range(k)]) for c in range(k)]   # columns of XtX^-1
    inv = [[inv[c][r] for c in range(k)] for r in range(k)]
    tmp = [[sum(inv[a][m] * S[m][b] for m in range(k)) for b in range(k)] for a in range(k)]
    cov = [[sum(tmp[a][m] * inv[m][b] for m in range(k)) for b in range(k)] for a in range(k)]
    ybar = sum(y) / n
    sst = sum((v - ybar) ** 2 for v in y)
    r2 = 1 - sum(v * v for v in e) / sst if sst else 0.0
    return beta, cov, r2


def log_changes(m: Dict[str, float]) -> Dict[str, float]:
    """Month -> log change from the month before. Gaps in the months break the chain."""
    ks = sorted(m)
    return {k: math.log(m[k] / m[p]) for p, k in zip(ks, ks[1:])
            if _next_month(p) == k and m[p] > 0 and m[k] > 0}


def _shift_month(k: str, n: int) -> str:
    y, mo = int(k[:4]), int(k[5:7]) + n
    y += (mo - 1) // 12
    return "{:04d}-{:02d}".format(y, (mo - 1) % 12 + 1)


LAG_MONTHS = range(-3, 4)   # price change this many months after the share month


def lag_profile(stock: Dict[str, float], market: Dict[str, float], price: Dict[str, float],
                start: str = START) -> List[Dict]:
    """When do the shares move relative to the price? One regression of the monthly
    share return on the market and on the price change at every offset in LAG_MONTHS
    at once. A positive `lag` means the price moved that many months *after* the
    shares (the market moved first). Shows timing only; the verdict stays with the
    pre-registered loading in link_regression."""
    rs, rm, rp = log_changes(stock), log_changes(market), log_changes(price)
    rows = [(rs[k], rm[k], [rp[_shift_month(k, j)] for j in LAG_MONTHS]) for k in sorted(rs)
            if k >= start and k in rm and all(_shift_month(k, j) in rp for j in LAG_MONTHS)]
    if len(rows) < MIN_MONTHS:
        return []
    beta, cov, _ = ols_hac([r[0] for r in rows], [[1.0, r[1]] + r[2] for r in rows])
    out = []
    for i, j in enumerate(LAG_MONTHS):
        se = math.sqrt(cov[2 + i][2 + i]) if cov[2 + i][2 + i] > 0 else float("nan")
        out.append({"lag": j, "coef": round(beta[2 + i], 4), "se": round(se, 4), "t": round(beta[2 + i] / se, 2)})
    return out


def _next_month(k: str) -> str:
    y, mo = int(k[:4]), int(k[5:7])
    return "{:04d}-{:02d}".format(y + mo // 12, mo % 12 + 1)


def link_regression(stock: Dict[str, float], market: Dict[str, float], price: Dict[str, float],
                    start: str = START, end: Optional[str] = None):
    """Regress the stock's monthly log return on the market's and on the price's log
    change in the same month and the next. The loading is the sum of the two price
    coefficients: a monthly-average price straddles the month-end close, so half its
    move shows up a month later (see docs/model/backtests.md). Returns None if there
    are fewer than MIN_MONTHS months."""
    rs, rm, rp = log_changes(stock), log_changes(market), log_changes(price)
    rows = [(k, rs[k], rm[k], rp[k], rp[_next_month(k)]) for k in sorted(rs)
            if k >= start and (end is None or k <= end) and k in rm and k in rp and _next_month(k) in rp]
    if len(rows) < MIN_MONTHS:
        return None
    y = [r[1] for r in rows]
    _, _, r2m = ols_hac(y, [[1.0, r[2]] for r in rows])
    beta, cov, r2 = ols_hac(y, [[1.0, r[2], r[3], r[4]] for r in rows])
    loading = beta[2] + beta[3]
    var = cov[2][2] + cov[3][3] + 2 * cov[2][3]
    se = math.sqrt(var) if var > 0 else float("nan")
    return {"loading": loading, "se": se, "t": loading / se if se else float("nan"), "n": len(rows),
            "r2_market": r2m, "r2": r2, "start": rows[0][0], "end": rows[-1][0]}


def verdict(sign: int, t: float) -> str:
    if sign == 0:
        return "spurious" if abs(t) >= T_CUTOFF else "quiet"
    if abs(t) < T_CUTOFF:
        return "unclear"
    return "confirmed" if (t > 0) == (sign > 0) else "contradicted"


def primary_listing(ds: Dataset, company: str):
    c = ds.nodes[company]
    return next((li for li in c.listings if li.primary), c.listings[0] if c.listings else None)


def test_links(ds: Dataset, predictions: List[LinkPrediction], series: Dict[str, PriceSeries],
               start: str = START) -> Tuple[List[LinkResult], List[str]]:
    """Measure every predicted pair. Returns results and the listings with no local
    prices (run tools/prices.py shares)."""
    out, missing = [], []
    stock_cache, market_cache = {}, {}
    for p in predictions:
        li = primary_listing(ds, p.company)
        key = "{}:{}".format(li.exchange, li.ticker)
        if key not in stock_cache:
            pts = share_prices(li.exchange, li.ticker)
            stock_cache[key] = month_end(pts) if pts else None
            if pts is None:
                missing.append(key)
        if li.exchange not in market_cache:
            pts = market_prices(li.exchange)
            market_cache[li.exchange] = month_end(pts) if pts else None
        stock, market = stock_cache[key], market_cache[li.exchange]
        if not stock or not market:
            continue
        # Months before the listing, or after it ended, aren't this company's shares.
        stock = {k: v for k, v in stock.items()
                 if (not li.valid_from or k > li.valid_from[:7]) and (not li.valid_to or k <= li.valid_to[:7])}
        r = link_regression(stock, market, month_end(series[p.series].points), start)
        if r is None:
            out.append(LinkResult(p, key, "too_short"))
            continue
        res = LinkResult(p, key, verdict(p.sign, r["t"]), **{k: (round(v, 4) if isinstance(v, float) else v)
                                                              for k, v in r.items()})
        if p.sign:
            res.lags = lag_profile(stock, market, month_end(series[p.series].points), start)
        out.append(res)
    return out, sorted(set(missing))


def _binom_two_sided(k: int, n: int) -> float:
    """P-value of k or a more extreme count of n fair coin flips. Normal approximation
    above 1000 calls, where exact sums of big integers get slow."""
    if n == 0:
        return 1.0
    d = abs(k - n / 2)
    if n > 1000:
        z = (d - 0.5) / math.sqrt(n / 4)
        return min(1.0, math.erfc(z / math.sqrt(2)))
    return min(1.0, sum(math.comb(n, i) for i in range(n + 1) if abs(i - n / 2) >= d) / 2 ** n)


def score(results: List[LinkResult]) -> Dict:
    """How the graph's signs did, against a naive rule and against the placebos.

    - `agree`: predicted pairs whose loading has the predicted sign, at any size.
    - `naive_agree`: the same pairs, if every loading were predicted positive (shares
      and commodities both rise with the economy). The graph has to beat this.
    - `spurious_rate`: share of placebo pairs with |t| >= 2. About 5% means the t
      statistics are honest; much more means they overstate certainty.
    """
    pred = [r for r in results if r.prediction.sign != 0 and r.loading is not None]
    plac = [r for r in results if r.prediction.sign == 0 and r.loading is not None]
    agree = sum((r.loading > 0) == (r.prediction.sign > 0) for r in pred)
    naive = sum(r.loading > 0 for r in pred)
    count = lambda rs, v: sum(r.verdict == v for r in rs)
    return {
        "rule": LINK_RULE, "start": START, "t_cutoff": T_CUTOFF,
        "predicted": len(pred), "confirmed": count(pred, "confirmed"),
        "contradicted": count(pred, "contradicted"), "unclear": count(pred, "unclear"),
        "agree": agree, "agree_p": round(_binom_two_sided(agree, len(pred)), 4),
        "naive_agree": naive,
        "placebos": len(plac), "spurious": count(plac, "spurious"),
        "spurious_rate": round(count(plac, "spurious") / len(plac), 3) if plac else None,
        "too_short": sum(r.verdict == "too_short" for r in results),
    }


def to_json(results: List[LinkResult]) -> List[Dict]:
    out = []
    for r in results:
        d = asdict(r)
        d.update(d.pop("prediction"))
        out.append(d)
    return out


def tag_chains(atlas: Atlas, rows: List[Dict]) -> None:
    """Add `chains` to each row of to_json: the materials whose supply chain includes
    something the company makes, so the page can filter by chain."""
    makes = {}
    for nid in atlas.g.nodes:
        s = atlas.ds.nodes[nid]
        if s.kind == "site":
            owner = listed_owner(atlas.ds, atlas.company_of(s.id))
            if owner:
                makes.setdefault(owner, set()).add(s.material)
    chain = {m.id: set(atlas.upstream(m.id)) | {m.id} for m in atlas.ds.of_kind("material") if m.id in atlas.g}
    for r in rows:
        mine = makes.get(r["company"], set())
        r["chains"] = sorted(root for root, ms in chain.items() if ms & mine)


CHART_FROM = "2000-01"   # commodity history sent to the page; tests start at START


def company_profiles(atlas: Atlas, companies) -> Dict[str, Dict]:
    """What each listed company makes and where, for the page's company cards."""
    out = {c: {"makes": set(), "countries": set(), "plants": 0} for c in companies}
    for nid in atlas.g.nodes:
        s = atlas.ds.nodes[nid]
        if not isinstance(s, Site):
            continue
        owner = listed_owner(atlas.ds, atlas.company_of(s.id))
        if owner in out:
            out[owner]["makes"].add(s.material)
            country = _site_place(atlas.ds, s)
            if country:
                out[owner]["countries"].add(country)
            out[owner]["plants"] += 1 if s.facility else 0
    return {c: {"makes": sorted(v["makes"]), "countries": sorted(v["countries"]), "plants": v["plants"],
                "listing": "{}:{}".format(primary_listing(atlas.ds, c).exchange, primary_listing(atlas.ds, c).ticker)}
            for c, v in out.items()}


def page_payload(ds: Dataset, atlas: Atlas, series: Dict[str, PriceSeries], results: List[LinkResult],
                 summary: Dict) -> Dict:
    """Everything backtest.html and scenario.html draw: results, company profiles, the
    commodity series (with their points, which we may republish) and the scenario
    exposures. Never a share price."""
    import time
    from . import scenarios
    rows = to_json(results)
    tag_chains(atlas, rows)
    events = event_payload(ds, _events(ds))
    return {
        "generated": time.strftime("%Y-%m-%d"),
        "links": {
            "summary": summary, "results": rows,
            "companies": company_profiles(atlas, sorted({r["company"] for r in rows})),
            "forecast": forecast_links(ds, [r.prediction for r in results], series),
            "partners": partner_forecasts(ds, atlas),
            "series": {k: {"name": v.name, "material": v.material, "region": v.region, "unit": v.unit,
                           "basis": v.basis, "proxy": v.proxy, "notes": v.notes, "source": v.source,
                           "licence": v.licence,
                           "points": [[d, x] for d, x in v.points if d >= CHART_FROM]}
                       for k, v in series.items()},
        },
        "events": events,
        "drift": drift_test(ds, events, atlas),
        "scenarios": scenarios.payload(ds, results),
    }


def _events(ds: Dataset):
    from .events import load_events
    events, _ = load_events(ds)
    return events


# ---------------------------------------------------------------- forecasts
# The link test asks whether shares move *with* a price. This asks the trading
# question: from the price change published by the end of month t, call the sign of
# the company's share move beyond its market in month t+1. The market beta comes from
# the FORECAST_BETA_MONTHS before t only, so nothing later leaks in.

FORECAST_RULE = "forecast-v1"
FORECAST_BETA_MONTHS = 60
FORECAST_BIG_MOVE = 0.10      # also scored only after price moves larger than this (log change)


def forecast_link(stock: Dict[str, float], market: Dict[str, float], price: Dict[str, float], sign: int,
                  start: str = START) -> Dict:
    """Hits and calls for one predicted pair: every month, call next month's abnormal
    share move as `sign` times the direction of this month's price change."""
    rs, rm, rp = log_changes(stock), log_changes(market), log_changes(price)
    ks = [k for k in sorted(rs) if k in rm]
    out = {"hits": 0, "calls": 0, "big_hits": 0, "big_calls": 0, "up": 0}
    for i, k in enumerate(ks):
        nxt = _next_month(k)
        if k < start or i < FORECAST_BETA_MONTHS or nxt not in rs or nxt not in rm or not rp.get(k):
            continue
        past = ks[i - FORECAST_BETA_MONTHS:i]
        beta, _, _ = ols_hac([rs[d] for d in past], [[1.0, rm[d]] for d in past], lags=0)
        ab = rs[nxt] - beta[0] - beta[1] * rm[nxt]
        if ab == 0:
            continue
        ok = (ab > 0) == (sign * rp[k] > 0)
        out["calls"] += 1
        out["hits"] += ok
        out["up"] += ab > 0
        if abs(rp[k]) > FORECAST_BIG_MOVE:
            out["big_calls"] += 1
            out["big_hits"] += ok
    return out


def forecast_links(ds: Dataset, predictions: List[LinkPrediction], series: Dict[str, PriceSeries]) -> Dict:
    """forecast_link for every pair with a predicted sign, and the totals."""
    pairs, tot = [], {"hits": 0, "calls": 0, "big_hits": 0, "big_calls": 0, "up": 0}
    for p in predictions:
        if not p.sign:
            continue
        li = primary_listing(ds, p.company)
        sp, mp = share_prices(li.exchange, li.ticker), market_prices(li.exchange)
        if not sp or not mp:
            continue
        stock = {k: v for k, v in month_end(sp).items() if not li.valid_from or k > li.valid_from[:7]}
        f = forecast_link(stock, month_end(mp), month_end(series[p.series].points), p.sign)
        if f["calls"]:
            pairs.append(dict(f, company=p.company, series=p.series))
            for k in tot:
                tot[k] += f[k]
    rate = lambda h, n: round(h / n, 4) if n else None
    return {"rule": FORECAST_RULE, "beta_months": FORECAST_BETA_MONTHS, "big_move": FORECAST_BIG_MOVE,
            "hit_rate": rate(tot["hits"], tot["calls"]), "p": round(_binom_two_sided(tot["hits"], tot["calls"]), 4),
            "big_hit_rate": rate(tot["big_hits"], tot["big_calls"]),
            "always_up_rate": rate(tot["up"], tot["calls"]), **tot, "pairs": pairs}


# ---------------------------------------------------------------- supplier and customer
# The one documented source of a forecasting edge from supply links (Cohen and
# Frazzini 2008): investors are slow to pass news along a supply link, so a customer's
# share move this month predicts its supplier's next month. Registered sign: +. The
# other direction is measured with no predicted sign (a supplier's gain can be a
# customer's cost). Every unlinked ordered pair of listed companies is a placebo.

PARTNER_RULE = "partners-v1"
PARTNER_DIRECTIONS = ("customer_to_supplier", "supplier_to_customer")


def abnormal_monthly(stock: Dict[str, float], market: Dict[str, float], start: str = START) -> Dict[str, float]:
    """Month -> share return beyond the market, with the market beta fitted on the
    FORECAST_BETA_MONTHS before each month only."""
    rs, rm = log_changes(stock), log_changes(market)
    ks = [k for k in sorted(rs) if k in rm]
    out = {}
    for i, k in enumerate(ks):
        if k < start or i < FORECAST_BETA_MONTHS:
            continue
        past = ks[i - FORECAST_BETA_MONTHS:i]
        beta, _, _ = ols_hac([rs[d] for d in past], [[1.0, rm[d]] for d in past], lags=0)
        out[k] = rs[k] - beta[0] - beta[1] * rm[k]
    return out


def lead_test(lead: Dict[str, float], follow: Dict[str, float], sign: int) -> Optional[Dict]:
    """Does `lead`'s abnormal return in month t predict `follow`'s in t+1?"""
    rows = [(follow[_next_month(k)], v) for k, v in sorted(lead.items()) if _next_month(k) in follow and v]
    if len(rows) < MIN_MONTHS:
        return None
    beta, cov, _ = ols_hac([r[0] for r in rows], [[1.0, r[1]] for r in rows])
    se = math.sqrt(cov[1][1]) if cov[1][1] > 0 else float("nan")
    hits = sum((r[0] > 0) == (r[1] > 0) for r in rows if r[0])
    calls = sum(1 for r in rows if r[0])
    return {"coef": round(beta[1], 4), "se": round(se, 4), "t": round(beta[1] / se, 2), "n": len(rows),
            "hits": hits if sign else None, "calls": calls if sign else None,
            "verdict": verdict(sign, beta[1] / se)}


def partner_forecasts(ds: Dataset, atlas: Atlas) -> Dict:
    """partners-v1 for every supplies link between two listed companies, plus placebos."""
    abn = {}
    for c in ds.of_kind("company"):
        if not c.listings:
            continue
        li = primary_listing(ds, c.id)
        sp, mp = share_prices(li.exchange, li.ticker), market_prices(li.exchange)
        if sp and mp:
            stock = {k: v for k, v in month_end(sp).items() if not li.valid_from or k > li.valid_from[:7]}
            abn[c.id] = abnormal_monthly(stock, month_end(mp))
    links = set()
    for e in atlas.edges("supplies"):
        s, b = listed_owner(ds, atlas.company_of(e.src)), listed_owner(ds, atlas.company_of(e.dst))
        if s and b and s != b:
            links.add((s, b, e.material))
    pairs, linked = [], set()
    for s, b, mat in sorted(links):
        linked |= {(s, b), (b, s)}
        if s not in abn or b not in abn:
            continue
        for direction, lead, follow, sign in (("customer_to_supplier", b, s, 1), ("supplier_to_customer", s, b, 0)):
            r = lead_test(abn[lead], abn[follow], sign)
            if r:
                pairs.append(dict(r, supplier=s, customer=b, material=mat, direction=direction, sign=sign))
    placebo = [lead_test(abn[a], abn[b], 0) for a in sorted(abn) for b in sorted(abn) if a != b and (a, b) not in linked]
    placebo = [p for p in placebo if p]
    reg = [p for p in pairs if p["sign"]]
    hits, calls = sum(p["hits"] for p in reg), sum(p["calls"] for p in reg)
    return {"rule": PARTNER_RULE, "pairs": pairs, "hits": hits, "calls": calls,
            "hit_rate": round(hits / calls, 4) if calls else None,
            "p": round(_binom_two_sided(hits, calls), 4) if calls else None,
            "placebos": len(placebo), "spurious": sum(abs(p["t"]) >= T_CUTOFF for p in placebo),
            "spurious_rate": round(sum(abs(p["t"]) >= T_CUTOFF for p in placebo) / len(placebo), 3) if placebo else None}


# ---------------------------------------------------------------- event studies
# Daily share moves around a dated shock, for the companies the impact model says it
# touches. Predictions come from impact() run on the graph as known on the event's
# start date, so the backtest sees nothing published later.

EVENT_RULE = "events-v1"
EVENT_ROLES = ("hit", "competitor", "buyer")
EVENT_WINDOW = (-5, 20)        # trading days around day 0, the first trading day on or after the start
ESTIMATION = (-250, -30)       # trading days used to fit the market model
EVENT_TEST_DAYS = 5            # the verdict uses the move over days 0..5


@dataclass
class EventPrediction:
    company: str
    role: str                      # one of EVENT_ROLES
    sign: int                      # hit -1, competitor +1, buyer -1
    materials: List[str] = field(default_factory=list)


@dataclass
class EventResult:
    prediction: EventPrediction
    listing: str
    verdict: str                   # one of LINK_VERDICTS
    day0: str = ""
    path: List[List] = field(default_factory=list)   # [trading day offset, cumulative abnormal return]
    car_0_1: Optional[float] = None
    car_2_20: Optional[float] = None  # the drift after day 1: what a trade at day 1's close would catch
    car_0_5: Optional[float] = None
    car_0_20: Optional[float] = None
    t: Optional[float] = None      # car_0_5 over its standard error from the estimation window
    peak_day: Optional[int] = None  # day in 0..5 with the largest single-day abnormal move
    peak: Optional[float] = None
    fut_0_1: Optional[float] = None   # the material's futures move over days 0-1, when there's a future
    drift_sign: Optional[int] = None  # drift-v1's call for days 2-20


def predict_event(atlas: Atlas, result: Dict) -> List[EventPrediction]:
    """From an impact() result: the listed companies with sites hit (-), listed
    producers of the same materials that weren't hit (+, their prices go up), and
    listed makers of what uses the material as an input (-)."""
    ds, out, seen = atlas.ds, {}, set()
    for m in result["materials"]:
        mat = m["material"]
        hit = {o for o in (listed_owner(ds, atlas.company_of(c)) for c in m["companies"]) if o}
        for c in hit:
            out.setdefault((c, "hit"), set()).add(mat)
        for s in atlas.site_nodes(mat):
            o = listed_owner(ds, atlas.company_of(s.id))
            if o and o not in hit:
                out.setdefault((o, "competitor"), set()).add(mat)
        for e in atlas.edges("input_of", src=mat):
            for s in atlas.site_nodes(e.dst):
                o = listed_owner(ds, atlas.company_of(s.id))
                if o and o not in hit:
                    out.setdefault((o, "buyer"), set()).add(mat)
    preds = []
    sign = {"hit": -1, "competitor": 1, "buyer": -1}
    # A company is hit, a competitor or a buyer, in that order of precedence.
    for role in EVENT_ROLES:
        for (c, r), mats in sorted(out.items()):
            if r == role and c not in seen:
                seen.add(c)
                preds.append(EventPrediction(c, role, sign[role], sorted(mats)))
    return preds


def _daily_returns(points) -> Dict[str, float]:
    pts = [(d, v) for d, v in points if v and v > 0]
    return {k: math.log(v / pv) for (_, pv), (k, v) in zip(pts, pts[1:])}


def event_study(stock_points, market_points, day0: str, shift: int = 0):
    """Abnormal daily returns around day0 from a market model fitted on ESTIMATION.
    `shift` moves day 0 that many trading days (placebos). None without enough history."""
    rs, rm = _daily_returns(stock_points), _daily_returns(market_points)
    days = [d for d in sorted(rs) if d in rm]
    i0 = next((i for i, d in enumerate(days) if d >= day0), None)
    if i0 is not None:
        i0 += shift
    lo, hi = EVENT_WINDOW
    if i0 is None or i0 + ESTIMATION[0] < 0 or i0 + hi >= len(days):
        return None
    est = days[i0 + ESTIMATION[0]:i0 + ESTIMATION[1]]
    beta, _, _ = ols_hac([rs[d] for d in est], [[1.0, rm[d]] for d in est], lags=0)
    resid = [rs[d] - beta[0] - beta[1] * rm[d] for d in est]
    sd = math.sqrt(sum(e * e for e in resid) / (len(resid) - 2))
    ar = {j: rs[days[i0 + j]] - beta[0] - beta[1] * rm[days[i0 + j]] for j in range(lo, hi + 1)}
    # Cumulative move measured from the close before day 0, so the line passes through
    # zero at day -1: before it, how far the shares had already moved; after, the reaction.
    path = []
    for j in range(lo, hi + 1):
        v = sum(ar[i] for i in range(0, j + 1)) if j >= 0 else -sum(ar[i] for i in range(j + 1, 0))
        path.append([j, round(v, 5)])
    c = lambda n: sum(ar[j] for j in range(0, n + 1))
    peak_day = max(range(0, EVENT_TEST_DAYS + 1), key=lambda j: abs(ar[j]))
    return {"day0": days[i0], "path": path, "car_0_1": round(c(1), 5), "car_2_20": round(c(20) - c(1), 5),
            "car_0_5": round(c(EVENT_TEST_DAYS), 5),
            "car_0_20": round(c(20), 5), "t": round(c(EVENT_TEST_DAYS) / (sd * math.sqrt(EVENT_TEST_DAYS + 1)), 2),
            "peak_day": peak_day, "peak": round(ar[peak_day], 5)}


def test_event(ds: Dataset, preds: List[EventPrediction], day0: str, atlas: Optional[Atlas] = None) -> List[EventResult]:
    out = []
    for p in preds:
        li = primary_listing(ds, p.company)
        key = "{}:{}".format(li.exchange, li.ticker)
        sp, mp = share_prices(li.exchange, li.ticker), market_prices(li.exchange)
        r = event_study(sp, mp, day0) if sp and mp else None
        if r is None:
            out.append(EventResult(p, key, "too_short"))
            continue
        fut = futures_move(priced_by(atlas, p.materials) if atlas else p.materials, day0)
        out.append(EventResult(p, key, verdict(p.sign, r["t"]), **r,
                               fut_0_1=round(fut, 5) if fut is not None else None, drift_sign=drift_call(p, fut)))
    return out


# ---------------------------------------------------------------- second-order drift
# drift-v1, fixed before it was run: markets price the obvious victim on day 0; do they
# price the indirect exposure (competitors, buyers) more slowly? The trade is placed
# at the close of day 1, when the event and the first futures reaction are known, and
# held over days 2-20. Hit companies are called down. Indirect ones are called by
# role (competitor +, buyer -) times the direction the material's future moved over
# days 0-1: if the price didn't rise, there's no windfall to expect. Materials with no
# future use the role alone. Placebos: the same companies and rule on dates
# DRIFT_PLACEBO_OFFSETS trading days before each event.

DRIFT_RULE = "drift-v1"
DRIFT_PLACEBO_OFFSETS = (-120, -100, -80, -60, -40)


def priced_by(atlas: Atlas, materials: List[str]) -> List[str]:
    """The materials whose futures stand for these: each one's own, else (one step
    down the recipe) what it's made into. Mines produce copper concentrate, which has
    no future; its price moves with copper's."""
    out = []
    for m in materials:
        if futures_prices(m):
            out.append(m)
        else:
            out += [e.dst for e in atlas.edges("input_of", src=m) if futures_prices(e.dst)]
    return sorted(set(out))


def futures_move(materials: List[str], day0: str, shift: int = 0) -> Optional[float]:
    """Mean log change of the materials' futures from the close before day 0 to the
    close of day 1; None if none of them has a future. Pass priced_by() materials."""
    moves = []
    for m in materials:
        pts = futures_prices(m)
        if not pts:
            continue
        days = [d for d, _ in pts]
        i0 = next((i for i, d in enumerate(days) if d >= day0), None)
        if i0 is None:
            continue
        i0 += shift
        if i0 < 1 or i0 + 1 >= len(pts):
            continue
        moves.append(math.log(pts[i0 + 1][1] / pts[i0 - 1][1]))
    return sum(moves) / len(moves) if moves else None


def drift_call(p: EventPrediction, fut: Optional[float]) -> int:
    if p.role == "hit" or not fut:
        return p.sign
    return p.sign * (1 if fut > 0 else -1)


def _drift_summary(rows: List[Dict]) -> Dict:
    """Hit rate and the mean signed drift, averaged within each event first so a big
    event doesn't count many times; t across events."""
    rows = [r for r in rows if r.get("car_2_20") is not None and r.get("drift_sign")]
    hits = sum((r["car_2_20"] > 0) == (r["drift_sign"] > 0) for r in rows)
    by = {}
    for r in rows:
        by.setdefault(r["event"], []).append(r["drift_sign"] * r["car_2_20"])
    means = [sum(v) / len(v) for v in by.values()]
    m = sum(means) / len(means) if means else None
    sd = math.sqrt(sum((x - m) ** 2 for x in means) / (len(means) - 1)) if len(means) > 1 else None
    return {"n": len(rows), "events": len(means), "hits": hits,
            "hit_rate": round(hits / len(rows), 4) if rows else None,
            "signed_mean": round(m, 5) if m is not None else None,
            "t": round(m / (sd / math.sqrt(len(means))), 2) if sd else None}


def drift_test(ds: Dataset, payload: Dict, atlas: Optional[Atlas] = None) -> Dict:
    """drift-v1 over every event in an event_payload: indirect companies (scored),
    hit companies (shown), and placebo dates for the same companies."""
    indirect, direct, placebo = [], [], []
    for eid, e in payload.items():
        for r in e["rows"]:
            if r.get("car_2_20") is None:
                continue
            row = dict(r, event=eid)
            (direct if r["role"] == "hit" else indirect).append(row)
            li = primary_listing(ds, r["company"])
            sp, mp = share_prices(li.exchange, li.ticker), market_prices(li.exchange)
            p = EventPrediction(r["company"], r["role"], r["sign"], r["materials"])
            for off in DRIFT_PLACEBO_OFFSETS:
                if r["role"] == "hit":
                    continue
                st = event_study(sp, mp, e["start"], shift=off)
                if st:
                    placebo.append({"event": eid + "@" + str(off), "car_2_20": st["car_2_20"],
                                    "drift_sign": drift_call(p, futures_move(
                                        priced_by(atlas, r["materials"]) if atlas else r["materials"], e["start"], off))})
    timing = lambda rows: {"day_0_1": round(sum(abs(r["car_0_1"]) for r in rows) / len(rows), 5) if rows else None,
                           "day_2_20": round(sum(abs(r["car_2_20"]) for r in rows) / len(rows), 5) if rows else None}
    return {"rule": DRIFT_RULE, "indirect": _drift_summary(indirect), "direct": _drift_summary(direct),
            "placebo": _drift_summary(placebo), "timing": {"direct": timing(direct), "indirect": timing(indirect)}}


def event_payload(ds: Dataset, events) -> Dict:
    """Per event: what the model predicted on the start date, and how shares moved."""
    from .impact import impact
    from .trade import load_trade
    trade, _ = load_trade(ds)
    out = {}
    for ev in events.values():
        atlas = Atlas(ds, as_of=ev.start)
        preds = predict_event(atlas, impact(ev, atlas, 3, trade))
        rows = []
        for r in test_event(ds, preds, ev.start, atlas):
            d = asdict(r)
            d.update(d.pop("prediction"))
            rows.append(d)
        out[ev.id] = {"rule": EVENT_RULE, "start": ev.start, "window": list(EVENT_WINDOW),
                      "test_days": EVENT_TEST_DAYS, "rows": rows}
    return out
