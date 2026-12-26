# Backtests against share prices

## What it is

Checks of the graph against markets. The first one, **price links**, asks: for each
listed company and each price in the store, does the graph say which way the shares
should move with that price? The graph predicts a sign without seeing any price. Then
monthly returns measure the actual loading and grade it. Event studies (shares in the
days after a dated shock) come next and will follow the same rules. The question is
#46; this doc is how we answer it.

```sh
.venv/bin/python tools/prices.py shares        # local share prices first
.venv/bin/python -m atlas links                # predicted links, graded, with a score
.venv/bin/python -m atlas links --all          # also the placebo pairs
.venv/bin/python -m atlas links --write        # web/backtest.js for backtest.html
```

## Schema

### `LinkPrediction` (from `predict_links`, which reads only the graph)

| field | meaning |
|---|---|
| `company` | a listed company (or a subsidiary's listed parent: `listed_owner`) |
| `series` | a price series id ([prices.md](prices.md)) |
| `sign` | `+1`, `-1`, or `0` |
| `role` | `sells` (+), `buys` (−), or `mixed` (both, so 0); empty for no link (`LINK_ROLES`) |
| `depth` | 0 for what it sells; 1 for an input; 2 for an input's input (`MAX_DEPTH`) |
| `via` | the materials from the priced one to what the company makes |
| `sites` | the company's sites the price applies to |

### `LinkResult` (from `test_links`)

| field | meaning |
|---|---|
| `prediction` | the `LinkPrediction` graded |
| `listing` | `MIC:ticker` of the primary listing used |
| `verdict` | one of `confirmed`, `contradicted`, `unclear`, `quiet`, `spurious`, `too_short` (`LINK_VERDICTS`) |
| `loading` | % move in the shares per 1% move in the price (log on log) |
| `se`, `t` | Newey-West standard error and t statistic of the loading |
| `n` | months used |
| `r2_market`, `r2` | share of monthly variance explained by the market alone, and with the price |
| `start`, `end` | first and last month used |
| `lags` | timing, from `lag_profile`: one `{lag, coef, se, t}` per month offset in `LAG_MONTHS` (−3 to +3) |

`score` sums the results up; `to_json`, `tag_chains` and `page_payload` shape them for the page.

### `EventPrediction` and `EventResult` (event studies)

| field | meaning |
|---|---|
| `company` | a listed company |
| `role` | one of `hit`, `competitor`, `buyer` (`EVENT_ROLES`) |
| `sign` | hit −1, competitor +1, buyer −1 |
| `materials` | the materials hit that link the company to the event |
| `prediction` | the `EventPrediction` graded |
| `listing` | `MIC:ticker` |
| `verdict` | as for links, on the move over days 0 to `EVENT_TEST_DAYS` |
| `day0` | the first trading day on or after the event's start |
| `path` | `[trading day, cumulative move]` over `EVENT_WINDOW`, measured from the close before day 0 |
| `car_0_1`, `car_0_5`, `car_0_20` | cumulative abnormal return over days 0–1, 0–5 and 0–20 |
| `t` | `car_0_5` over its standard error from the estimation window |
| `peak_day`, `peak` | the day in 0–5 with the largest one-day move, and that move |
| `car_2_20` | the move over days 2–20: what a trade at day 1's close would catch |
| `fut_0_1` | the material's futures move over days 0–1, when there's a future |
| `drift_sign` | the drift rule's call for days 2–20 |

## The rule (`LINK_RULE`, now `links-v2`)

For every visible production site whose company is listed (or has a listed parent):

1. If a series prices the site's material and its `region` covers the site's country,
   the company **sells** it: predict **+**.
2. If a series prices one of the material's inputs, or an input's input (`input_of`
   edges, utilities skipped), and covers the site's country, the company **buys** it:
   predict **−**.
   A material with no price series of its own sells at its output's price (v2): a
   copper mine's concentrate at the copper price, a bauxite mine at aluminium's.
3. A company that both sells and buys a priced material gets 0 (`mixed`). Every other
   pair of listed company and series gets 0 and becomes a **placebo**.

v1 to v2 (2026-12-24): with the metals added, v1 gave miners no prediction for the copper
price, so every miner-and-copper pair counted as a placebo and the placebo rate jumped
to 20%. The fix is structural, but it was made after seeing that run, which the
results below say.

## The test

For each pair, monthly from `START` (2005-01) or the listing's first full month:

    r_stock(t) = a + b·r_market(t) + g0·Δp(t) + g1·Δp(t+1) + e

The market is the exchange's own index. The **loading** is `g0 + g1`, its error the
Newey-West (`HAC_LAGS` = 3) error of the sum, from `ols_hac` in `link_regression`.
`verdict`: `confirmed` if the loading has the predicted sign and |t| ≥ 2
(`T_CUTOFF`), `contradicted` if the opposite sign at |t| ≥ 2, `unclear` otherwise.
Placebos are `quiet` or `spurious`. Fewer than `MIN_MONTHS` (36) is `too_short`.

## Decisions

- **Signs come from the graph, before any price is read.** `predict_links` takes the
  graph and the series' metadata, never their points. A rule change bumps
  `LINK_RULE`, so results from different rules aren't compared as if they were one
  (#49).
- **Sign, not size.** The graph has no revenue or cost shares yet, so it can't say how
  big a loading should be, only which way. Sizes come once cost shares are on
  `input_of` edges and sites carry capacity (#51).
- **The loading spans this month and the next.** Commodity prices here are monthly
  averages, and an average straddles the month-end close of a share price. In a pilot,
  Cal-Maine's shares lined up with *next* month's egg average (t ≈ 6) and not with this
  month's (t ≈ 0.5). Testing one lag would mean choosing it after seeing the data;
  summing both is fixed in advance. This is a test of co-movement, not a forecast:
  using t+1 is fine because nothing is being predicted ahead of time.
- **Only the market comes out, not the sector.** A sector index (fertiliser makers,
  bakers) is itself driven by the commodity, so taking it out would remove the very
  signal being tested. For event studies, where the question is "this company against
  its peers", the sector does come out.
- **Placebos keep the t statistics honest.** With 17 predicted pairs and about 190
  unlinked ones, the share of unlinked pairs with |t| ≥ 2 shows how often noise passes
  the bar. It should be about 5%. If it's higher, every "confirmed" is weaker than it
  looks.
- **A naive baseline to beat.** "Every loading is positive" (shares and commodities
  both rise with the economy) is scored on the same pairs. The graph's signs have to
  beat it, or the rule adds nothing.
- **Today's graph, over the whole window.** The sites behind these companies are cited
  to 2025–2026 filings and current Wikipedia revisions, so an `--as-of` graph for 2010
  wouldn't see them. Plant geography changes slowly, so the test uses the graph as
  recorded now (`Atlas(ds)`, every site ever valid) and the page says so. Sites that
  closed mid-window (CF's Billingham, 2023) still count for the whole period. (#26)
- **Simple industries first.** Chips move with product cycles and investor sentiment,
  so the first chains are commodities where one price drives a company's margin:
  nitrogen fertiliser (gas in, urea out), eggs, and bakers buying wheat. The same
  code runs on the chipmakers, which today serve mostly as placebos (none of the
  current price series is in their chain).

## Timing

Two questions about lags, answered at two speeds.

- **Price to shares (monthly).** `lag_profile` regresses the monthly share return on
  the market and on the price change at every offset from 3 months before to 3 after,
  all at once. It describes timing; the verdict stays with the loading registered
  above. First result: for every strong link the largest coefficient is at +1 (CF and
  urea t 5.8, Cal-Maine and eggs t 4.9, Yara and urea t 3.6). The shares move about a
  month before the monthly average price shows it. That's mostly the data: an average
  trails the daily price by about half a month, and retail eggs trail wholesale by
  weeks. Monthly data can't resolve anything finer than "within about a month, market
  first". With 7 offsets per pair, an isolated |t| > 2 at −3 is likely noise.
- **News to shares (daily), rule `EVENT_RULE` (`events-v1`).** For each event, `predict_event` runs
  `impact()` on the graph as known on the start date and lists the listed companies it
  hit (−), listed producers of the same materials that weren't hit (+: prices rise and
  they sell more) and listed makers of what uses the material (−). `event_study`
  fits a market model on trading days −250 to −30 (`ESTIMATION`) and reports daily
  abnormal returns over −5 to +20 (`EVENT_WINDOW`); `test_event` grades them and
  `event_payload` writes them for the page. First result: nothing moved
  clearly as predicted. Where shares moved, they moved on day 0. Intel fell 8.7% on the
  day of the Hualien quake, but that was its own foundry-loss disclosure the evening
  before: with three events, other news can't be told apart from the event. Micron
  rose 4% on day 0 despite being hit, presumably on expected memory price rises (the
  same second-order effect as CF, #51).

## Forecasts: could you have traded on it?

The link test is about explaining: knowing which way a price moved this month, did the
shares move the predicted way? `forecast_link` asks the trading question instead
(`FORECAST_RULE` = `forecast-v1`, fixed before it was run). At the end of each month,
take the commodity's published price change, multiply its direction by the predicted
sign, and call whether the shares will beat their market next month. The stock's
market beta comes from the `FORECAST_BETA_MONTHS` (60) before each call only, so
nothing later leaks in. `forecast_links` totals the calls and also scores only the
months after a price move larger than `FORECAST_BIG_MOVE` (10%).

First result (prices to 2026-11): **51.3% of 2,831 calls right** (p = 0.16 against a
coin flip), 51.1% after big price moves. Event calls (days 0–5 after each past shock)
got the direction right for 11 of 24 companies. Looking back the graph explains
direction (12 of 17); looking ahead it has no edge. That fits the timing results:
markets price the information before the monthly data shows it, and on the day of
the news. The page shows the three numbers side by side so explaining isn't mistaken
for predicting.

Where an edge could still exist, and what tests it:

- **Slow second-order links**, `PARTNER_RULE` (`partners-v1`). Investors have been
  found slow to pass news along a supply link (Cohen and Frazzini 2008), so a
  customer's share move this month should predict its supplier's next month (sign +).
  `partner_forecasts` takes every `supplies` link between two listed companies,
  computes each company's monthly move beyond its market with `abnormal_monthly`
  (beta from the 60 months before), and runs `lead_test` in both `PARTNER_DIRECTIONS`
  (the reverse with no predicted sign). Every unlinked ordered pair is a placebo.
  Customer links come from 10-K major-customer disclosures (Cal-Maine and Walmart
  30.0%, Flowers Foods and Walmart 21.5%, Vital Farms and UNFI 22%, Vital Farms and
  Kroger). First result: **49.7% of 1,052 calls** across 4 pairs, none clear; 7.8% of
  592 placebos look linked. Vital Farms listed in 2020, so its pairs are too short
  after the 60-month beta window. Four pairs is too few to see an effect of the size
  in the literature; it needs dozens. (#60)
- **Speed.** How many minutes after the news shares move, against how fast
  ingestion can name the exposed companies. `tools/prices.py intraday` records bars
  for events recent enough (1-minute for about 30 days, 5-minute for 60, hourly for
  730); none of today's events is, so it has to run as new events arrive. (#61)

## Second-order drift (`DRIFT_RULE` = `drift-v1`)

The forecasts above failed because markets price public information first. What the
graph knows that a headline doesn't is the indirect chain: a competitor's windfall, a
buyer's cost. Both of our misses (CF and European gas, Micron after the quake) were
exactly that. So, fixed before running: after a shock, do indirectly exposed companies
keep drifting while directly hit ones move on day 0?

- The trade is placed at the close of day 1, when the event and the first futures
  reaction are known, and held over days 2–20 (`car_2_20`).
- Hit companies are called down. Competitors and buyers are called by role (+, −)
  times the direction of the material's future over days 0–1 (`futures_move`,
  `drift_call`): if the price didn't rise there's no windfall to expect. A material
  with no future borrows the one for what it's made into (`priced_by`: mines hit copper
  concentrate, priced by copper; bauxite and alumina by aluminium). Materials with no
  future either way use the role alone.
- `drift_test` scores indirect companies (hit rate, and the signed mean move averaged
  within each event first, with t across events), shows hit companies separately, and
  runs the same rule on dates `DRIFT_PLACEBO_OFFSETS` trading days before each event.
- Daily futures come from Yahoo (`tools/prices.py futures`, local only, read by
  `futures_prices`): copper, aluminium, coffee, natural gas, wheat, maize, soybeans,
  soybean meal. Cocoa has no continuous series on Yahoo.

It needs many shocks per industry, so copper, aluminium, potash, coffee and cocoa are
being added with event catalogues. With the three chip events alone: 12 of 21 indirect
calls right (2 events), 47% on placebo dates. Too few to read.

## On the page

`backtest.html?view=links` tells each pair as a story in plain words, not as
statistics: what the graph predicts and why (from the company's sites and the recipe
path), what happened ("in months when urea rose 10%, CF's shares rose about 3.5% more
than the US market"), and a verdict (`Clear match`, `Clear miss`, `Too close to call`
for confirmed, contradicted and unclear). The loading, t and R² sit under "For the
curious". Every control and number that needs it has an ⓘ (`AT.info` in
`web/common.js`), which shows on hover, keyboard focus or tap. The commodity price
history is charted because it's republishable; share prices never are. The
"Can we trust this?" panel puts the placebo rate next to the 5% that chance alone
would give.

The same results, read the other way round, drive the scenario page
(`scenario.html`): measured loadings become exposures you can push a price move
through. See [scenarios.md](scenarios.md).

## First results (2026-12-24, `links-v1`, prices to 2026-11)

17 predicted pairs. The sign was right in 12 (p = 0.14 against a coin flip);
"always +" gets 9. 5 confirmed, 1 contradicted, 11 unclear. 18 of 215 placebos (8%)
passed |t| ≥ 2 (17 of 191 before Walmart, UNFI and Kroger were added).

- **Sellers are clear.** Cal-Maine on eggs (+0.36, t 3.9), CF on urea (+0.35, t 5.4) and
  Yara on urea (+0.17, t 4.5). Vital Farms on eggs is positive but unclear: premium
  eggs, and only 71 months.
- **Buyers are weaker, but right where the cost is large.** Flowers Foods on wheat
  (−0.15, t −2.2) and Yara on European gas (−0.08, t −2.0) are confirmed; Grupo Bimbo on
  wheat is negative but unclear. Feed costs (maize, soy) don't show in egg producers:
  egg prices swamp them.
- **The one contradiction is the most useful result.** The rule predicts CF loses
  when European gas rises, because of its UK plant. Instead CF gains (+0.20, t 3.2).
  Its plants are mostly in North America, while European gas sets the world nitrogen
  price, so dear European gas is a windfall for CF. The rule misses two things: how
  big each plant is, and that a cost for the marginal producer is a price for
  everyone. (#51)
- **Placebos at 8–9%, not 5%.** Chipmakers and crop prices share something the market
  index doesn't remove: currency, the dollar, the global cycle. Until factors for
  those are added, read |t| near 2 with care. (#49)

## Results with seven industries (2026-12-24, `links-v2`, `forecast-v1`, `drift-v1`)

Copper, aluminium, potash, coffee and cocoa were added (about 35 companies, 41 dated
shocks), on top of fertiliser, eggs, bread and the three chip events.

| test | result |
|---|---|
| explaining: shares move with what the company sells | 27 of 27 pairs the predicted way |
| explaining: shares move against what it buys | 24 of 30 |
| explaining, all | 51 of 57 (always + gets 33); 32 confirmed, 1 contradicted |
| placebos (no link) looking linked | 144 of 783 (18%), against about 5% for honest t statistics |
| forecast, next month from published prices | 50.85% of 10,628 calls (p = 0.08); 51.9% after big moves |
| forecast, next month from a customer's shares | 49.7% of 1,052 |
| event reaction, days 0–5 | 132 of 271 the predicted way (49%) |
| indirect drift, days 2–20 | 55.2% of 241 calls right over 43 shocks (placebo dates 46.7%), but the mean signed move is −0.3% (t −0.3) |

The graph explains share prices well, most of all for producers and the price of what
they sell. It doesn't forecast them: every test of calling a move ahead of time is a
coin flip, and the drift calls are right a little more often but lose as much as they
gain. The placebo rate shows a common commodity-cycle factor the market index doesn't
remove, so single "confirmed" pairs are weaker than they look (#49).

**Registered for future events only (`drift-v2`, not yet coded).** In this run, hit
companies kept falling after day 1 in 19 of 30 cases (+2.7% on the call, t 1.3): the
obvious victim, not the indirect one, looked slow. It was found by looking, so it can't
be confirmed on these events. It will be scored on shocks dated after 2026-12-24 only,
with the same rule as `drift-v1` restricted to `hit` companies.

**Why forecasting fails: see [docs/research/forecasting-edge.md](../research/forecasting-edge.md)**
(2026-12-25).
- The published commodity change is already in share prices when the call is made.
- Even perfect foresight of next month's commodity move gets the share sign right only
  57–58% of the time. Combined with a 52% commodity call, that predicts the 50.4–50.9%
  we see.
- The table above overstates the evidence. Clustered by month, the forecast's p is about
  0.28, not 0.08. Event and drift hit rates should be read against no-skill baselines of
  47.1% and 49.0%, not 50% (#68).

## Validation

`load_series` errors stop `atlas links`. A listing with no local prices is reported
by name, with the command that fetches it.

## Open questions

- **Honest significance.** Cluster forecast and event p-values, and report no-skill
  baselines and minimum detectable effects. (#68)
- **Look-ahead in commodity series.** BLS publication lag, a single World Bank vintage,
  and a potash series that looks back-filled. (#69)
- **A registered forecast-v2.** A continuous, factor-neutral seller signal scored by
  monthly rank IC, on new months only. (#70)

- **Plant size and second-order prices.** Weight exposure by capacity, and let a cost
  for the marginal producer raise the output price. CF and European gas is the test
  case. (#51)
- **Structure that changes during the window.** Use the graph as of each month once
  sites have dated evidence, instead of today's graph throughout. (#26)
- **Placebo rate above 5%.** Add currency and global-cycle factors, or raise the bar.
  (#49)
- **Confounding news.** An event study can't tell an event from other news the same
  day (Intel, 3 April 2024). Many events per chain (#52) are the fix; listing known
  same-day news on an event would help read single cases. (#46)
- **Supplier-to-customer prediction.** The one documented source of a forecasting edge
  needs customer links from 10-K text. (#60)
- **Speed.** Minutes from news to share move needs event timestamps and intraday bars
  recorded soon after each event. (#61)
- **Buyers two steps down.** Event studies skip chocolate makers for cocoa shocks. (#62)
- **Commodity-cycle factor.** 18% of placebos look linked; a commodity index as a second
  factor should bring that toward 5%. (#49)
- **drift-v2.** Direct underreaction, scored on events after 2026-12-24 only. (#66)
- **More listed producers and plants.** Nutrien (potash as well as nitrogen), OCI, ADM
  and Bunge, Post Holdings (eggs), and Yara's plants in Germany, Belgium, France,
  Italy, Trinidad, the US and Brazil. (#53)
- **Event studies.** Abnormal returns around dated shocks: bird-flu outbreaks for
  eggs, gas shocks (the 2022 invasion, the Freeport LNG fire, Nord Stream) for
  nitrogen. (#46, #52)
