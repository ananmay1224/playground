---
source: supply-chain-atlas
date: 2026-12-25
---

## What happened
A supply-chain backtest forecast next month's share moves at 50.85% over 10,628 calls, with p 0.08.
We asked whether the cause was the market, the data or the method. Five parallel agents answered it:
four read the literature and one ran diagnostics on our data. The diagnostics settled it in an
afternoon.

## The insight
- **Split the null before blaming anything.**
  - **Oracle rate.** Apply the rule to the real future value of the input it forecasts from. For
    us, the oracle rate was 57–58%.
  - **Input forecast.** Measure how well you can forecast that input. For us that was 52.3%.
  - **Combine them.** If (o, q) are those two rates, the combined hit rate is
    2(q−½)(o−½) + ½. Ours predicted 50.4–50.9%, matching what we saw. The coin flip was the
    expected answer, not a bug.
- **A pooled hit rate overcounts evidence.** Calls in the same period share one shock, so cluster
  standard errors by period. Our effective sample fell from 10,628 to about 4,050, and p went from
  0.08 to 0.28.
- **50% is the wrong baseline.** With skewed returns and mostly "+" calls, the no-skill rate was
  47–49%. Compute it for each test.
- **Report what the test can detect.** Give the minimum detectable effect, so a null reads as
  "can't tell", not "no effect".
- **Convert published results to your own metric.** The best published monthly stock-return models
  imply only about 52% directional accuracy. A target above that isn't realistic.
- **Running the work in parallel paid off.** One agent ran our own data and several reviewed the
  literature. The data agent's numbers were the ones that answered the question; the literature
  set the benchmarks.

## Evidence
- `supply-chain-atlas/docs/research/forecasting-edge.md`
- `supply-chain-atlas/docs/research/diagnostics.md`
- `supply-chain-atlas/tools/research/d1_oracle.py`
- `supply-chain-atlas/tools/research/d3_power.py`
