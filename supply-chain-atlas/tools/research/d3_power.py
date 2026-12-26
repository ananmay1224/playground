"""Item 3: power. Clustered SE of hit rates and minimum detectable hit rates."""
import json, math
from collections import defaultdict, Counter
from panel import build, mean, clustered_mean_se, REPO

Z95, Z80 = 1.96, 0.8416
P = build()
rows = [r for r in P["rows"] if r["sign"]]
h = [float((r["ab_n"] > 0) == (r["sign"] * r["rp_k"] > 0)) for r in rows]


def report(name, h, clusters):
    m, se, G = clustered_mean_se(h, clusters)
    neff = m * (1 - m) / se ** 2
    print("  {:30} hit {:.4f}  se {:.4f}  clusters {:5d}  N_eff {:7.0f}  z {:+.2f}  sig-threshold {:.4f}  MDE(80% power) {:.4f}".format(
        name, m, se, G, neff, (m - 0.5) / se, 0.5 + Z95 * se, 0.5 + (Z95 + Z80) * se))


print("== forecast-v1: {} calls ==".format(len(rows)))
report("iid", h, list(range(len(h))))
report("company x series (pair)", h, [(r["company"], r["series"]) for r in rows])
report("company", h, [r["company"] for r in rows])
report("company x month", h, [(r["company"], r["k"]) for r in rows])
report("series x month", h, [(r["series"], r["k"]) for r in rows])
report("industry x month", h, [(r["ind"], r["k"]) for r in rows])
report("month", h, [r["k"] for r in rows])
# collapse to one observation per company-month first (averages its calls)
cm = defaultdict(list)
for r, x in zip(rows, h):
    cm[(r["company"], r["k"])].append(x)
print("  company-months:", len(cm), " pairs:", len({(r['company'], r['series']) for r in rows}),
      " months:", len({r['k'] for r in rows}), " companies:", len({r['company'] for r in rows}))
# conflicting calls inside a company-month: same outcome, opposite predicted signs -> forced 1 hit 1 miss
conf = 0
calls_by = defaultdict(list)
for r in rows:
    calls_by[(r["company"], r["k"])].append(r["sign"] * (1 if r["rp_k"] > 0 else -1))
for v in calls_by.values():
    if len(set(v)) > 1:
        conf += 1
mult = Counter(len(v) for v in calls_by.values())
print("  calls per company-month:", dict(sorted(mult.items())), " company-months with opposing calls:", conf,
      "({:.0%})".format(conf / len(calls_by)))
print("  calls sitting in opposing company-months: {:.0%}".format(
    sum(len(v) for v in calls_by.values() if len(set(v)) > 1) / len(rows)))

# ---------------- event study and drift, from the committed page payload
s = open(REPO + "/web/backtest.js").read()
d = json.loads(s[s.index("=") + 1:].strip().rstrip(";"))
ev = [dict(r, event=eid) for eid, e in d["events"].items() for r in e["rows"] if r.get("car_0_5") is not None]
he = [float((r["car_0_5"] > 0) == (r["sign"] > 0)) for r in ev]
print("\n== event study days 0-5: {} reactions, {} events ==".format(len(ev), len({r['event'] for r in ev})))
report("iid", he, list(range(len(he))))
report("event", he, [r["event"] for r in ev])
print("  'always down' baseline: {:.3f}; share of calls that are -1: {:.3f}".format(
    mean([float(r["car_0_5"] < 0) for r in ev]), mean([float(r["sign"] < 0) for r in ev])))
sig = [r["sign"] * r["car_0_5"] for r in ev]
m, se, G = clustered_mean_se(sig, [r["event"] for r in ev])
print("  signed CAR(0,5) mean {:+.4f}, event-clustered se {:.4f}, t {:+.2f}".format(m, se, m / se))

dr = [dict(r, event=eid) for eid, e in d["events"].items() for r in e["rows"]
      if r.get("car_2_20") is not None and r.get("drift_sign") and r["role"] != "hit"]
hd = [float((r["car_2_20"] > 0) == (r["drift_sign"] > 0)) for r in dr]
print("\n== drift days 2-20 (indirect): {} calls, {} events ==".format(len(dr), len({r['event'] for r in dr})))
report("iid", hd, list(range(len(hd))))
report("event", hd, [r["event"] for r in dr])
print("  share of drift calls +1: {:.3f}; 'always +' hit: {:.3f}; car_2_20 sd {:.3f}".format(
    mean([float(r["drift_sign"] > 0) for r in dr]), mean([float(r["car_2_20"] > 0) for r in dr]),
    math.sqrt(mean([r["car_2_20"] ** 2 for r in dr]))))
sig = [r["drift_sign"] * r["car_2_20"] for r in dr]
m, se, G = clustered_mean_se(sig, [r["event"] for r in dr])
print("  signed drift mean {:+.4f}, event-clustered se {:.4f}, t {:+.2f}; MDE signed mean (80% power) {:.4f}".format(
    m, se, m / se, (Z95 + Z80) * se))
# hit rate vs mean: median of signed drift
srt = sorted(sig)
print("  signed drift median {:+.4f}; mean of hits {:+.4f}, mean of misses {:+.4f}".format(
    srt[len(srt) // 2], mean([x for x in sig if x > 0]), mean([x for x in sig if x <= 0])))
