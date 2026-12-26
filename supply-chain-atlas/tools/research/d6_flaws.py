"""Item 6: things that could bias the forecast tests toward 50%, and a check on the
honesty of the link t statistics (time-shifted placebos)."""
import json, math
from collections import defaultdict
from panel import build, context, mean, clustered_mean_se, REPO, share_prices, market_prices, month_end, log_changes, _next_month, START, ols_hac
from atlas import backtest as bt

P = build()
rows = [r for r in P["rows"] if r["sign"]]
sgn = lambda x: (x > 0) - (x < 0)
hit = lambda r: float((r["ab_n"] > 0) == (r["sign"] * r["rp_k"] > 0))


def rep(name, rs, f=hit, cl=lambda r: r["k"]):
    h = [f(r) for r in rs]
    m, se, G = clustered_mean_se(h, [cl(r) for r in rs])
    print("  {:46} n={:5d} hit {:.4f} month-cl z {:+.2f}".format(name, len(rs), m, (m - .5) / se))


print("== opposing calls inside a company-month ==")
by = defaultdict(list)
for r in rows:
    by[(r["company"], r["k"])].append(r)
opp = {k for k, v in by.items() if len({r["sign"] * sgn(r["rp_k"]) for r in v}) > 1}
rep("all calls", rows)
rep("calls in company-months without opposing calls", [r for r in rows if (r["company"], r["k"]) not in opp])
rep("calls in opposing company-months", [r for r in rows if (r["company"], r["k"]) in opp])
# one net call per company-month: sum of sign*sgn(rp_k) (ties dropped)
net = []
for (c, k), v in by.items():
    s = sum(r["sign"] * sgn(r["rp_k"]) for r in v)
    if s:
        net.append({"k": k, "ab_n": v[0]["ab_n"], "s": s, "ind": v[0]["ind"]})
rep("one net call per company-month", net, f=lambda r: float((r["ab_n"] > 0) == (r["s"] > 0)))
# sellers' own price only (the strongest explanatory links)
rep("sellers only (depth 0)", [r for r in rows if r["role"] == "sells"])
rep("buyers depth 1", [r for r in rows if r["role"] == "buys" and r["depth"] == 1])
rep("buyers depth 2", [r for r in rows if r["role"] == "buys" and r["depth"] == 2])
dedup = [r for r in rows if r["series"] not in ("wb-coffee-robusta", "wb-natural-gas-us")]
rep("drop duplicate series (robusta, US gas)", dedup)
rep("exclude potash (stale staircase series)", [r for r in rows if r["series"] != "wb-potash"])
print("  sellers only, signed mean:", end=" ")
s = [r for r in rows if r["role"] == "sells"]
m, se, _ = clustered_mean_se([sgn(r["sign"] * r["rp_k"]) * r["ab_n"] for r in s], [r["k"] for r in s])
print("{:+.4f} t {:+.2f}".format(m, m / se))
nop = [r for r in rows if r["series"] != "wb-potash"]
m, se, _ = clustered_mean_se([sgn(r["sign"] * r["rp_k"]) * r["ab_n"] for r in nop], [r["k"] for r in nop])
print("  ex-potash signed mean {:+.4f} t {:+.2f}".format(m, m / se))
# sub-periods
for a, b in (("2005-01", "2012-12"), ("2013-01", "2019-12"), ("2020-01", "2026-12")):
    rep("period {}..{}".format(a, b), [r for r in rows if a <= r["k"] <= b])

print("\n== no-skill baselines when the median abnormal return isn't zero ==")
s = open(REPO + "/web/backtest.js").read()
d = json.loads(s[s.index("=") + 1:].strip().rstrip(";"))
ev = [r for e in d["events"].values() for r in e["rows"] if r.get("car_0_5") is not None]
pu = mean([float(r["car_0_5"] > 0) for r in ev]); pc = mean([float(r["sign"] > 0) for r in ev])
print("  events: P(CAR>0)={:.3f}, P(call +)={:.3f} -> no-skill hit {:.3f} (actual 0.487)".format(pu, pc, pu * pc + (1 - pu) * (1 - pc)))
med = sorted(r["car_0_5"] for r in ev)[len(ev) // 2]
print("  events: median CAR(0,5) {:+.4f}, mean {:+.4f}".format(med, mean([r["car_0_5"] for r in ev])))
for role in ("hit", "competitor", "buyer"):
    v = [r for r in ev if r["role"] == role]
    if v:
        print("   role {:10} n={:3d} hit {:.3f} mean signed CAR {:+.4f}".format(
            role, len(v), mean([float((r["car_0_5"] > 0) == (r["sign"] > 0)) for r in v]), mean([r["sign"] * r["car_0_5"] for r in v])))
dr = [r for e in d["events"].values() for r in e["rows"] if r.get("car_2_20") is not None and r.get("drift_sign") and r["role"] != "hit"]
pu = mean([float(r["car_2_20"] > 0) for r in dr]); pc = mean([float(r["drift_sign"] > 0) for r in dr])
print("  drift: P(CAR>0)={:.3f}, P(call +)={:.3f} -> no-skill hit {:.3f} (actual 0.552, placebo 0.467)".format(pu, pc, pu * pc + (1 - pu) * (1 - pc)))
print("  drift: median CAR(2,20) {:+.4f}, mean {:+.4f}".format(sorted(r["car_2_20"] for r in dr)[len(dr) // 2], mean([r["car_2_20"] for r in dr])))

print("\n== are the link t statistics honest? time-shifted commodity series as placebos ==")
ds, atlas, series, preds, IND = context()
RP = {sid: log_changes(month_end(s.points)) for sid, s in series.items()}
cache = {}
def sm(c):
    if c not in cache:
        li = bt.primary_listing(ds, c)
        sp, mp = share_prices(li.exchange, li.ticker), market_prices(li.exchange)
        cache[c] = None if not sp or not mp else (
            {k: v for k, v in month_end(sp).items() if (not li.valid_from or k > li.valid_from[:7]) and (not li.valid_to or k <= li.valid_to[:7])},
            month_end(mp))
    return cache[c]
from atlas.backtest import _shift_month
for shift in (-48, 48):
    ts = []
    for p in preds:
        x = sm(p.company)
        if not x:
            continue
        shifted = {_shift_month(k, shift): v for k, v in month_end(series[p.series].points).items()}
        r = bt.link_regression(x[0], x[1], shifted)
        if r and r["t"] == r["t"]:
            ts.append(r["t"])
    print("  shift {:+d} months: {}/{} pairs with |t|>=2 = {:.3f}".format(shift, sum(abs(t) >= 2 for t in ts), len(ts), mean([float(abs(t) >= 2) for t in ts])))
