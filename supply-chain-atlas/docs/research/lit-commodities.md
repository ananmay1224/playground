# Literature notes: commodity prices and equities

Angle: (1) are commodity prices forecastable; (2) do commodity moves predict exposed stocks with a lag; (3) did
alternative ("right") data give an edge, and did it last.

What "verified" means here: **V** = checked against the abstract on the publisher, RePEc/IDEAS/EconPapers, NBER or
an institutional repository during this session. **V-sec** = the number comes from a secondary write-up (press
release, slides, citing paper) that I read, not from the paper itself. **U** = not verified, from memory or a search
snippet only. Treat U numbers as placeholders.

## Findings

### A. Is the commodity price itself forecastable?

- **Alquist & Kilian (2010), "What do we learn from the price of crude oil futures?", J. Applied Econometrics 25(4):539-573.**
  https://econpapers.repec.org/RePEc:jae:japmet:v:25:y:2010:i:4:p:539-573
  Claim: oil futures, the standard market forecast, do worse than a no-change (random walk) forecast in
  mean-squared error. The authors trace this to swings in the futures-spot spread, which they attribute to
  convenience yield and precautionary demand. **V** (abstract). No headline numbers in the abstract.

- **Baumeister & Kilian (2012), "Real-time forecasts of the real price of oil", JBES 30(2):326-336.**
  https://econpapers.repec.org/RePEc:taf:jnlbes:v:30:y:2011:i:2:p:326-336
  Claim: using real-time data vintages (1991-2010), VAR models built on oil-market fundamentals (production,
  inventories, global activity) beat the no-change forecast in MSPE and direction at horizons up to about a year,
  mostly at short horizons. Futures, AR and ARMA forecasts do not. Numbers: the working paper (CEPR DP8414) reports
  MSPE cuts "as high as 25%" at one month and 24% at three months. **V** for the claim, **V-sec** for the numbers
  (working paper only).

- **Chinn & Coibion (2014), "The predictive content of commodity futures", J. Futures Markets 34(7):607-636.**
  https://econpapers.repec.org/RePEc:wly:jfutmk:v:34:y:2014:i:7:p:607-636
  Claim: across energy, grains/softs and metals, futures do roughly as well as a random walk. Energy and
  agricultural futures do somewhat better. Precious and base metal futures fail most tests of unbiasedness and are
  poor predictors. Liquidity doesn't explain the differences. Predictive content has declined since the early
  2000s. **V** (abstract).

- **Gargano & Timmermann (2014), "Forecasting commodity price indexes using macroeconomic and financial
  predictors", Int. J. Forecasting 30(3):825-843.** https://econpapers.repec.org/RePEc:eee:intfor:v:30:y:2014:i:3:p:825-843
  Claim: out of sample, 1947-2010. Commodity-exporter currencies help at one-month and one-quarter horizons;
  industrial production and the investment/capital ratio help at one year. Combined forecasts work best, and
  predictability is concentrated in recessions. The working-paper version calls it "modest". **V** (abstract).

- **Gorton & Rouwenhorst (2006), "Facts and fantasies about commodity futures", Financial Analysts Journal 62(2):47-68.**
  https://www.nber.org/papers/w10595 ; https://econpapers.repec.org/RePEc:taf:ufajxx:v:62:y:2006:i:2:p:47-68
  Claim: an equal-weight, fully collateralised commodity futures index (1959-2004) earned about the same return and
  Sharpe ratio as US equities. It was negatively correlated with stocks and bonds and positively with inflation. The
  return is framed as a premium for insuring producers. This is a risk premium, not a forecast of direction.
  **V** (abstract via NBER/SSRN listings).

- **Bhardwaj, Gorton & Rouwenhorst (2015), "Facts and fantasies about commodity futures ten years later", NBER WP 21243.**
  https://ideas.repec.org/p/nbr/nberwo/21243.html
  Claim: on the decade after publication, average commodity risk premia are not significantly different from the
  original sample, and neither is the cross-sectional link between the basis and returns. Correlations spiked in the
  2008 crisis and then came back down. So the basis/carry premium survived publication. **V** (abstract).

- **Szymanowska, de Roon, Nijman & van den Goorbergh (2014), "An anatomy of commodity futures risk premia", J. Finance 69(1):453-482.**
  https://ideas.repec.org/a/bla/jfinan/v69y2014i1p453-482.html
  Claim: futures returns split into a spot premium (risk in the commodity) and a term premium (changes in the
  basis). Portfolios sorted on basis, momentum, volatility, inflation, hedging pressure and liquidity earn spot
  premia of 5-14% a year and term premia of 1-3% a year. One basis high-minus-low factor explains the cross-section
  of spot premia. Data: 21 contracts, 1986-2010. **V** (abstract). The data window is **V-sec** (CFA digest).

- **Bakshi, Gao & Rossi (2019), "Understanding the sources of risk underlying the cross section of commodity returns", Management Science 65(2):619-641.**
  https://econpapers.repec.org/RePEc:inm:ormnsc:v:65:y:2019:i:2:p:619-641
  Claim: three factors (an average-commodity "market" factor, carry, momentum) price the cross-section of commodity
  futures. Models without the average and carry factors are rejected. Carry lines up with shocks to global equity
  volatility, momentum with a speculative-activity measure. **V** (abstract). No numbers in the abstract.
  Relevance: there is a strong common commodity factor.

- **Moskowitz, Ooi & Pedersen (2012), "Time series momentum", JFE 104(2):228-250.**
  https://econpapers.repec.org/RePEc:eee:jfinec:v:104:y:2012:i:2:p:228-250
  Claim: in all 58 liquid futures (equity indices, FX, commodities, bonds), the past 1-12 months' return predicts
  the next month's. The effect partly reverses at longer horizons, and speculators profit at hedgers' expense.
  Sample 1985-2009. **V** (abstract, plus the AQR data page).

- **Huang, Li, Wang & Zhou (2020), "Time series momentum: Is it there?", JFE 135(3):774-794.**
  https://ideas.repec.org/a/eee/jfinec/v135y2020i3p774-794.html
  Claim: asset-by-asset regressions of the next month's return on the past 12 months' return show little
  predictability, in or out of sample. The pooled t-stat fails bootstrap critical values. TSMOM profits are matched
  by a strategy built on historical mean returns, which needs no predictability. **V** (abstract). This weakens the
  case that past commodity returns forecast their own direction.

- **Kang, Rouwenhorst & Tang (2020), "A tale of two premiums", J. Finance 75(1):377-417.**
  https://ideas.repec.org/a/bla/jfinan/v75y2020i1p377-417.html
  Claim: hedger and speculator positions (CFTC data) predict futures returns. Slow-moving hedging pressure and
  short-term speculator liquidity demand predict with opposite signs. **V-sec** (working-paper abstract, not the JF
  abstract).

- **Roll (1984), "Orange juice and weather", AER 74(5).** https://resolver.caltech.edu/CaltechAUTHORS:20190501-112416217
  Claim: FCOJ futures returns predict errors in the National Weather Service's Florida temperature forecasts, so the
  market knew something the forecaster didn't. Yet weather explains only a small share of futures variance.
  **V-sec** (secondary descriptions; I didn't read the original).

- **Boudoukh, Richardson, Shen & Whitelaw (2007), "Do asset prices reflect fundamentals? Freshly squeezed evidence from the OJ market", JFE (NBER WP 9515).**
  https://ideas.repec.org/p/nbr/nberwo/9515.html
  Claim: once the nonlinearity is modelled (only near-freezing temperatures matter), temperature explains about 50%
  of FCOJ return variation. Freezes happen on 4.5% of winter days but account for about two-thirds of winter return
  variance. USDA and Brazil supply news explain much of the rest. Lesson: a correctly specified fundamental-shock
  model explains a lot of the contemporaneous move, and the commodity market prices weather efficiently. **V**
  (abstract).

### B. Do commodity moves predict exposed stocks (with a lag)?

- **Driesprong, Jacobsen & Maat (2008), "Striking oil: Another puzzle?", JFE 89(2):307-327.**
  https://ideas.repec.org/a/eee/jfinec/v89y2008i2p307-327.html
  Claim: last month's oil price change predicts next month's stock market return worldwide, in developed and
  emerging markets. Rising oil predicts lower returns, even negative excess returns, so the authors argue it isn't a
  risk premium but underreaction. The relation strengthens if a lag of several trading days is inserted between the
  oil and stock windows, i.e. the information takes days to diffuse. Numbers: the 2003 working paper reports
  significance in 12 of 18 developed markets. **V** (abstract). 12/18 is **V-sec** (working-paper abstract).
  Effect sizes and strategy returns are **U** (not checked).

- **Casassus & Higuera (2012), "Short-horizon return predictability and oil prices", Quantitative Finance 12(12):1909-1934.**
  https://ideas.repec.org/a/taf/quantf/v12y2012i12p1909-1934.html
  Claim: short-term oil futures returns predict excess US stock returns at short horizons, out of sample and with
  controls. Oil was the only predictor that worked through the 2008 crisis (sample 1983-2009). Number: best OOS R²
  about 1.2% at one quarter, nothing at longer horizons. **V** (claim). The 1.2% is **V-sec** (repository record).

- **Narayan & Gupta (2015), "Has oil price predicted stock returns for over a century?", Energy Economics 48:18-23.**
  https://econpapers.repec.org/RePEc:eee:eneeco:v:48:y:2015:i:c:p:18-23
  Claim: monthly 1859-2013, with a predictive regression that handles a persistent, endogenous regressor. Oil
  predicts US stock returns in and out of sample, and oil declines matter more than rises. **V** (abstract via search
  of the EconPapers/Pretoria record). OOS magnitude **U**.

- **Narayan & Sharma (2011), "New evidence on oil price and firm returns", J. Banking & Finance 35(12):3253-3262.**
  https://econpapers.repec.org/RePEc:eee:jbfina:v:35:y:2011:i:12:p:3253-3262
  Claim: 560 NYSE firms. Oil affects firms differently by sector and size, and there is "strong support" for a
  lagged effect of oil on firm returns. **V-sec** (abstract via search snippets). Lag lengths **U**.

- **Valcarcel, Vivian & Wohar (2017), "Predictability and underreaction in industry-level returns: Evidence from commodity markets", J. Commodity Markets 6:1-15.**
  https://ideas.repec.org/a/eee/jocoma/v6y2017icp1-15.html
  Claim: daily data, 1985-2010, 25 commodities x 49 US industries. 40 of 49 industries are predictable by at least
  one commodity, at horizons up to 30 trading days. The underreaction often lasts more than 20 trading days. Gold
  and precious metals dominate. Out-of-sample gains are modest but present beyond four weeks. They use data-mining
  controls. **V** (abstract). This is the closest published analogue to our commodity-to-exposed-equity test.

- **Jacobsen, Marshall & Visaltanachoti (2019), "Stock market predictability and industrial metal returns", Management Science 65(7):3026-3042.**
  https://econpapers.repec.org/RePEc:inm:ormnsc:v:65:y:2019:i:7:p:3026-3042
  Claim: industrial metal (copper, aluminium) returns predict the stock market, with a sign that flips over the
  business cycle. A one-standard-deviation metal rise predicts about -1.5% next-month market return in expansions
  and about +0.5% in recessions. **V** (abstract). So a fixed-sign rule would cancel itself across regimes.

- **Hong, Torous & Valkanov (2007), "Do industries lead stock markets?", JFE 83(2):367-396.**
  https://escholarship.org/uc/item/6x49x543
  Claim: returns of several industries, including metal and petroleum, lead the overall market by up to two months,
  and the ability to lead tracks how well each industry forecasts economic activity. **V** (abstract).
  **Tse (2015), J. Empirical Finance 34:195-203** (https://ideas.repec.org/a/eee/empfin/v34y2015icp195-203.html)
  extends to 1946-2013 and 48 industries. Only 1-7 industries predict, so the evidence is weaker than originally
  reported. **V-sec** (search snippet of the abstract). This is a post-publication weakening.

- **Kilian & Park (2009), "The impact of oil price shocks on the U.S. stock market", Int. Economic Review 50(4):1267-1287.**
  https://ideas.repec.org/a/ier/iecrev/v50y2009i4p1267-1287.html ; CEPR DP6166 https://econpapers.repec.org/RePEc:cpr:ceprdp:6166
  Claim: the stock response to an oil price rise depends on what caused it. Global aggregate-demand shocks raise
  both oil and stocks. Oil-specific (precautionary) demand shocks lower stocks. Supply shocks matter less. Oil
  demand and supply shocks together explain 22% of long-run variation in US real stock returns. **V** (abstract and
  CEPR abstract).

- **Ready (2018), "Oil prices and the stock market", Review of Finance 22(1):155-176.**
  https://econpapers.repec.org/RePEc:oup:revfin:v:22:y:2018:i:1:p:155-176.
  Claim: classifies daily oil moves as demand-driven or supply-driven from asset prices (oil producers' stocks,
  oil, market). Demand shocks correlate strongly positively with market returns and output, supply shocks strongly
  negatively. **V-sec** (abstract via search snippet).

- **Tufano (1998), "The determinants of stock price exposure: financial engineering and the gold mining industry", J. Finance 53(3):1015-1052.**
  https://doi.org/10.1111/0022-1082.00042
  Claim: North American gold miners' stocks move about 2% per 1% gold move (mean and median). Exposure is lower with
  more hedging, diversification, and higher or more volatile gold prices, and higher with leverage. Managers
  surveyed expected 3-10%. **V-sec** (citing papers). I couldn't open the original.

- **Jin & Jorion (2006), "Firm value and hedging: evidence from U.S. oil and gas producers", J. Finance 61(2):893-919.**
  https://econpapers.repec.org/RePEc:bla:jfinan:v:61:y:2006:i:2:p:893-919
  Claim: for 119 US oil and gas producers, 1998-2001, hedging measurably lowers share-price sensitivity to oil and
  gas prices, but doesn't raise firm value. **V** (abstract). Relevance: the commodity-to-stock beta differs by firm
  and over time depending on the hedge book.

- **Crawford, Markarian, Muslu & Price (2021), "Oil prices, earnings, and stock returns", Rev. Accounting Studies 26(1):218-257.**
  https://ideas.repec.org/a/spr/reaccs/v26y2021i1d10.1007_s11142-020-09556-7.html
  Claim: oil's effect on earnings and investment varies by industry and by producer vs consumer. Firm fixed effects
  explain more than 10 times the variation that industry and time effects explain together, so industry-level
  mappings hide most of the firm-level exposure. Investors react more to oil-driven earnings, with spillover to
  peers. **V** (abstract).

- **Boons, de Roon & Szymanowska (2014), "The price of commodity risk in stock and futures markets", RSM/Erasmus working paper.**
  https://repub.eur.nl/pub/76130
  Claim: commodity-beta risk is priced in US stocks. The sign flipped when commodities became "financialized"
  (index investing after the 2000 CFMA): the high-minus-low commodity-beta stock portfolio earned about -8% a year
  before and about +11% after. **V** (Erasmus abstract). Slides elsewhere give -5.5%/+8.5%, presumably an earlier
  version. Relevance: a commodity factor runs through equities, and its sign isn't stable.

- **Hong, Li & Xu (2019), "Climate risks and market efficiency", J. Econometrics 208(1):265-281.**
  https://econpapers.repec.org/RePEc:eee:econom:v:208:y:2019:i:1:p:265-281
  Claim: in 31 countries, ranking by long-run drought trend (Palmer index) predicts lower food-company profit growth
  and lower stock returns, i.e. underreaction to slow-moving weather/climate risk. Horizon is annual, not days.
  **V** (abstract).

- **McLean & Pontiff (2016), "Does academic research destroy stock return predictability?", J. Finance 71(1):5-32.**
  https://econpapers.repec.org/RePEc:bla:jfinan:v:71:y:2016:i:1:p:5-32
  Claim: across 97 published predictors, returns fall out of sample and fall further after publication, but don't
  vanish. Numbers: I recall about 26% lower out of sample and 58% lower after publication. **U** (couldn't read the
  abstract; a snippet mentions a lower bound of about 32% for the publication effect). General base rate, not
  commodity-specific.

### C. Alternative data ("the right data")

- **Katona, Painter, Patatoukas & Zeng (2025), "On the capital market consequences of big data: Evidence from outer space", JFQA 60(2):551-579**
  (earlier title: "On the capture of economic information through satellite imagery").
  https://ideas.repec.org/a/cup/jfinqa/v60y2025i2p551-579_1.html ; press summary https://newsroom.haas.berkeley.edu/how-hedge-funds-use-satellite-images-to-beat-wall-street-and-main-street/
  Claim: once satellite car counts for 44 big US retailers became available (vendors starting 2011), buyers of the
  data traded profitably, especially by shorting ahead of bad earnings. Short selling became more informed, retail
  buying less so, and liquidity fell, with no improvement in overall price discovery. The edge persisted because
  access was exclusive and expensive. Numbers: about 4-5% over the three days around earnings announcements,
  2011-2017 (working paper). **V** (JFQA abstract). The 4-5% is **V-sec** (Haas press release).

- **Zhu (2019), "Big data as a governance mechanism", Rev. Financial Studies 32(5):2021-2061.**
  https://econpapers.repec.org/RePEc:oup:rfinst:v:32:y:2019:i:5:p:2021-2061.
  Claim: as alternative data (satellite parking-lot images, consumer transactions) became available for a firm,
  its stock price became more informative before earnings, and managers' opportunistic insider trading fell. In
  other words, once sold the data gets into prices before the public release. **V-sec** (abstract-level summaries
  and interviews, not the RFS abstract itself).

- **Mukherjee, Panayotov & Shon (2021), "Eye in the sky: Private satellites and government macro data", JFE 141(1):234-254.**
  https://econpapers.repec.org/RePEc:eee:jfinec:v:141:y:2021:i:1:p:234-254
  Claim: satellite estimates of crude stored in floating-roof tanks at Cushing and Patoka are now good enough that
  the oil market is no longer surprised by the government (EIA) inventory releases. Identification is cloud cover:
  in cloudy weeks the satellites are blind and the EIA release moves prices again. Also replicated for Chinese
  manufacturing. **V** (abstract). Magnitudes (implied volatility, jumps) **U**.

- **Dessaint, Foucault & Frésard (2024), "Does alternative data improve financial forecasting? The horizon effect", J. Finance 79(3):2237-2287.**
  https://econpapers.repec.org/RePEc:bla:jfinan:v:79:y:2024:i:3:p:2237-2287
  Claim: alternative data is mostly about the short term. As it got cheaper, analysts' short-horizon forecasts
  became more informative and their long-horizon forecasts less. Numbers from the working paper: one-year
  informativeness rose from about 60% to 70% since 2000, five-year fell from about 40% to 30%. **V** (claim via SFI
  abstract). Numbers **V-sec**.

- **Piette (2019), "Can satellite data forecast valuable information from USDA reports? Evidence on corn yield estimates", NCCC-134.**
  https://ageconsearch.umn.edu/record/309635
  Claim: MODIS NDVI vegetation indices, freely available, are significantly correlated with how corn futures react
  to NASS's early yield forecasts (2000-2016). So public satellite data anticipates part of the report surprise.
  **V-sec** (search snippet of the abstract). Whether that is tradeable after costs isn't shown.

- **AIS ship tracking.** I found no peer-reviewed paper showing AIS-derived flows forecast commodity prices or
  equity returns out of sample. There is validation work showing AIS trade volumes track customs data (Adland et
  al., https://openaccess.nhh.no/nhh-xmlui/bitstream/11250/2492199/2/MPM+2017+Are+AIS-based+trade+volumes+reliable.pdf),
  IMF nowcasting of seaborne trade (https://www.imf.org/-/media/files/publications/wp/2020/english/wpiea2020057-print-pdf.pdf.md),
  and a master's thesis on AIS and oil prices (https://openaccess.nhh.no/nhh-xmlui/handle/11250/2560514).
  **Gap**: the AIS edge is asserted by vendors more than documented.

## What this means for us

1. **The commodity forecast is the weakest link, and the literature expected it to be.** Spot commodity prices are
   close to a random walk at one month. Futures don't beat no-change, metals are worst, and predictive content has
   fallen since the 2000s. The only reliable directional gains come from structural VARs that use inventories,
   production and global activity, about a 25% MSPE cut at one month for oil in real time. The robust,
   post-publication-surviving findings (basis/carry, hedging pressure, maybe momentum) are cross-sectional risk
   premia of a few percent a year. They don't help call the sign of next month's change in one commodity. Our 50.85%
   next-month hit rate is what this literature predicts.

2. **The commodity-to-stock mapping works contemporaneously but is fragile as a signed rule.** Our same-month 51/57
   sign result matches Tufano (miner betas of about 2), Jin & Jorion and Crawford et al. Exposure is real but
   firm-specific, changed by hedging, and mostly firm-level rather than industry-level. Three things break a fixed
   +/- rule. (a) The sign of a commodity move for stocks depends on why the commodity moved: demand-driven rises lift
   buyers' stocks too (Kilian & Park; Ready). (b) It flips with the business cycle (Jacobsen et al.: -1.5% vs +0.5%).
   (c) The commodity factor in equities is itself priced, with a sign that flipped after financialization (Boons et
   al.). Our 18% placebo significance rate is the shared commodity/"average commodity" factor that Bakshi et al. and
   Boons et al. document. The market index doesn't remove it, so it needs its own control (a commodity-beta or
   commodity-index factor).

3. **Lags exist but are short and small, and monthly averages destroy them.** The documented lags run from several
   trading days (Driesprong et al.) to 20-30 trading days at industry level (Valcarcel et al.), and up to two months
   for industries leading the market (Hong et al., weaker in Tse 2015). Out-of-sample R² is around 1% at best
   (Casassus & Higuera, about 1.2% quarterly). As a calibration, a 1% R² means a correlation of 0.1, which gives a
   sign hit rate of about 0.5 + arcsin(0.1)/π ≈ 53%. Our 50.85% implies a correlation of about 0.03 (R² about
   0.07%). A monthly-average commodity price straddles the window where the lagged diffusion happens, so the signal
   is already in the same-month share return by the time the average is known. That also explains "shares lead the
   monthly average by about a month": the average lags the month-end price by about half a month, and stocks react
   in days.

4. **Post-publication survival is mixed.** The market-level oil effect has long-sample and out-of-sample support
   (Narayan & Gupta 1859-2013; Casassus & Higuera). I found no clean test of its post-2008 decay, so that is
   unverified. Industry-leads-market weakened on extension (Tse). Commodity basis premia survived (Bhardwaj et al.).
   TSMOM is disputed (Huang et al.). The general base rate is that published anomalies lose roughly half their
   return (McLean & Pontiff, numbers unverified).

5. **The alt-data edges were real, came from private data, and sat around scheduled announcements.** Parking-lot
   counts earned about 4-5% over three days around earnings for exclusive buyers. Satellite tank readings pre-empted
   EIA releases so thoroughly that the release stopped surprising the market except in cloudy weeks. Once the data
   spread, prices became more informative before the announcement (Zhu), which is how an edge disappears into
   prices. Every one of these edges is at a horizon of days to one quarter, aimed at a known upcoming number
   (earnings, EIA, NASS). None is a monthly sign rule on public prices.

## What would be needed for an edge

- **Daily (or intraday) futures and share prices, not monthly averages.** Test oil, copper, aluminium, grains and
  coffee futures returns over days t-5..t-1 against exposed-stock abnormal returns over t..t+20, the Valcarcel et al.
  design at firm level. Expect out-of-sample R² below 1% and hit rates of 52-53% at best.
- **Classify each commodity move as demand or supply** before signing it (Kilian-Park structural VAR, or Ready's
  daily method using producer-stock and market returns). The graph's sign should apply only to supply-driven moves.
  For demand-driven moves, buyers and sellers can both rise.
- **Factor controls.** Add a commodity-index factor (equal-weight futures, or BCOM/GSCI) and the firm's commodity
  beta to the abnormal-return model. Re-measure the placebo rate, which should fall toward 5%.
- **Firm-level, time-varying exposure.** Use estimated betas and hedge books (10-K hedging disclosures) instead of a
  fixed +/-. Cost pass-through and hedging change the sign and size of exposure (Tufano; Jin & Jorion; Crawford et al.).
- **Event-targeted, pre-announcement information**: inventories and flows before EIA/USDA/earnings releases. The
  free versions (EIA weekly, USDA crop progress, MODIS NDVI, public AIS) are probably priced already. The documented
  edges came from paid, exclusive feeds, and they shrank as access widened.
- **Many more events and links.** With about 40 shocks and 4 supplier pairs, the event studies can't detect effects
  of the size the literature finds (a few percent over days, for a minority of firms).

## Verdict

- **Mainly (1), inherent limits, for what we tried.** The commodity's own direction is close to unforecastable at
  one month from public prices, and a signed commodity-to-stock link is a contemporaneous relation that prices
  absorb in days. The documented lagged effects are small (OOS R² ≤ about 1%) and partly fragile. Our null on
  next-month signs is exactly what the literature predicts. Strength: **strong** for monthly forecasts from public
  prices.
- **Substantial (3), technique.** A sign-only rule ignores the demand/supply origin of the shock and the business
  cycle (both can flip the sign), and it omits the commodity factor (our 18% placebo rate). Monthly frequency also
  averages away the only window (days to about 6 weeks) where published lags live. Strength: **moderate to strong**.
  Fixing these should clean up the explanatory results and give a fair test of lags. It probably won't produce a
  large edge.
- **Some (2), data.** Monthly World Bank averages are the wrong instrument for timing, and we have few events and
  links. But the edges that existed in the literature needed private, pre-announcement data (satellite, card
  spend), and those decayed as access spread. More public data won't recreate them. Strength: **moderate**.
- **Answer to the key question:** it is the **commodity forecast** that fails outright. The **commodity-to-stock
  mapping** holds contemporaneously and fails as a forecast because the market completes it within days to a few
  weeks, and because its sign depends on things the graph doesn't encode (shock origin, cycle, hedging, factor
  exposure).
