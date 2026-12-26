"""Item 4: magnitude vs sign. Signed mean abnormal return, pooled slope and rank IC with
month-clustered t-stats, and continuous predicted magnitudes."""
import math
from collections import defaultdict
from panel import build, mean, clustered_mean_se, spearman, ranks, ic_by_month, _next_month
from atlas.backtest import _shift_month, ols_hac

P = build()
rows = [r for r in P["rows"] if r["sign"]]
rp, AB = P["rp"], P["ab"]
sgn = lambda x: (x > 0) - (x < 0)


def slope_cl(x, y, cl):
    mx, my = mean(x), mean(y)
    xc = [a - mx for a in x]
    sxx = sum(a * a for a in xc)
    b = sum(a * (c - my) for a, c in zip(xc, y)) / sxx
    e = [c - my - b * a for a, c in zip(xc, y)]
    g = defaultdict(float)
    for a, ee, c in zip(xc, e, cl):
        g[c] += a * ee
    G = len(g)
    v = sum(s * s for s in g.values()) / sxx ** 2 * G / (G - 1)
    return b, math.sqrt(v)


def pooled_ic(x, y, cl):
    """Spearman as the slope of rank(y) on rank(x), scaled, with clustered t."""
    rx, ry = ranks(x), ranks(y)
    b, se = slope_cl(rx, ry, cl)
    return spearman(x, y), b / se


# rolling (out-of-sample) loading for each pair: past 60 months, ab_j on rp_j + rp_{j+1}, j+1 <= k
_cache = {}
def roll_loading(c, s, k):
    key = (c, s, k)
    if key in _cache:
        return _cache[key]
    ab, r = AB.get(c, {}), rp[s]
    xs, ys = [], []
    for i in range(1, 61):
        j = _shift_month(k, -i)
        nj = _next_month(j)
        if j in ab and j in r and nj in r:
            xs.append(r[j] + r[nj]); ys.append(ab[j])
    out = None
    if len(xs) >= 36:
        mx, my = mean(xs), mean(ys)
        sxx = sum((a - mx) ** 2 for a in xs)
        out = sum((a - mx) * (b - my) for a, b in zip(xs, ys)) / sxx if sxx else None
    _cache[key] = out
    return out


def roll_sd(s, k):
    r = rp[s]
    v = [r[_shift_month(k, -i)] for i in range(0, 60) if _shift_month(k, -i) in r]
    m = mean(v)
    return math.sqrt(sum((a - m) ** 2 for a in v) / (len(v) - 1))


print("base rates: share of ab_n > 0 = {:.4f}; share of calls +1 = {:.4f}; mean ab_n {:+.4f}; median ab_n {:+.4f}".format(
    mean([float(r["ab_n"] > 0) for r in rows]), mean([float(r["sign"] * r["rp_k"] > 0) for r in rows]),
    mean([r["ab_n"] for r in rows]), sorted(r["ab_n"] for r in rows)[len(rows) // 2]))
pu = mean([float(r["ab_n"] > 0) for r in rows]); pc = mean([float(r["sign"] * r["rp_k"] > 0) for r in rows])
print("no-skill expected hit rate given those base rates: {:.4f}".format(pu * pc + (1 - pu) * (1 - pc)))

signals = {
    "sign only  s*sgn(rp_k)": lambda r: r["sign"] * sgn(r["rp_k"]),
    "s*rp_k": lambda r: r["sign"] * r["rp_k"],
    "s*rp_k / sd60": lambda r: r["sign"] * r["rp_k"] / roll_sd(r["series"], r["k"]),
    "rolling loading * rp_k": lambda r: (lambda L: L * r["rp_k"] if L is not None else None)(roll_loading(r["company"], r["series"], r["k"])),
    "s*fme_k (futures month-end)": lambda r: r["sign"] * r["fme_k"] if r["fme_k"] is not None else None,
}
print("\n{:30} {:>6} {:>9} {:>7} {:>7} {:>9} {:>7} {:>8} {:>7} {:>7}".format(
    "signal", "n", "sgnmean", "t_mon", "t_ixm", "slope", "t_mon", "pooledIC", "t_mon", "FM-IC t"))
for name, f in signals.items():
    sub = [(f(r), r) for r in rows]
    sub = [(x, r) for x, r in sub if x is not None]
    x = [a for a, _ in sub]; y = [r["ab_n"] for _, r in sub]
    mon = [r["k"] for _, r in sub]; ixm = [(r["ind"], r["k"]) for _, r in sub]
    signed = [sgn(a) * b for a, b in zip(x, y)]
    m, se, _ = clustered_mean_se(signed, mon)
    _, se2, _ = clustered_mean_se(signed, ixm)
    b, bse = slope_cl(x, y, mon)
    ic, ict = pooled_ic(x, y, mon)
    fm = ic_by_month([dict(r, _s=a) for a, r in sub], lambda r: r["_s"])
    print("{:30} {:6d} {:+9.5f} {:+7.2f} {:+7.2f} {:+9.4f} {:+7.2f} {:+8.4f} {:+7.2f} {:+.4f}/{:+.2f}".format(
        name, len(x), m, m / se, m / se2, b, b / bse, ic, ict, fm[0], fm[1]))

# by role and industry: signed mean and IC for s*rp_k
print("\nby group (signal s*rp_k): signed mean ab, month-clustered t, pooled IC")
for key in ("role", "ind"):
    g = defaultdict(list)
    for r in rows:
        g[r[key]].append(r)
    for k, v in sorted(g.items()):
        x = [r["sign"] * r["rp_k"] for r in v]; y = [r["ab_n"] for r in v]; mon = [r["k"] for r in v]
        signed = [sgn(a) * b for a, b in zip(x, y)]
        m, se, _ = clustered_mean_se(signed, mon)
        ic, ict = pooled_ic(x, y, mon)
        print("  {:5} {:10} n={:5d} signed {:+.4f} t {:+.2f} | IC {:+.4f} t {:+.2f}".format(key, k, len(v), m, m / se, ic, ict))

# big moves: magnitude in the tails
big = [r for r in rows if abs(r["rp_k"]) > 0.10]
signed = [sgn(r["sign"] * r["rp_k"]) * r["ab_n"] for r in big]
m, se, _ = clustered_mean_se(signed, [r["k"] for r in big])
print("\nbig moves |rp_k|>10%: n={} signed mean {:+.4f} t {:+.2f}".format(len(big), m, m / se))
