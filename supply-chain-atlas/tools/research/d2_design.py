"""Item 2: forecast-v1 design. Is the signal already in the price? Does a daily
futures month-end signal change anything?"""
import math
from collections import defaultdict
from panel import build, mean, corr, clustered_mean_se, FUT, futures_prices, _next_month
from atlas.backtest import _shift_month

P = build()
rows = [r for r in P["rows"] if r["sign"]]
fut = P["fut"]


def hit(rs, f, tgt="ab_n"):
    v = [(r[tgt] > 0) == (r["sign"] * f(r) > 0) for r in rs
         if f(r) is not None and f(r) != 0 and r.get(tgt) is not None and r[tgt] != 0]
    if not v:
        return None
    m, se, G = clustered_mean_se([float(x) for x in v], [0] * len(v))
    return "{:.4f} (n={})".format(mean(v), len(v))


print("== Is the signal already in the price? (sign rule vs the SAME month's abnormal return ab_k) ==")
print("  sign*rp_k  vs ab_k (same month):", hit(rows, lambda r: r["rp_k"], "ab_k"))
print("  sign*rp_n  vs ab_k (avg change NEXT month vs this month's shares):", hit(rows, lambda r: r["rp_n"], "ab_k"))
print("  sign*rp_km1 vs ab_k (last month's avg change, 'published' a month earlier):", hit(rows, lambda r: r["rp_km1"], "ab_k"))
print("  sign*rp_k  vs ab_n (forecast-v1):", hit(rows, lambda r: r["rp_k"]))
fsub = [r for r in rows if r["fme_k"] is not None]
print("\n== Futures month-end signal (series with futures, n={}) ==".format(len(fsub)))
print("  v1 (avg change rp_k) on this subsample      :", hit(fsub, lambda r: r["rp_k"]))
print("  month-end futures change fme_k -> ab_n      :", hit(fsub, lambda r: r["fme_k"]))
print("  avg of daily futures in k (favg_k) -> ab_n  :", hit(fsub, lambda r: r["favg_k"]))
print("  fme_k vs SAME month ab_k (already priced?)  :", hit(fsub, lambda r: r["fme_k"], "ab_k"))

# Last-week futures move (last 5 trading days of month k), and 12-month futures momentum
lastweek, mom12 = {}, {}
for m in set(FUT.values()):
    pts = futures_prices(m)
    if not pts:
        continue
    bym = defaultdict(list)
    for d, v in pts:
        bym[d[:7]].append(v)
    me = {k: v[-1] for k, v in bym.items()}
    for k, v in bym.items():
        if len(v) >= 6:
            lastweek[(m, k)] = math.log(v[-1] / v[-6])
        k12 = _shift_month(k, -12)
        if k12 in me:
            mom12[(m, k)] = math.log(me[k] / me[k12])
print("  last-5-day futures move in k -> ab_n       :", hit(fsub, lambda r: lastweek.get((FUT[r["series"]], r["k"]))))
print("  12-month futures momentum at k -> ab_n     :", hit(fsub, lambda r: mom12.get((FUT[r["series"]], r["k"]))))
print("  12-month futures momentum -> next fme      :",
      mean([(mom12[(FUT[r["series"]], r["k"])] > 0) == (r["fme_n"] > 0) for r in fsub
            if (FUT[r["series"]], r["k"]) in mom12 and r["fme_n"]]))

# by series with futures
print("\n  by series: v1 | fme_k signal")
g = defaultdict(list)
for r in fsub:
    g[r["series"]].append(r)
for k, v in sorted(g.items()):
    print("   {:24} {} | {}".format(k, hit(v, lambda r: r["rp_k"]), hit(v, lambda r: r["fme_k"])))

# BLS eggs publication: the month-k average price is released mid month k+1, after the
# forecast-v1 call is supposedly made at the end of month k. How much does it matter?
eg = [r for r in rows if r["series"] == "bls-eggs-us"]
print("\n== BLS eggs (published ~mid k+1) ==")
print("  v1 with rp_k (not yet published at end-k):", hit(eg, lambda r: r["rp_k"]))
print("  honest: rp_km1 (published by end-k)      :", hit(eg, lambda r: r["rp_km1"]))
wb = [r for r in rows if r["series"].startswith("wb-")]
print("  WB series (Pink Sheet out ~2nd-3rd business day of k+1) v1:", hit(wb, lambda r: r["rp_k"]),
      " with rp_km1:", hit(wb, lambda r: r["rp_km1"]))
