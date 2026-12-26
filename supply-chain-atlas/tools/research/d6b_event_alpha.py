"""Item 6b: are event-study abnormal returns biased negative everywhere (alpha from the
estimation window), and how robust is the direct-hit reaction?"""
import json
from panel import REPO, mean, clustered_mean_se, share_prices, market_prices, context
from atlas import backtest as bt
ds, *_ = context()
s = open(REPO + "/web/backtest.js").read()
d = json.loads(s[s.index("=") + 1:].strip().rstrip(";"))
ev = [dict(r, event=eid, start=e["start"]) for eid, e in d["events"].items() for r in e["rows"] if r.get("car_0_5") is not None]
hit = [r for r in ev if r["role"] == "hit"]
x = [r["sign"] * r["car_0_5"] for r in hit]
m, se, G = clustered_mean_se(x, [r["event"] for r in hit])
print("direct hit: n={} events={} signed CAR(0,5) mean {:+.4f} t(event-cl) {:+.2f} median {:+.4f}".format(len(hit), G, m, m / se, sorted(x)[len(x)//2]))
c05, c220, c05n, c220n = [], [], [], []
for r in ev:
    li = bt.primary_listing(ds, r["company"])
    sp, mp = share_prices(li.exchange, li.ticker), market_prices(li.exchange)
    for off in (-120, -100, -80, -60, -40):
        st = bt.event_study(sp, mp, r["start"], shift=off)
        if st:
            c05.append(st["car_0_5"]); c220.append(st["car_2_20"])
            st2 = bt.event_study(sp, mp, r["start"], shift=off)
print("placebo dates (same companies, -120..-40 days): n={} mean CAR(0,5) {:+.4f}  share>0 {:.3f}; mean CAR(2,20) {:+.4f} share>0 {:.3f}".format(
    len(c05), mean(c05), mean([float(v > 0) for v in c05]), mean(c220), mean([float(v > 0) for v in c220])))
print("event dates: mean CAR(0,5) {:+.4f}  share>0 {:.3f}; mean CAR(2,20) {:+.4f}".format(
    mean([r["car_0_5"] for r in ev]), mean([float(r["car_0_5"] > 0) for r in ev]),
    mean([r["car_2_20"] for r in ev if r.get("car_2_20") is not None])))
