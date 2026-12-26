# Why forecast-v1 finds no edge: diagnostics

Run 2026-12-25 on prices to 2026-11. Scripts are in `tools/research/` (run from the project folder with
`.venv/bin/python tools/research/<script>.py`; they only read the repo).
`panel.py` builds the panel: one row per forecast-v1 call, using exactly `forecast_link`'s filter and
beta window. It reproduces the official result exactly: **10,628 calls, 50.85%; big moves 1,294, 51.93%**.
Its cache (`tools/.cache/research/panel.pkl`) holds per-company abnormal returns, so it stays local.
No share-price rows appear here, only statistics.

Notation: for signal month k, `rp_k` is the published monthly-average log change, `ab_n` is the
abnormal share return in k+1 (the forecast target), and `fme` is the month-end-to-month-end change
in daily front-month futures.

## 1. Oracle decomposition (`d1_oracle.py`)

**Oracle hit rate.** This applies the graph's sign rule to the commodity move *in the target month*,
as if we knew it in advance.

| signal | hit rate | n |
|---|---|---|
| forecast-v1 (`rp_k`) | 50.85% | 10,628 |
| oracle: avg change k+1 | 55.5% | 10,275 |
| oracle: avg k+1 + k+2 (the link-test convention) | **56.7%** | 10,413 |
| oracle: futures month-end change in k+1 | **58.5%** | 7,069 |
| oracle when the move is above 10% | 60.1% | 2,903 |

- **By role (oracle avg k+1+k+2):** sellers 61.1%, buyers 52.8%.
- **By industry:** copper 62.1%, potash 61.6%, aluminium 60.4%, bread 54.4%, eggs 53.7%, coffee 53.7%,
  cocoa 52.7%, nitrogen 52.7%.
- **By series:** US gas 48.2% and European gas 50.1%. Gas carries no sign information, even with
  perfect foresight.

So the mapping is weak. Even perfect knowledge of next month's commodity move gets the share sign
right only 57–58% of the time, because commodities explain a small part of monthly idiosyncratic
returns. Buyers' calls are close to a coin flip even under the oracle.

**How predictable is the commodity itself?** From 2005 on, n=262 per series:

| series | AC1 of avg changes | sign persistence (avg) | AC1 futures month-end | sign persistence (futures) | rp_k → next futures move (hit / corr) |
|---|---|---|---|---|---|
| copper | 0.38 | 62.3% | 0.16 | 53.2% | 55.3% / +0.20 |
| aluminium | 0.30 | 55.0% | 0.07 | 59.4% (2014+) | 52.8% / +0.14 |
| soybean meal | 0.33 | 63.8% | -0.09 | 49.8% | 53.5% / +0.01 |
| cocoa | 0.27 | 56.7% | n/a | | |
| robusta | 0.26 | 59.0% | -0.11 (KC proxy) | 46.8% | 51.6% / -0.03 |
| European gas | 0.26 | 63.2% | n/a | | |
| maize | 0.21 | 58.2% | -0.05 | 50.2% | 53.1% / +0.06 |
| wheat | 0.20 | 56.2% | -0.10 | 47.1% | 48.0% / -0.08 |
| urea | 0.20 | 60.2% | n/a | | |
| arabica | 0.17 | 53.8% | -0.11 | 46.8% | 48.2% / -0.07 |
| soybeans | 0.12 | 60.1% | 0.01 | 51.0% | 51.0% / +0.01 |
| eggs (BLS) | 0.11 | 56.6% | n/a | | |
| potash | 0.09 | **80.7%** (staircase, see 6) | n/a | | |
| US gas | -0.05 | 57.9% | -0.05 | 52.5% | 47.7% / -0.14 |

- The monthly-average autocorrelation (0.1–0.38, near Working's 0.25) mostly disappears in
  month-end futures (-0.11 to +0.16). Only copper shows real momentum: AC1 0.16, about t 2.6.
- The month-end futures change known at the close of k predicts next month's *average* change
  strongly (hit 57–72%, corr +0.36 to +0.63). That is the mechanical overlap.
- **Decomposition** (futures subsample, n=7,098):
  - oracle o = 58.5%
  - q = P(sign of `rp_k` = sign of the k+1 futures move) = **52.3%**
  - implied hit = oq + (1−o)(1−q) = **50.4%**; actual 50.2%
  - On all rows, with the average-change oracle: o = 56.7%, q = 57.0% (inflated by mechanical
    overlap), implied 50.9%; actual 50.85%.

**Does v1 exploit or suffer from the Working effect?** Neither. `rp_k` predicts `rp_{k+1}` 58.7% of
the time, but the predictable part of `rp_{k+1}` comes from point moves in month k. The shares
already priced those in month k. Against the move that matters for k+1 shares (the point change in
k+1), the signal is only 52.3% right. The forecast result is what you get by multiplying a near-random
commodity forecast by a weak mapping. **Achievable edge ≈ 2(q−½)(o−½) ≈ 0.4–0.9 points.**

## 2. forecast-v1 design (`d2_design.py`)

**Signal and target.** The signal is sign × the direction of the month-k monthly-average log change.
The target is the sign of the stock's month-k+1 return net of its market, using α and β from the 60
months before k. (Month k itself is excluded, unlike `abnormal_monthly`, which includes it. The effect
is trivial.)

**The signal is in the price by construction.** A month-k average is a triangular-weighted window of
daily prices spanning months k−1 and k. Every price in it is known before the call.

| test | hit rate |
|---|---|
| sign × `rp_k` vs the same month's abnormal return | 55.2% |
| sign × `rp_{k+1}` vs month k's abnormal return (shares lead) | 55.2% |
| forecast-v1 | 50.85% |

So the market has already absorbed the signal by the month-end close. To earn anything, v1 needs
under-reaction or commodity momentum.

**Daily futures at month-end instead** (futures subsample, n≈7,070). Nothing reaches significance.

| signal | hit rate |
|---|---|
| v1 on this subsample | 50.2% |
| futures month-end change in k | **51.1%** |
| average of daily futures in k | 50.4% |
| last 5 trading days of k | 49.5% |
| 12-month futures momentum | 48.5% (it predicts the next futures move 52.0%) |

The futures month-end signal improves wheat (50.1% → 55.2%), US gas (43.5% → 50.8%) and copper
(50.9% → 52.0%). It makes arabica and robusta worse.

**Publication timing (look-ahead, biases *up*):**
- BLS egg averages come out mid-month k+1, after the call. With `rp_k`: 52.8%; with `rp_{k−1}`
  (actually published by then): 50.8%.
- The World Bank Pink Sheet comes out around the 2nd–3rd business day of k+1. Using `rp_{k−1}` for the
  WB series gives 48.8%.

## 3. Power (`d3_power.py`)

forecast-v1, 10,628 calls. "Sig. threshold" is the hit rate needed for p < 0.05. "MDE" is the
minimum detectable hit rate at 95% significance and 80% power.

| cluster | clusters | se | N_eff | z | sig. threshold | MDE |
|---|---|---|---|---|---|---|
| iid | 10,628 | 0.0048 | 10,627 | 1.75 | 50.95% | 51.4% |
| pair | 57 | 0.0052 | 9,282 | 1.63 | 51.0% | 51.5% |
| company | 36 | 0.0055 | 8,173 | 1.53 | 51.1% | 51.6% |
| series × month | 3,347 | 0.0069 | 5,183 | 1.22 | 51.4% | 52.0% |
| industry × month | 1,909 | 0.0073 | 4,664 | 1.16 | 51.4% | 52.1% |
| **month** | 263 | 0.0079 | **4,053** | **1.08** (p≈0.28) | 51.5% | **52.2%** |

- Two-way company + month clustering gives se ≈ 0.0080.
- The reported p = 0.08 assumes independent calls. Clustered, it is about 0.28.
- The achievable edge from section 1 (≈ +0.4 to +0.9 points) is below the MDE (+2.2 points). Detecting
  +0.9 points at 80% power needs N_eff ≈ 23,000, about 5.5× what we have. With the month as the
  cluster unit, that is about 120 years of months at today's cross-section.

| test | n | events | hit rate | event-clustered se | N_eff | sig. threshold | MDE |
|---|---|---|---|---|---|---|---|
| event study, days 0–5 | 271 | 43 | 48.7% | 0.047 | 114 | 59.2% | **63.1%** |
| drift, days 2–20 | 241 | 43 | 55.2% | 0.054 | 85 | 60.6% | **65.1%** |

- **Event study:** signed CAR(0,5) +0.55%, t +0.61.
- **Drift:** signed mean +0.51% pooled, t +0.41. The signed-mean MDE is 3.5%. The doc's −0.3% averages
  within each event first. Either way the result is nil.

## 4. Magnitude vs sign (`d4_magnitude.py`)

All t-stats are month-clustered.

| signal | n | signed mean ab (t) | slope (t) | pooled rank IC (t) | Fama-MacBeth cross-sectional IC (t) |
|---|---|---|---|---|---|
| sign only | 10,628 | +0.31%/mo (1.97; industry×month 2.10) | | 0.028 (1.61) | 0.012 (0.72) |
| sign × `rp_k` | 10,628 | +0.31% (1.97) | 0.048 (**3.18**) | **0.038 (2.36)** | 0.020 (1.28) |
| sign × `rp_k` / rolling sd | 10,628 | | (2.78) | 0.040 (2.33) | 0.022 (1.38) |
| rolling out-of-sample loading × `rp_k` | 9,699 | | 0.26 (2.11) | 0.032 (1.61) | 0.032 (1.80) |
| sign × futures month-end | 7,098 | +0.35% (1.68) | (1.35) | 0.032 (1.42) | |

- A continuous signal shows more than the hit rate does. The pooled slope reaches t 3.2, against z 1.1
  for the hit rate.
- Almost all of it comes from **potash**: IC 0.20 (t 3.05), signed +1.6%/mo (t 2.50). Sellers give
  IC 0.058 (t 2.05); buyers 0.023 (t 1.25). Excluding potash, the signed mean is +0.25% (t 1.60).
- Potash's World Bank series is a stale staircase with possible back-filling (see 6). That makes the
  potash result a look-ahead suspect, not an edge.
- The cross-sectional IC is not significant. Whatever there is is time-series and concentrated in a
  few months. After the ~5 signals × 10 groups tried here, it is not a finding. It is worth
  registering as a hypothesis: "continuous sign × Δp, sellers only", tested on new data.
- **Base rates:** P(ab>0) = 48.0%, P(call +) = 51.0%, so the no-skill hit rate is 49.96%. The mean
  abnormal return is −0.31%/mo (subtracting the past α over-predicts). This does not bias v1, because
  its calls are balanced.

## 5. Commodity factor (`d5_factor.py`)

The factor is the equal-weighted mean of the 14 series' monthly log changes. Each series correlates
with it at +0.24 to +0.51. It enters the link regression as two regressors (same month + next month),
matching the price terms.

| | placebo rate (|t|≥2) | linked sign right | confirmed | contradicted |
|---|---|---|---|---|
| none (reproduces repo) | 144/783 = **18.4%** | 51/57 | 32 | 1 |
| with factor | 115/783 = **14.7%** | 51/57 | 29 | 0 |
| leave-own-material-out factor | 117/783 = 14.9% | 52/57 | 29 | 0 |

- **Placebo rate by industry (none → factor):**
  - potash 31/52 (60%) → 16/52
  - copper 39/142 → 30/142
  - aluminium 21/91 → 17/91
  - nitrogen 9/23 → 2/23
  - chips 22/252 → 31/252 (worse)
  - bread 8/54, retail 6/56, cocoa 3/61, coffee 3/36, eggs 2/16
- **The t-stats themselves are honest** (`d6_flaws.py`). Shifting each commodity series ±48 months
  keeps its autocorrelation but breaks any link, and gives 6.6% and 7.4% of pairs at |t|≥2.
- So the excess placebos are real co-movement, not bad standard errors. One part is a common commodity
  factor, which the factor removes. The other part is economically linked pairs the graph leaves out:
  - fertiliser makers × crop prices (farm income drives demand)
  - diversified miners × the other metal and energy
  - urea makers × gas
  These remain "placebos" under the current definition.
- **Effect on the forecast** (hit rate with month-clustered z; signed mean with t):

| variant | n | hit rate (z) | signed mean (t) |
|---|---|---|---|
| v1 as is | 10,628 | 50.85% (1.08) | +0.31% (1.97) |
| target net of the factor | 10,571 | 50.4% (0.49) | +0.23% (1.45) |
| idiosyncratic signal (series' move beyond the factor) | 10,628 | 51.15% (1.48) | +0.35% (2.29) |
| both | 10,571 | 51.0% (1.34) | +0.32% (2.13) |

  Small changes, all inside noise.

## 6. Other bugs and design flaws (`d6_flaws.py`, `d6b_event_alpha.py`)

No code bug pushes v1 toward 50%. The reproduction is exact and the t-stats are calibrated. Design issues:

1. **The p-value ignores clustering.** p = 0.08 becomes about 0.28. This is also the cause of an
   overstated "51.9% after big moves". Report month-clustered SEs.
2. **Opposing calls.** 14% of company-months (31% of calls) contain calls of opposite sign on the same
   outcome. Example: Cal-Maine is + on eggs and − on maize in the same month, so one hit and one miss
   are guaranteed. Calls without opposition hit 50.9%, opposed ones 50.8%, and one net call per
   company-month 50.75%. This inflates N but does not bias the rate.
3. **Duplicated information** (arabica and robusta, the two gas series, several feed grains per egg
   producer). This inflates N and is part of why N_eff is only about 4,000. Dropping robusta and US gas
   gives 51.2% (z 1.41).
4. **Look-ahead that biases *up*, not down:**
   - BLS eggs are published after the call (section 2).
   - The World Bank file is a single 2026-11 vintage. The potash series was a staircase until 2019
     (130 of 263 months with zero change), probably filled from quarterly or contract prices after the
     fact. Potash is the best v1 group (55.1%, IC 0.20). Treat it as suspect until vintages are checked.
5. **The placebo set includes economically linked pairs** (potash × crops: 60% spurious). The 18% is
   partly a graph-coverage issue, not just a missing factor.
6. **Hit-rate baselines are not 50% in the event and drift tests.** Abnormal returns are skewed and
   their median is negative:
   - On placebo dates for the same companies, CAR(0,5) averages −0.32% and is positive 46.4% of the
     time.
   - On event dates, the median CAR(0,5) is −0.74% and the share positive is 43.2%.
   - Calls are 72% "+" (competitors), so the no-skill event hit rate is **47.1%**, not 50%. The 48.7%
     result is 1.6 points above that.
   - Competitors hit only 44.3% (mean signed CAR −0.4%), which suggests shocks often arrive with
     sector-wide bad news. Buyers hit 63.8% (n 47).
   - Direct hits: 53% by sign but a mean signed CAR of **+6.3%** (event-clustered t 1.80, median
     +0.9%). The sign rate hides large moves.
   - Drift: the no-skill hit rate is 49.0% (P(CAR>0) 45.2%, 60% of calls +). The 46.7% on placebo
     dates and the 55.2% result should be read against that, not against 50%.
7. **Sub-period instability.** 2005–12: 50.4%; 2013–19: 49.0%; 2020–26: 52.7% (z 1.91). Buyers at
   depth 2 hit 52.25% (z 1.86) and depth 1 hit 49.9%. Both look like noise across many cuts.
8. **Minor:** `forecast_links` ignores `valid_to`. No primary listing has one today, so it has no
   effect.

## Verdict

On our data, the bottleneck is **the commodity forecast, multiplied by a weak mapping. Power then makes
whatever is left undetectable.** It is not a design flaw.

- The signal (the published monthly-average change) is already in share prices by the call date.
  Against the move that matters, the next month's point change, it is right only 52.3% of the time.
  Only copper shows real momentum in month-end futures.
- Even with perfect foresight of the commodity, the sign rule gets 57–58% (sellers 61%, buyers 53%,
  gas 50%).
- The product, 2(q−½)(o−½), predicts 50.4–50.9%. That matches the observed 50.2–50.85% almost exactly.
- The test's 80%-power MDE is about 52.2% once calls are clustered by month (N_eff ≈ 4,000, not
  10,628). So the edge the structure could deliver through this channel is about a quarter to a
  third of what the test can see.
- The events (MDE 63%) and drift (MDE 65%; 3.5% signed) tests are far more underpowered.
- No bug pushes the results toward 50%. The only flaws found either inflate apparent significance
  (unclustered p-values, duplicate calls) or bias *upward* (BLS eggs look-ahead, the potash series'
  history).
- The one hint is a continuous seller signal: pooled IC 0.038, t 2.4, slope t 3.2. It is driven by
  potash, the series most likely to carry look-ahead. It is not cross-sectional, and it comes after
  many cuts. Register it and test it on future data, not this sample.

Answer to the brief: for the "price change → next month's shares" channel, the obstacles are mainly
(1) efficiency and (2) data (public monthly averages, few independent months). Better techniques
(futures at month-end, magnitudes, a commodity factor) move the result by tenths of a point.
