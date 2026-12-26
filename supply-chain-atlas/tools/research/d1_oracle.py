"""Item 1: oracle decomposition and commodity predictability."""
import math
from collections import defaultdict
from panel import build, mean, corr, clustered_mean_se, START

P = build()
rows = [r for r in P["rows"] if r["sign"]]
sgn = lambda x: (x > 0) - (x < 0)


def hit(rs, f):
    v = [(r["ab_n"] > 0) == (r["sign"] * f(r) > 0) for r in rs if f(r) is not None and f(r) != 0]
    return (round(mean(v), 4), len(v)) if v else (None, 0)


print("== Oracle: sign rule applied to the commodity move IN the target month ==")
tests = {
    "forecast-v1 (rp_k, published)": lambda r: r["rp_k"],
    "oracle avg change k+1 (rp_n)": lambda r: r["rp_n"],
    "oracle avg k+1 + k+2 (link convention)": lambda r: (r["rp_n"] + r["rp_n2"]) if r["rp_n"] is not None and r["rp_n2"] is not None else None,
    "oracle avg k+2 only (shares lead)": lambda r: r["rp_n2"],
    "oracle futures month-end k+1 (fme_n)": lambda r: r["fme_n"],
}
for name, f in tests.items():
    print("  {:42} {}".format(name, hit(rows, f)))
fsub = [r for r in rows if r["fme_n"] is not None and r["fme_k"] is not None]
print("  futures subsample n={}: v1 {} | oracle fme_n {} | oracle rp_n+rp_n2 {}".format(
    len(fsub), hit(fsub, tests["forecast-v1 (rp_k, published)"]), hit(fsub, tests["oracle futures month-end k+1 (fme_n)"]),
    hit(fsub, tests["oracle avg k+1 + k+2 (link convention)"])))
print("  same-month explanatory (rp_k+rp_n vs ab_k... i.e. shifted): ",
      hit([dict(r, ab_n=r["ab_k"]) for r in rows if r["ab_k"] is not None and r["rp_n"] is not None],
          lambda r: r["rp_k"] + r["rp_n"]))

print("\n  oracle (rp_n + rp_n2) by role / industry:")
orc = tests["oracle avg k+1 + k+2 (link convention)"]
for key in ("role", "ind"):
    g = defaultdict(list)
    for r in rows:
        g[r[key]].append(r)
    for k, v in sorted(g.items()):
        print("    {:10} {:12} oracle {} | v1 {}".format(key, k, hit(v, orc), hit(v, tests["forecast-v1 (rp_k, published)"])))
print("  oracle by series (rp_n + rp_n2):")
g = defaultdict(list)
for r in rows:
    g[r["series"]].append(r)
for k, v in sorted(g.items()):
    print("    {:24} oracle {} | v1 {}".format(k, hit(v, orc), hit(v, tests["forecast-v1 (rp_k, published)"])))

# big oracle moves
print("  oracle when |rp_n+rp_n2| > 0.10:", hit([r for r in rows if orc(r) is not None and abs(orc(r)) > 0.10], orc))

print("\n== Commodity predictability (months 2005-01 .. ) ==")
print("{:24} {:>5} {:>7} {:>7} {:>8} {:>8} {:>8} {:>8}".format(
    "series", "n", "ac1", "signhit", "ac1fut", "fsignhit", "rp>fme+1", "fme>rp+1"))
fut, FUTMAP = P["fut"], __import__("panel").FUT
allq = []
for sid, rp in sorted(P["rp"].items()):
    ks = [k for k in sorted(rp) if k >= START]
    pairs = [(rp[k], rp[n]) for k in ks for n in [__import__("panel")._next_month(k)] if n in rp]
    ac = corr([a for a, _ in pairs], [b for _, b in pairs])
    sh = mean([(a > 0) == (b > 0) for a, b in pairs if a and b])
    fac = fsh = x1 = x2 = float("nan")
    if sid in FUTMAP and FUTMAP[sid] in fut:
        me = fut[FUTMAP[sid]]["me"]
        nm = __import__("panel")._next_month
        fp = [(me[k], me[nm(k)]) for k in sorted(me) if k >= START and nm(k) in me]
        fac = corr([a for a, _ in fp], [b for _, b in fp])
        fsh = mean([(a > 0) == (b > 0) for a, b in fp if a and b])
        # does the published average change predict next month's month-end futures change?
        c1 = [(rp[k], me[nm(k)]) for k in ks if k in rp and nm(k) in me]
        x1 = mean([(a > 0) == (b > 0) for a, b in c1 if a and b])
        x1c = corr([a for a, _ in c1], [b for _, b in c1])
        # does the month-end futures change (known at the close) predict next month's average change?
        c2 = [(me[k], rp[nm(k)]) for k in ks if k in me and nm(k) in rp]
        x2 = mean([(a > 0) == (b > 0) for a, b in c2 if a and b])
        x2c = corr([a for a, _ in c2], [b for _, b in c2])
        allq.append((sid, x1, x1c))
        print("{:24} {:5d} {:7.3f} {:7.3f} {:8.3f} {:8.3f} {:5.3f}/{:+.2f} {:5.3f}/{:+.2f}".format(
            sid, len(pairs), ac, sh, fac, fsh, x1, x1c, x2, x2c))
    else:
        print("{:24} {:5d} {:7.3f} {:7.3f}".format(sid, len(pairs), ac, sh))

# Implied forecast hit rate given oracle o and signal accuracy q, on the futures subsample
print("\n== Decomposition on futures subsample ==")
o = hit(fsub, lambda r: r["fme_n"])[0]
q = mean([(r["rp_k"] > 0) == (r["fme_n"] > 0) for r in fsub if r["rp_k"] and r["fme_n"]])
print("  oracle o={:.4f}, P(sign rp_k == sign fme_n) q={:.4f}, implied v1 hit = oq+(1-o)(1-q) = {:.4f}, actual {}".format(
    o, q, o * q + (1 - o) * (1 - q), hit(fsub, lambda r: r["rp_k"])[0]))
o2 = hit(rows, orc)[0]
q2 = mean([(r["rp_k"] > 0) == (orc(r) > 0) for r in rows if orc(r) and r["rp_k"]])
print("  all rows: oracle(rp_n+rp_n2) o={:.4f}, q={:.4f}, implied {:.4f}".format(o2, q2, o2 * q2 + (1 - o2) * (1 - q2)))
# how much of the rp_k -> rp_n predictability is just month k's point move (already in prices)?
print("  q on futures rows against rp_n (avg, mechanical): {:.4f}".format(
    mean([(r["rp_k"] > 0) == (r["rp_n"] > 0) for r in fsub if r["rp_k"] and r["rp_n"]])))
