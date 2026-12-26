# Why the atlas can't forecast share prices

Research note, 2026-12-25, prices to 2026-11. It answers: is a forecasting edge from
supply-chain structure (1) inherently out of reach, (2) blocked by our data, or (3)
blocked by our techniques? It draws on four literature reviews and one set of diagnostics
on our own data, all in this folder (see [README.md](README.md)).

## The answer

**Mostly (1), with (2) making it impossible to see what little is left. (3) is real but
only worth tenths of a point.**

- **The signal is already in the price.** Our forecast uses last month's published
  commodity move. Shares have already priced it by the time we make the call. Against the
  move that matters, next month's commodity change, last month's move is right only
  52.3% of the time.
- **Even perfect foresight wouldn't help much.** If we knew next month's commodity move in
  advance, the graph's sign rule would call the share direction right 57–58% of the time:
  61% for sellers, 53% for buyers, 50% for gas. Commodities explain only a small part of a
  company's monthly share moves.
- **The two combine to about a coin flip.** A 52.3% commodity call times a 57–58% mapping
  predicts a hit rate of 50.4–50.9%. We observed 50.2–50.85%. The coin flip is what you'd
  expect from the parts, not a sign that something is broken.
- **Our tests can't see effects that small.** Once calls in the same month are treated as
  correlated, the forecast test can only detect hit rates of 52.2% or more. The event and
  drift tests need 63–65%. The best published machine-learning model, with 900+ signals
  on 30,000 stocks, implies only about 52–52.7%.
- **Better techniques help at the margin.** Daily futures instead of monthly averages, a
  commodity factor, and continuous signals instead of signs each moved the forecast by
  0.1–0.5 points. They are needed to measure correctly but won't create an edge.

So it isn't unsolvable in principle. Markets leave edges where information is costly,
private or fast (Grossman & Stiglitz 1980). But for **free public data, monthly horizons and
large, widely followed companies**, which is exactly our setup, the literature and our
own numbers agree: the edge is near zero and too small to measure.

The atlas explains share moves well (51 of 57 link signs right, every seller with what it
sells). That is a statement about **exposure**, which is what the scenario page uses. It
is not a statement about forecasting.

## What we tested, and what it really says

| Test | Result | Corrected reading |
|---|---|---|
| Next month from published prices (`forecast-v1`) | 50.85% of 10,628 calls, p 0.08 | Calls in the same month share one commodity move: about 4,050 effective calls, so **p ≈ 0.28**. Detectable: ≥ 52.2%. |
| Same, after > 10% price moves | 51.9% | Not significant once clustered |
| Supplier → customer lead | 49.7% of 1,052 | Detectable: ≥ about 53%. The literature's effect is about 51.6% before publication and about 50.6% after. |
| Event study, days 0–5 | 48.7% of 271 | The no-skill baseline is **47.1%**, not 50%: abnormal returns skew negative and 72% of calls are "+". Detectable: ≥ 63%. |
| Indirect drift, days 2–20 | 55.2% of 241, mean −0.3% | No-skill baseline 49.0%. Detectable: ≥ 65%, or a 3.5% signed mean. |
| Explaining (same month) | 51/57 signs right, 18% placebos significant | The t-stats are honest: shifting each series by ±48 months gives 6.6–7.4%. Of the excess, a commodity factor removes part (18.4% → 14.7%). The rest is real economic links the graph doesn't have yet, e.g. potash makers against crop prices (60% significant). |

## The three explanations, weighed

### 1. Efficiency: strong for what we tried

- **Shocks are priced in minutes to a day.**
  - EIA crude inventory news is absorbed in oil futures within about 25 minutes, USDA
    crop reports in corn within about 10 (Geman & Li 2018; Lehecka et al. 2014).
  - Large stocks react to TV analyst reports within seconds to a minute (Busse & Green 2002).
  - Order-flow predictability on NYSE stocks shrank from 30 minutes in 1996 to 5 by 2002
    (Chordia, Roll & Subrahmanyam 2005).
  - Potash mine accidents are priced in the first two days (Kowalewski & Śpiewanowski 2020).
- **Commodity prices are close to a random walk at one month.**
  - Futures don't beat a no-change forecast, metals least of all (Alquist & Kilian 2010;
    Chinn & Coibion 2014).
  - Only structural models built on inventories and output help, for oil, at short
    horizons (Baumeister & Kilian 2012).
- **The edges that did exist have decayed.**
  - **Published anomalies:** returns are 58% lower after publication on average (McLean &
    Pontiff 2016).
  - **Customer momentum** (Cohen & Frazzini 2008): 1.58% a month value-weighted in
    1981–2004. It replicates at about half that (Hou, Xue & Zhang 2020), and is
    insignificant value-weighted after 2005 (Pinchuk, preprint). Shared-analyst momentum
    absorbs it (Ali & Hirshleifer 2020).
  - **Post-earnings drift** is gone outside microcaps (Martineau 2022).
  - **LLM headline trading:** the Sharpe ratio fell from 6.5 to 1.2 within about 2.5 years
    (Lopez-Lira & Tang).
- **Our own sign of efficiency.** Shares lead the monthly-average commodity price by about
  a month.

### 2. Data: strong as the reason we can't tell a small edge from none

- **Positive results needed samples hundreds of times ours.**
  - Cohen & Frazzini used 11,484 supplier–customer pairs over 288 months. Even so, their
    second half reached only t ≈ 2.
  - Barrot & Sauvagnat (2016) needed 1,082 firm-disaster events to get t ≈ 2 on a −1.1%
    customer effect. Almost all of it fell within ±10 trading days, with no drift after.
  - We have 4 pairs, about 45 companies and 44 events.
- **Months, not calls, set the limit.** Each month is roughly one draw of the commodity
  cycle, and we have about 186 of them. Telling 52% from 50% at 80% power takes
  10,000–32,000 calls with realistic clustering, or 180–570 months.
- **Our prices are the wrong instrument for timing.** World Bank monthly averages blur
  the window of a few days to six weeks where the documented commodity-to-stock lags
  sit (Driesprong et al. 2008; Valcarcel et al. 2017).
- **The data edges that worked were private and timed before scheduled releases.**
  - Satellite parking-lot counts earned about 4–5% over three days around earnings,
    2011–2017 (Katona et al. 2025).
  - Satellite oil-tank readings left the weekly EIA release with no surprise for the market
    except in cloudy weeks (Mukherjee et al. 2021).
  - Once such data is sold widely, prices absorb it before the release (Zhu 2019). Free
    public data won't recreate those edges.

### 3. Technique: needed for honest measurement, not a source of edge

Each item below is a real flaw. None comes close to explaining the coin flip.

- **Sign-only rules throw away information.** Converting a continuous signal to a sign
  keeps about 80% of its information coefficient. Weighting by the size of the move did
  show something:
  - pooled information coefficient 0.038 (t 2.4), regression slope t 3.2
  - mostly potash, and the World Bank potash series is a staircase until 2019, which
    makes look-ahead likely
  - month by month across companies, the information coefficient is 0.020 (t 1.3)
- **No commodity factor.** Adding one cut the placebo rate from 18.4% to 14.7% but moved
  the forecast only 0.3 points.
- **A fixed sign per link.** The stock response to a commodity move depends on whether
  demand or supply drove it (Kilian & Park 2009; Ready 2018), on the business cycle
  (Jacobsen et al. 2019), and on hedging (Tufano 1998; Jin & Jorion 2006). Competitors
  hit only 44% of the time, because contagion often beats competitive gain (Lang & Stulz
  1992; the potash accidents).
- **Pooled hit rates with independence p-values.** These overstate the evidence. The
  standard is a month-by-month information coefficient with clustered errors, judged at
  t > 3 after many tries (Harvey, Liu & Zhu 2016).

## Corrections to our own reporting

The diagnostics found no bug that pushes results toward 50%. They did find claims we made
that overstate the evidence:

- **p = 0.08 for the forecast is really about 0.28.** The test treated calls in the same
  month as independent.
- **Event and drift hit rates should be read against 47.1% and 49.0%, not 50%.**
- **Two sources of look-ahead push results up, not down:**
  - BLS egg averages come out mid-month, after the call. Using the month actually
    published by then takes eggs from 52.8% to 50.8%.
  - The World Bank file is one 2026-11 vintage, and potash looks back-filled before 2019.
- **The "+2.7% drift for directly hit firms" is small next to their day 0–5 move.** Over
  days 0–5 their mean signed move is +6.3% (t 1.8). The sign rate hides big moves. This
  is still only a hypothesis.

## Where an edge could still exist

Ranked by how plausible each is for this project. None is likely to be large.

1. **Directly hit companies keep moving after the shock (`drift-v2`, #66).** This fits
   Hendricks & Singhal's long-run underreaction after supply glitches (2005: −10% over the
   following year, 1989–2000). Detecting 2–3% needs about 100+ new events, so scoring it
   live as shocks arrive is the right approach.
2. **A continuous signal from sellers.** The idea: sign × size of the price move, factor
   neutral, ranked across companies each month. Register it now and score it only on
   months after today, with potash checked against archived World Bank vintages first.
3. **Breadth from free customer disclosures.** 10-Ks name every customer above 10% of
   sales, which is the same source Compustat's customer file comes from. Scripting it over
   EDGAR could give thousands of links. The literature says the effect left after 2005 is
   about 50.6% per call, so this would take decades of months to confirm. Worth it only
   for exposure, not for trading.
4. **Speed (#61).** Linked firms in the first hour after a futures move. Futures absorb news
   in 10–25 minutes and large stocks in seconds to 30 minutes, so the window is real but
   belongs to fast traders, not a daily-close tool.
5. **Low-attention targets.** Small or foreign-listed suppliers, firms with no shared
   analysts, and two-step links. This is where the literature says slow diffusion
   survives. Our universe is the opposite: large, widely followed firms.

## What to do with this

- **Keep the atlas as an exposure and explanation tool.** That is where it is demonstrably
  right.
- **Fix the measurement** so every backtest number is honest:
  - clustered errors
  - correct baselines
  - publication-lag-safe series
  - a commodity factor
- **Score forecasting ideas only on new data.** Register them first, log every design tried,
  and require t > 3. `drift-v2` and the seller signal above are the two candidates.
- **Don't chase forecasting with more tweaks on this sample.** Every extra design we try
  raises the bar the best one has to clear (White 2000; Bailey & López de Prado 2014).

## Sources

The four literature notes hold every paper, its URL, the numbers used here, and whether
each was checked against the paper itself:

- [lit-links.md](lit-links.md): economic links between firms and return predictability
- [lit-events.md](lit-events.md): how fast shocks are priced, drift, and event-study power
- [lit-commodities.md](lit-commodities.md): commodity forecastability, commodity-to-stock
  lags, and alternative data
- [lit-limits.md](lit-limits.md): what accuracy is achievable, and the arithmetic linking
  hit rate, information coefficient, Sharpe ratio and sample size

[diagnostics.md](diagnostics.md) has the tests on our own data. The scripts behind it are
in `tools/research/`.
