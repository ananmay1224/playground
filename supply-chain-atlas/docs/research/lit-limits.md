# Literature notes: how much forecasting accuracy is achievable, and is 51% bad?

Angle: the limits of return forecasting, and which methods beat them.
Verification key: **V** = checked against the paper's full text or its abstract (fetched);
**P** = partly checked (abstract fragments, search snippets or a secondary source);
**U** = not checked (my memory or an anecdote). Where a number is my own calculation it says "computed".
The arithmetic script is `tools/research/arith.py`.

---

## Findings

### Market efficiency foundations

- **Fama (1970), "Efficient Capital Markets: A Review of Theory and Empirical Work", *Journal of Finance* 25(2).**
  https://www.jstor.org/stable/2325486 (text checked in a scanned copy: https://datagolf.com/static/blogs/fl_bias/fama_1970.pdf).
  The definition: a market is "efficient" when prices always "fully reflect" the information available. The tests come in three
  forms by information set: weak (past prices), semi-strong (all public information), strong (private information too).
  For us, the graph and published commodity prices are public, so our forecasting test is a semi-strong-form test. **V** (definition and the three forms).
- **Fama (1991), "Efficient Capital Markets: II", *Journal of Finance* 46(5), 1575-1617.** https://www.jstor.org/stable/2328565
  Reorganises the field into return predictability, event studies and private information. Its central point is the
  joint-hypothesis problem: any test of efficiency is also a test of a model of expected returns, so "predictability" can always be
  read as a risk premium. **P** (citation and the scope checked; the joint-hypothesis wording comes from a secondary lecture summary, not the paper).
- **Grossman & Stiglitz (1980), "On the Impossibility of Informationally Efficient Markets", *AER* 70(3), 393-408.**
  https://econpapers.repec.org/RePEc:aea:aecrev:v:70:y:1980:i:3:p:393-408
  If information costs money to collect, prices can't fully reflect it, or nobody would pay to collect it. The equilibrium is an
  "equilibrium degree of disequilibrium": prices pass on informed traders' information only partly, and what is left over pays
  for the cost of collecting it. For us, a small residual edge is the *expected* state of affairs, but it goes to whoever has the
  cheapest or most private information, not to someone repackaging free public data. **P** (abstract fragments via search).

### Out-of-sample predictability and economic value

- **Welch & Goyal (2008), "A Comprehensive Look at the Empirical Performance of Equity Premium Prediction", *RFS* 21(4), 1455-1508.**
  https://academic.oup.com/rfs/article-abstract/21/4/1455/1565737
  The standard market-timing predictors (dividend yield, term spread etc.) did poorly both in-sample and out-of-sample for about
  30 years, the models look unstable, and they wouldn't have helped a real-time investor time the market. **V** (abstract).
  Lesson: an in-sample fit (our "explaining, same month" result) says little about out-of-sample forecasting.
- **Campbell & Thompson (2008), "Predicting Excess Stock Returns Out of Sample: Can Anything Beat the Historical Average?", *RFS* 21(4), 1509-1531.**
  https://econpapers.repec.org/RePEc:oup:rfinst:v:21:y:2008:i:4:p:1509-1531 (open copy: https://dash.harvard.edu/handle/1/2622619, blocked to automated fetch)
  With weak sign restrictions on the coefficients and forecasts, many predictors beat the historical mean out of sample. The R²
  is small, but it is economically meaningful for a mean-variance investor. **V** (abstract). The R²-to-gain formula below is my own
  derivation of their argument. **U** for their exact equation and numeric example (I couldn't fetch the full text).
- **Gu, Kelly & Xiu (2020), "Empirical Asset Pricing via Machine Learning", *RFS* 33(5), 2223-2273.**
  https://academic.oup.com/rfs/article/33/5/2223/5758276 (open PDF: https://www.aqr.com/-/media/AQR/Documents/Journal-Articles/Empirical-Asset-Pricing-in-Machine-Learning.pdf)
  This is the benchmark for what is achievable. It covers about 30,000 US stocks from 1957 to 2016, with 900+ predictors.
  Monthly out-of-sample stock-level R² (benchmarked against a zero forecast):
  - OLS with all predictors: **-3.46%**. Three-factor OLS (size, B/M, momentum): **0.16%**. Elastic net: 0.11%. PCR/PLS: 0.26-0.27%.
  - Trees and neural nets: **0.33-0.40%** (NN3 is best at **0.40%**). Deeper nets don't help.
  - Top-1,000 stocks by market cap: trees and nets reach **0.52-0.70%**, so the gains are not just from illiquid small caps.
  - Annual R² is "nearly an order of magnitude larger".
  - Long-short decile portfolios on NN forecasts: **Sharpe 1.35 value-weighted, 2.45 equal-weighted** (OLS-3: 0.61 / 0.83).
    S&P 500 timing: Sharpe 0.77 vs 0.51 buy-and-hold. Monthly turnover is about 110-150%.
  - Benchmarking R² against the historical mean inflates it by about 3 points (OLS-3 shows 3.74% that way). Always benchmark against zero.
  - **They report no sign or hit-rate accuracy.** The implied hit rate is computed below: R² 0.40% gives about **52.0%**, and 0.70% gives about **52.7%**.
  The dominant signals are momentum, liquidity and volatility, which are price-based and not fundamental-graph signals. **V** (full text).

### Multiple testing and data snooping

- **Harvey, Liu & Zhu (2016), "...and the Cross-Section of Expected Returns", *RFS* 29(1), 5-68.**
  https://ideas.repec.org/a/oup/rfinst/v29y2016i1p5-68..html
  Hundreds of claimed factors mean the usual t > 2 bar is far too low. A new factor should clear **t > 3.0**, and "most claimed
  research findings in financial economics are likely false". **V** (abstract). The "316 factors" count is **U**
  (secondary sources say 314 or 316).
- **White (2000), "A Reality Check for Data Snooping", *Econometrica* 68(5), 1097-1126.**
  https://users.ssc.wisc.edu/~bhansen/718/White2000.pdf
  A bootstrap test of the null that *the best of all the models searched* has no predictive edge over a benchmark. It exists
  because a long enough search always turns up some model that looks good. **V** (abstract from the PDF).
- **Bailey & López de Prado (2014), "The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality", *JPM* 40(5), 94-107.**
  https://papers.ssrn.com/abstract=2460551
  The DSR adjusts a backtest Sharpe ratio for the number of trials and for non-normal returns. The expected *maximum* Sharpe over
  many trials is above that of a random trial, so the best backtest's Sharpe must be judged against that maximum. **P** (abstract via search snippet).
- **Hou, Xue & Zhang (2020), "Replicating Anomalies", *RFS* 33(5), 2019-2133.**
  https://ideas.repec.org/a/oup/rfinst/v33y2020i5p2019-2133..html
  Of 452 anomalies, **65%** fail |t| ≥ 1.96 once microcaps are controlled (NYSE breakpoints, value weights), and **82%** fail a
  multiple-testing bar of 2.78. The survivors are much smaller than first reported. **P** (abstract via snippets).
  This matters for us because our universe is 45 *large* listed firms, where most anomalies are weakest.

### Anomaly decay

- **McLean & Pontiff (2016), "Does Academic Research Destroy Stock Return Predictability?", *JF* 71(1), 5-32.**
  https://onlinelibrary.wiley.com/doi/10.1111/jofi.12365 (PDF: https://www.gwern.net/doc/economics/2016-mclean.pdf)
  Across 97 predictors, portfolio returns are **26% lower out-of-sample** (an upper bound on data mining) and **58% lower after
  publication**, which implies **32%** from publication-informed trading. The decline is larger for predictors with high in-sample
  returns. Returns are higher in high-idiosyncratic-risk, illiquid stocks. **V** (abstract from the PDF).

### News and text, including LLMs

- **Tetlock (2007), "Giving Content to Investor Sentiment: The Role of Media in the Stock Market", *JF* 62(3), 1139-1168.**
  https://www.columbia.edu/~pt2238/papers/Tetlock_Media_Sentiment_JF.pdf
  High pessimism in the WSJ's "Abreast of the Market" column predicts downward pressure on the market and then a reversal, and
  extreme pessimism predicts high volume. That fits noise or liquidity trading, not new fundamental information. **P** (abstract via search snippets).
- **Lopez-Lira & Tang (2023, v6 Oct 2025), "Can ChatGPT Forecast Stock Price Movements? Return Predictability and Large Language Models".**
  https://arxiv.org/abs/2304.07619
  Sample: US news headlines from Oct 2021 to May 2024, after the model's knowledge cutoff. GPT-4 scores headlines as good, bad or neutral.
  - The *initial* (non-tradable) reaction is right on **93.3% / 88.8%** of portfolio-days (overnight / intraday news).
  - Tradable next-day **drift**: portfolio-day hit rate **58% / 55%**, mean **34 / 50 bp per day**, gross Sharpe **2.97 / 2.63**.
    Most of it is in the **short leg** (bad news: 26 bp per day, Sharpe 2.01 vs the long leg's 8 bp, Sharpe 0.78), and drift lasts one to two days.
  - Costs: at 10 bp per round trip the Sharpe falls to **1.29** (1.34 with 25% rebalancing). Only very low-cost traders such as market makers can exploit it.
  - **Decay:** Sharpe was **6.54 in 2021Q4, 3.68 in 2022, 2.33 in 2023 and 1.22 in Jan-May 2024**, falling as LLM adoption rose.
  - Stronger in small stocks and negative news. The strategy still works without stocks under $5 or below the NYSE 20th percentile.
  **V** (full text of v6).
  Note that their "hit rate" is the share of *days the long-short portfolio is up*, not the per-headline accuracy. These are very different
  quantities, as shown below.
- **Chen, Kelly & Xiu, "Expected Returns and Large Language Models" (SSRN 2022; revised arXiv Dec 2026).**
  https://arxiv.org/abs/2612.17923 (older SSRN version: https://papers.ssrn.com/abstract=4416687)
  Embeddings of US news from 2004-2026 out of sample. A daily long-short quintile strategy on "regularised interpretable embeddings" has
  gross Sharpe **5.98 equal-weighted vs 1.72 value-weighted**, and about 5.6-5.7 / 1.55-1.63 after factor adjustment. The best **net**
  Sharpe after costs with gradual rebalancing is **1.66** (LLaMA3 off-the-shelf embeddings: 1.02). Sharpe is 6.38 before the model's
  knowledge cutoff and 3.73 after. Continuation **dissipates within one to two days for large firms** and persists a few days for small
  firms. Cash-flow news matters most for next-day returns. **V** (arXiv abstract and HTML, first 100k characters). The older SSRN version's
  claims (e.g. results across international markets) are **U**.
- **Glasserman & Lin (2023), "Assessing Look-Ahead Bias in Stock Return Predictions Generated by GPT Sentiment Analysis".**
  https://arxiv.org/abs/2309.17322
  Anonymised headlines (company names removed) did *better* in-sample. A "distraction effect" from the model's background knowledge
  outweighs look-ahead bias, most of all for large firms. **P** (abstract via search).

### Directly relevant to supply chains (outside my brief, but it sets the benchmark)

- **Cohen & Frazzini (2008), "Economic Links and Predictable Returns", *JF* 63(4), 1977-2011.**
  https://ideas.repec.org/a/bla/jfinan/v63y2008i4p1977-2011.html
  Customer-to-supplier momentum. Buy suppliers whose customers had the best returns last month and short those whose customers had the worst:
  about **1.55% a month** of abnormal return ("over 150 bp"), robust to three factors, own momentum and industry momentum.
  **P** (abstract via search snippets). This was the 1980-2004 era and used thousands of Compustat-disclosed links, mostly smaller
  suppliers. Our 49.7% on four pairs is not a fair test of it. Post-publication decay is **U** (not checked; McLean-Pontiff suggests about 50% erosion).

### Practice: hit rates and ICs

- **Grinold (1989), "The Fundamental Law of Active Management", *JPM*; Grinold & Kahn, *Active Portfolio Management*; Clarke, de Silva & Thorley (2002).**
  Formula as given in CFA material: https://www.cfainstitute.org/-/media/documents/support/programs/cfa/technical-append-to-analysis-of-active-portfolio-mgmt.pdf
  IR ≈ IC × TC × √BR. IC is the forecast-return correlation, TC the transfer coefficient (how much of the signal reaches the
  weights), and BR the number of *independent* bets per year. Correlated bets shrink effective breadth. **P** (secondary and CFA sources).
- **Ye (2008), "How Variation in Signal Quality Affects Performance", *FAJ* 64(4), 48-61.** https://ideas.repec.org/a/taf/ufajxx/v64y2008i4p48-61.html
  Month-to-month variation in IC is itself a source of active risk. In practice IR ≈ mean(IC_t) / sd(IC_t) × √12, which handles
  within-month correlation automatically. **V** (abstract).
- **Typical ICs:** practitioner sources put realised ICs around **0.02-0.10**, with 0.05 already "good". **P/U** (secondary
  sources such as https://www.fe.training/free-resources/portfolio-management/information-coefficient-ic/; not traced to Grinold-Kahn's text).
- **Renaissance "right 50.75% of the time":** attributed to Robert Mercer in Zuckerman, *The Man Who Solved the Market* (2019):
  "We're right 50.75 percent of the time ... but we're 100 percent right 50.75 percent of the time. You can make billions that way."
  **Anecdote.** Quoted secondhand in excerpts and reviews (e.g. https://www.goodreads.com/notes/46025922-the-man-who-solved-the-market/88044824-alok-kejriwal?page=6).
  It is not a disclosed statistic. It illustrates a small edge over a huge number of short-horizon trades, not a monthly hit rate.

---

## The arithmetic

All numbers below are computed (`tools/research/arith.py`). A Monte Carlo check of the arcsine formula agreed: 0.5100 simulated vs 0.5096 at ρ = 0.03.

### 1. Hit rate ↔ IC ↔ R²

If the forecast and the return are jointly normal with correlation ρ (the IC), the share of sign calls that are right is
**p = ½ + arcsin(ρ)/π ≈ ½ + ρ/π**, so **ρ ≈ π(p − ½)**. For a linear forecast, R² ≈ ρ².

| Hit rate | Implied IC (continuous) | Sign-sign correlation (2p−1) | R² |
|---|---|---|---|
| 50.85% (our forecast) | 0.027 | 0.017 | 0.07% |
| 51.0% | 0.031 | 0.020 | 0.10% |
| 51.9% (ours, after >10% moves) | 0.060 | 0.038 | 0.36% |
| 52.0% | 0.063 | 0.040 | 0.39% |
| 52.7% (GKX's best, large caps) | 0.084 | 0.054 | 0.70% |
| 55% | 0.156 | 0.100 | 2.4% |

Going the other way, GKX's monthly R² of 0.16% (three-factor OLS) implies a 51.3% hit rate, 0.40% (NN3, all stocks) implies **52.0%**,
and 0.70% (best, top-1,000) implies **52.7%**. **The best published ML model on 900+ signals implies only about 52-52.7% monthly
directional accuracy.** Our 50.85% equals an IC of about 0.027, half to a third of that, and in the range practitioners call "weak but nonzero".
(Caveat: GKX's R² pools time-series and cross-sectional variation, so the mapping is approximate.)

Converting a continuous signal to a sign throws information away. A ±1 position on sign(signal) has correlation **ρ·√(2/π) ≈ 0.80ρ**
with the return, so it keeps 80% of the IC (64% of the R²). The sign-to-sign agreement is only about 0.64ρ.

### 2. IC → Sharpe (fundamental law)

IR (annual) ≈ IC × TC × √(12 × N_eff). Take 45 stocks, monthly calls, IC = 0.027 (our hit rate) and TC = 0.8 (sign-only weights):

| Effective independent bets per month | IR | Years of data needed for t = 2 (= (2/IR)²) |
|---|---|---|
| 45 (all independent) | 0.50 | 16 |
| 20 | 0.33 | 36 |
| 10 | 0.24 | 71 |
| 5 | 0.17 | 143 |

Effective breadth is N_eff = N / (1 + (N−1)ρ̄). With 45 names and average residual correlation ρ̄ = 0.05, N_eff = 14. With ρ̄ = 0.10,
N_eff = 8. Our placebo pairs come out significant 18% of the time instead of 5%, which shows ρ̄ is well above zero. So **even if the
50.85% is real, it's worth an IR of about 0.2-0.35 and would take decades to prove.** For a "good" IC of 0.05 at N_eff ≈ 10, IR is about 0.45-0.55.
Reality check: plugging GKX's IC of about 0.063 and thousands of stocks into the law predicts IR above 10, but they realise 1.35 value-weighted.
In practice the law overstates by a lot (correlated bets, decile-sort TC, unstable IC). Treat these IRs as upper bounds.

The simplest per-bet version: a ±1 bet that wins with probability p has Sharpe ≈ 2p − 1 per bet, or about ρ√(2/π) for normal returns.
For N independent bets a year, SR ≈ (2p−1)√N. At 51% and 540 independent bets that is 0.02 × 23 = 0.46. At 52% it is 0.93.
Those calls have to really be independent, which ours are not.

**Campbell-Thompson style market timing (computed, my derivation).** A mean-variance investor who uses a predictor with monthly R²
raises their squared Sharpe from S² to (S² + R²)/(1 − R²). The proportional gain in expected return is ≈ (1 + R²/S²)/(1 − R²) − 1 ≈ R²/S².
With an annual market Sharpe of 0.4 (monthly S² ≈ 0.013), a monthly R² of 0.5% raises the expected return by about **38%**, and the
annual Sharpe goes from 0.40 to 0.47. **The benchmark is R² against S², not R² against 1.** An R² of 0.5% is "big" because a single
month's Sharpe is tiny.

### 3. Per-call hit rate vs portfolio hit rate (don't mix these up)

For a portfolio with per-period Sharpe s, P(period return > 0) ≈ Φ(s). Lopez-Lira-Tang's gross Sharpe of 2.97 gives a daily s of 0.187
and **Φ = 57.4%**, which matches their reported 58% portfolio-day hit rate. A monthly strategy with an annual Sharpe of 1.0 is up 61% of
months, and one with Sharpe 0.5 is up 56%. **"55-58%" in papers is usually a portfolio-period hit rate. The underlying per-stock
call accuracy is much closer to 50-52%.**

### 4. How many calls to tell 52% from 50%?

Binomial, two-sided 5%:
- With calls independent: about **2,400** calls for a 50%-power result (52% sits exactly at the significance bar) and about **4,900** for 80% power.
  Telling 51% from 50% takes about 9,600 calls (50% power) or 19,600 (80% power).
- **Clustering by month.** Calls in the same month share the commodity shock. Design effect: deff = 1 + (m − 1)·ICC, where m is the
  number of calls per month. The brief has 10,628 calls over about 57 links, so m ≈ 57. If two same-sign calls have returns correlated
  at ρ_r, their hit indicators correlate at about (2/π)·arcsin(ρ_r): 0.06 for ρ_r = 0.1 and 0.13 for ρ_r = 0.2.

| ICC between same-month calls | deff (m = 57) | Calls for 80% power at 52% | Months needed |
|---|---|---|---|
| 0.01 | 1.6 | ~7,600 | ~134 |
| 0.02 | 2.1 | ~10,400 | ~182 |
| 0.05 | 3.8 | ~18,600 | ~326 |
| 0.10 | 6.6 | ~32,300 | ~567 |

- **Our own p-value.** 50.85% of 10,628 gives z = 1.75, two-sided p ≈ 0.08, *assuming independence* (that matches the brief). At deff = 2
  it is z = 1.24 (p = 0.22). At deff = 4 it is z = 0.88 (p = 0.38). **The reported p = 0.08 overstates the evidence.** The right test
  works month by month: take a monthly IC or hit rate, then a t-test across about 186 monthly values, or cluster standard errors by month.
- Rule of thumb: what limits the test is the number of *months* (about 186-300 here), not calls. Each month is roughly one draw of the
  commodity factor.

---

## What this means for us

1. **51% is not, on its face, bad. It's in the range where real edges live**, but it is indistinguishable from 50% with our sample.
   The best published ML (GKX) implies about 52-52.7% monthly accuracy using 900+ signals on 30,000 stocks. A single
   structural sign rule on 45 large caps reaching 50.85% is about what an honest weak signal looks like. It is not evidence of
   a strong one, and not evidence of none.
2. **Our test can't settle the question.** To tell 52% from 50% at 80% power we'd need about 5,000 *independent* calls. With
   month-clustering that is about 10,000-30,000 calls, or 180-570 months. We have about 186 months, and the true IC is probably under
   0.05, so the forecasting test was underpowered from the start. Our p = 0.08 is optimistic once clustering is counted.
3. **The edges that survive in the literature are short-horizon (days), in small or illiquid stocks, on the short side, and decaying**
   (Lopez-Lira-Tang: Sharpe from 6.5 to 1.2 in about 2.5 years; Chen-Kelly-Xiu: large-firm continuation gone within one to two days;
   McLean-Pontiff: −58% after publication; Hou-Xue-Zhang: 65% of anomalies vanish without microcaps). Our setup is the reverse:
   monthly, large caps, public commodity prices. That is exactly where the literature says edges are smallest.
4. **Monthly-average commodity prices are a slow, public, stale signal.** Our own finding that "shares lead the monthly-average price by
   about a month" is the market telling us it has already priced the commodity move, as semi-strong efficiency predicts.
5. **Multiple testing.** We've run several designs (forecast, big moves, supplier lead, event days 0-5, drift days 2-20, direct-hit drift).
   The 55.2% drift result and the 19/30 direct-hit result need a White-style or deflated-Sharpe correction and a t > 3 bar (HLZ) before
   we believe them. Pre-registering future events, as we already do, is the right move.

## Technique changes worth trying (ordered by expected payoff)

1. **Score with a monthly IC and a clustered t-statistic, not a pooled hit rate.** Compute the cross-sectional rank IC each month and
   report mean/sd × √T. That fixes the inflated p-value and is the measure that maps to Sharpe. (Cheap, no new data.)
2. **Use continuous signals, not sign rules.** Weight by exposure × commodity surprise, for example revenue share or cost share × the
   log price change, so big moves and heavily exposed firms count more. Sign-only throws away about 20% of the IC and treats a 1%
   price wiggle like a 30% shock. Our "51.9% after >10% moves" already hints at this.
3. **Rank across firms instead of making time-series sign calls.** Each month, go long the firms the graph says gain and short those
   it says lose, which is market-neutral and commodity-factor-neutral. That removes the common commodity-cycle factor that makes 18% of
   placebos "significant", and so raises effective breadth (N_eff) and power.
4. **Neutralise factors properly.** Regress out the market *and* an industry or commodity-cycle factor (for example an equal-weighted
   basket of the seven industries' stocks, or the GSCI) and momentum before scoring. The excess placebo significance says the
   market index alone leaves a lot behind.
5. **Use surprises, not levels or monthly averages.** Use futures moves (daily, tradable, timely) rather than World Bank monthly
   averages, and measure surprise against what was expected (for example the futures curve) rather than the raw change.
6. **Shorter horizons around events.** The literature's surviving edges are one to five days after information arrives. Our event
   windows are the right shape, but n = 271 or 241 is far too small (see the sample-size table). They need about 1,000+ reactions to see 55%.
7. **Combine many weak signals.** The graph exposure, a customer-momentum signal (Cohen-Frazzini, on a larger link set), news or text
   on shocks, and futures-curve moves combined (PCR/PLS or an elastic net, per GKX) beat any single rule. Each one alone will look like 50.x%.
8. **Correct for searching.** Keep a log of every design tried and apply the deflated Sharpe ratio or White's reality check to the best one.

## Verdict

The literature most strongly supports **explanation (2), blocked by our data**, with a large element of **(3), techniques**, and
**(1), efficiency**, as the backdrop that sets the ceiling, not as a proof that the edge is zero.

- **(1) Efficiency (moderate support).** Semi-strong efficiency plus Grossman-Stiglitz predict that a free, public, monthly signal on large
  caps should be worth almost nothing. Shares leading the monthly commodity average is direct evidence the market already has it. But
  efficiency doesn't say *zero*. GKX, Cohen-Frazzini and the LLM papers show residual edges of IC 0.03-0.08, just in places we aren't looking.
- **(2) Data (strong support).** A genuinely good signal here would be right about 52% of the time. Telling that from 50% takes about
  10,000-30,000 clustered calls, or 15-50 years of months, and our effective breadth is cut by the common commodity factor. Our 50.85%
  (implied IC 0.027) is *statistically consistent with both* "no edge" and "a weak, real edge". The experiment can't separate them.
  Four supplier pairs and 44 events are far below what the customer-momentum and news-event literature uses (thousands).
- **(3) Techniques (strong support as the fixable part).** Sign-only rules, pooled hit rates with independence-based p-values, no
  commodity-factor neutralisation, and monthly-average prices each cost power or IC, and all are fixable without new data.

Bottom line: **51% is not bad. It is about what a weak honest signal looks like, and our test is too small to tell it from 50%.** Before
calling the edge "unattainable", switch to continuous, cross-sectionally ranked, factor-neutralised signals scored by monthly IC with
clustered errors. Expect at best an IC of about 0.03-0.05 (IR about 0.2-0.5 on 45 names), and a decade or more of data to confirm it.
