"""Item 5: an equal-weighted commodity factor. Does controlling for it bring the
placebo rate toward 5%, and does it change the forecast result?"""
import math
from collections import defaultdict
from panel import (context, mean, clustered_mean_se, share_prices, market_prices, month_end,
                   log_changes, _next_month, START, FORECAST_BETA_MONTHS, ols_hac, corr)
from atlas import backtest as bt

ds, atlas, series, preds, IND = context()
RP = {sid: log_changes(month_end(s.points)) for sid, s in series.items()}
MAT = {sid: s.material for sid, s in series.items()}
months = sorted({k for r in RP.values() for k in r})


def factor(exclude_material=None):
    out = {}
    for k in months:
        v = [r[k] for sid, r in RP.items() if k in r and MAT[sid] != exclude_material]
        if len(v) >= 5:
            out[k] = sum(v) / len(v)
    return out


CF = factor()
CF_LOO = {m: factor(m) for m in set(MAT.values())}
print("factor months", len(CF), "; corr of factor with each series (2005+):")
for sid in sorted(RP):
    ks = [k for k in RP[sid] if k >= START and k in CF]
    print("   {:24} {:+.2f}".format(sid, corr([RP[sid][k] for k in ks], [CF[k] for k in ks])))

# ------------------------------------------------ link regression with the factor
def link_reg(stock, market, price, cf):
    rs, rm, rp = log_changes(stock), log_changes(market), price
    rows = [(k, rs[k], rm[k], rp[k], rp[_next_month(k)], (cf or {}).get(k), (cf or {}).get(_next_month(k))) for k in sorted(rs)
            if k >= START and k in rm and k in rp and _next_month(k) in rp]
    if cf is not None:
        rows = [r for r in rows if r[5] is not None and r[6] is not None]
    if len(rows) < bt.MIN_MONTHS:
        return None
    y = [r[1] for r in rows]
    X = [[1.0, r[2], r[3], r[4]] + ([r[5], r[6]] if cf is not None else []) for r in rows]
    beta, cov, _ = ols_hac(y, X)
    L = beta[2] + beta[3]
    var = cov[2][2] + cov[3][3] + 2 * cov[2][3]
    return L, L / math.sqrt(var)


stocks = {}
def stock_market(company):
    if company not in stocks:
        li = bt.primary_listing(ds, company)
        sp, mp = share_prices(li.exchange, li.ticker), market_prices(li.exchange)
        if not sp or not mp:
            stocks[company] = None
        else:
            st = {k: v for k, v in month_end(sp).items()
                  if (not li.valid_from or k > li.valid_from[:7]) and (not li.valid_to or k <= li.valid_to[:7])}
            stocks[company] = (st, month_end(mp))
    return stocks[company]


res = {"none": [], "cf": [], "cf_loo": []}
for p in preds:
    sm = stock_market(p.company)
    if not sm:
        continue
    for name, cf in (("none", None), ("cf", CF), ("cf_loo", CF_LOO[MAT[p.series]])):
        r = link_reg(sm[0], sm[1], RP[p.series], cf)
        if r:
            res[name].append((p, r[0], r[1]))

print("\n== link test: placebo rate and linked-pair results ==")
for name, rr in res.items():
    plac = [x for x in rr if x[0].sign == 0]
    pred = [x for x in rr if x[0].sign != 0]
    sp = sum(abs(t) >= 2 for _, _, t in plac)
    agree = sum((L > 0) == (p.sign > 0) for p, L, _ in pred)
    conf = sum(abs(t) >= 2 and (t > 0) == (p.sign > 0) for p, _, t in pred)
    contra = sum(abs(t) >= 2 and (t > 0) != (p.sign > 0) for p, _, t in pred)
    # placebo rate by company industry
    byind = defaultdict(lambda: [0, 0])
    for p, _, t in plac:
        byind[IND[p.company]][0] += abs(t) >= 2
        byind[IND[p.company]][1] += 1
    print("  {:7} placebos {}/{} = {:.3f} | linked: sign right {}/{}, confirmed {}, contradicted {}".format(
        name, sp, len(plac), sp / len(plac), agree, len(pred), conf, contra))
    print("          placebo rate by industry:", {k: "{}/{}".format(a, b) for k, (a, b) in sorted(byind.items())})
    # mean placebo t sign: are placebo t's positive (common cycle)?
    print("          placebo mean t {:+.2f}, share t>0 {:.2f}".format(mean([t for _, _, t in plac]), mean([float(t > 0) for _, _, t in plac])))

# ------------------------------------------------ forecast with the factor
print("\n== forecast-v1 with a commodity factor ==")
sgn = lambda x: (x > 0) - (x < 0)


def forecast_rows(p, cf_target, idio):
    sm = stock_market(p.company)
    li = bt.primary_listing(ds, p.company)
    sp = share_prices(li.exchange, li.ticker)
    stock = {k: v for k, v in month_end(sp).items() if not li.valid_from or k > li.valid_from[:7]}
    rs, rm, rp = log_changes(stock), log_changes(sm[1]), RP[p.series]
    cfl = CF_LOO[MAT[p.series]]
    ks = [k for k in sorted(rs) if k in rm]
    out = []
    for i, k in enumerate(ks):
        nxt = _next_month(k)
        if k < START or i < FORECAST_BETA_MONTHS or nxt not in rs or nxt not in rm or not rp.get(k):
            continue
        past = ks[i - FORECAST_BETA_MONTHS:i]
        if cf_target:
            past = [d for d in past if d in CF]
            if nxt not in CF or len(past) < 36:
                continue
            beta, _, _ = ols_hac([rs[d] for d in past], [[1.0, rm[d], CF[d]] for d in past], lags=0)
            ab = rs[nxt] - beta[0] - beta[1] * rm[nxt] - beta[2] * CF[nxt]
        else:
            beta, _, _ = ols_hac([rs[d] for d in past], [[1.0, rm[d]] for d in past], lags=0)
            ab = rs[nxt] - beta[0] - beta[1] * rm[nxt]
        if ab == 0:
            continue
        sig = rp[k]
        if idio:
            # series' own move beyond the (leave-own-material-out) factor, beta from 60 past months
            pk = [bt._shift_month(k, -j) for j in range(0, 60)]
            pk = [d for d in pk if d in rp and d in cfl]
            if k not in cfl or len(pk) < 36:
                continue
            b, _, _ = ols_hac([rp[d] for d in pk], [[1.0, cfl[d]] for d in pk], lags=0)
            sig = rp[k] - b[0] - b[1] * cfl[k]
        out.append({"k": k, "ind": IND[p.company], "s": p.sign * sig, "ab": ab})
    return out


for name, cft, idio in (("v1 as is", False, False), ("target net of CF", True, False),
                        ("idiosyncratic signal", False, True), ("both", True, True)):
    rows = []
    for p in preds:
        if p.sign and stock_market(p.company):
            rows += forecast_rows(p, cft, idio)
    h = [float((r["ab"] > 0) == (r["s"] > 0)) for r in rows]
    m, se, G = clustered_mean_se(h, [r["k"] for r in rows])
    sm_ = [sgn(r["s"]) * r["ab"] for r in rows]
    mm, mse, _ = clustered_mean_se(sm_, [r["k"] for r in rows])
    print("  {:22} n={:5d} hit {:.4f} (month-cl z {:+.2f}) | signed mean ab {:+.5f} t {:+.2f}".format(
        name, len(rows), m, (m - 0.5) / se, mm, mm / mse))
