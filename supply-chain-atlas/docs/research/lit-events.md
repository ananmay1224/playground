# Literature notes: how fast markets price supply shocks, and whether our event studies have power

Angle: the speed at which prices absorb public news, post-event drift and limited attention, how spillovers hit
competitors and customers, and the statistical power of event studies at our sample size.

How I verified: "Verified" means I read the claim in the paper's own text (PDF text or OCR of the scanned
original) or in its official abstract. "Partly verified" means the abstract or a reliable listing confirms the
direction, but I took the number from a secondary summary. "Unverified" means I couldn't check it, and I flag it
where it comes up.

---

## Findings

### A. Supply-chain disruptions and shareholder value

- **Hendricks & Singhal (2003)**, "The effect of supply chain glitches on shareholder wealth," *J. Operations
  Management* 21(5), 501-522. https://doi.org/10.1016/j.jom.2003.02.003 (bibliographic mirror:
  https://data.zhenzhi.com/details/1/880047486)
  - Claim: when a firm announces a production or shipping glitch, its stock falls sharply on the announcement days.
  - Numbers: 519 announcements, 1989-2000. Mean abnormal return about -10.28% over the two days (day -1, day 0).
  - Verified? Partly. The authors restate "519 ... about 10% ... over a two-day period" in their own 2005 paper (below).
    Zsidisin et al. (2016) quote the 10.28% figure.

- **Hendricks & Singhal (2005)**, "An empirical analysis of the effect of supply chain disruptions on long-run
  stock price performance and equity risk of the firm," *Production and Operations Management* 14(1).
  Working-paper PDF: https://questrompublish.bu.edu/ren/Seminar/Vinod%20Singhal/hendricks-singhal%20glitches%20long-term%20stock1.pdf
  - Claim: the announcement is not the end of it. Disrupted firms keep underperforming for a year afterwards, and
    the authors say the market "underreacts to disruption announcements over the short term".
  - Numbers: 827 announcements. Buy-and-hold abnormal returns against size, book-to-market and momentum matched
    portfolios:
    - year before: -13.68%
    - announcement days (-1, 0): -7.18%
    - year after (days 1-250): -10.45%, p 0.001
    - second year after: -1.77%, not significant
    - total over three years: -40.66%
    - equity volatility: up 13.5% in the year after
  - Verified? Yes, from Table 2 in the PDF text.
  - Caveat: this is a long-horizon BHAR test. Kothari & Warner (below) warn these are poorly specified, and the
    drift is on the *directly* hit firm, over a year. It is not a tradable short-term signal on linked firms.

- **Hendricks & Singhal (2005)**, "Association between supply chain glitches and operating performance,"
  *Management Science* 51(5), 695-711. https://ideas.repec.org/a/inm/ormnsc/v51y2005i5p695-711.html
  - Claim: 885 glitches are followed by significantly worse operating performance, whatever the type or cause.
  - Verified? Partly, from the abstract listing. I did not check the operating-income percentages.

- **Zsidisin, Petkova & Dam (2016)**, "Examining the influence of supply chain glitches on shareholder wealth: does
  the reason matter?" *Int. J. Production Research* 54(1), 69-82.
  https://ideas.repec.org/a/taf/tprsxx/v54y2016i1p69-82.html
  - Claim: in 2001-2012 the average glitch costs only -1.94%, against -10.28% in Hendricks & Singhal's 1989-2000
    sample. Regulatory, catastrophic and infrastructure causes hurt more than supply-side causes.
  - Verified? Yes, from the abstract.
  - Relevance: effect sizes have shrunk, which makes the power problem worse.

- **Hendricks, Jacobs & Singhal (2020)**, "Stock market reaction to supply chain disruptions from the 2011 Great
  East Japan Earthquake," *M&SOM* 22(4), 683-699. https://doi.org/10.1287/msom.2019.0777
  (https://econpapers.repec.org/RePEc:inm:ormsom:v:22:y:2020:i:4:p:683-699)
  - Claim:
    - Firms named in the press as having disrupted supply chains lost value over the month after the quake.
    - The effect propagated upstream and downstream, and was negative both ways.
    - Nuclear-industry firms took a strongly negative contagion hit.
    - Rebuilding-industry firms and competitors of affected firms gained (a competitive effect).
  - Numbers: 470 disrupted firms, plus 382 firms in exposed industries. One-month cumulative losses: -5.21% on
    average, -9.32% for Japanese firms, -3.73% for non-Japanese firms.
  - Verified? Partly. The numbers come from the EconPapers abstract page via fetch. A review also quotes -4.33%
    over days [0, 2]. That is unverified.

- **Carvalho, Nirei, Saito & Tahbaz-Salehi (2021)**, "Supply chain disruptions: evidence from the Great East
  Japan Earthquake," *QJE* 136(2), 1255-1321. https://doi.org/10.1093/qje/qjaa044 (PDF:
  https://www.kellogg.northwestern.edu/faculty/alirezat/JapanEQ.pdf)
  - Claim: the shock spread along real supply chains to direct *and indirect* suppliers and customers. The paper
    measures sales, not share prices.
  - Numbers:
    - sales growth fell 3.8 percentage points (pp) for firms with disaster-hit suppliers, and 3.1 pp for firms with
      disaster-hit customers
    - customers' customers: -2.8 pp; suppliers' suppliers: -2.1 pp
    - Japan's real GDP growth in the following year: -0.47 pp
  - Verified? Yes, from the PDF text.
  - Relevance: the graph structure we model is real, and it is economically large in sales. This paper does not
    test whether stocks price it slowly.

- **Barrot & Sauvagnat (2016)**, "Input specificity and the propagation of idiosyncratic shocks in production
  networks," *QJE* 131(3), 1543-1592. https://dspace.mit.edu/handle/1721.1/111134
  - Claim: when a US natural disaster hits a supplier, its customers lose output, mainly when the input is
    specific. The losses show up in market value and spill over to the customers' other suppliers.
  - Numbers: customer sales growth falls about 2 pp, and customer stock returns fall about 1 pp, when a supplier is
    hit.
  - Verified? Partly. The direction is in the abstract. The numbers come from the authors' VoxEU column, via a
    search snippet, because the page returned 403.

- **Filbeck & Zhao (2020)**, "Supply chain disruptions: firm, competitor, supplier, and customer impact."
  https://pure.psu.edu/en/publications/supply-chain-disruptions-firm-competitor-supplier-and-customer-im/
  - Claim: affected firms and competitors react significantly negatively (contagion). Suppliers and customers show
    no significant reaction.
  - Verified? Partly, from a search snippet (the page returned 403). I could not get the sample size.

- **Pupovac, Astvansh, Carrillat & Legoux (2025, *POM*)**, "Contagion in the supply chain."
  - Claim: when a customer has a large recall, its supplier's stock falls about 0.40% (27 large recalls).
  - Verified? Partly, from a search snippet. The PDF link returned 404.

### B. Competitor and customer reactions to disasters, strikes and accidents

- **Lang & Stulz (1992)**, "Contagion and competitive intra-industry effects of bankruptcy announcements,"
  *JFE* 32(1), 45-60. https://doi.org/10.1016/0304-405X(92)90024-R
  - Claim: a bankruptcy pulls a value-weighted portfolio of competitors down about 1% on average, so contagion
    dominates. Competitors gain only in concentrated, low-leverage industries.
  - Verified? Partly. The -1% figure and "contagion dominates" come from secondary summaries; I did not get the
    abstract text.
  - Relevance: for competitors the *sign* is ambiguous a priori. Our graph signs competitor reactions as "+"
    (the rival gains share or price), but the empirical average is often negative.

- **Kowalewski & Śpiewanowski (2020)**, "Stock market response to potash mine disasters," *J. Commodity Markets*
  20. https://ideas.repec.org/a/eee/jocoma/v20y2020ics2405851320300015.html (WP:
  https://www.ieseg.fr/wp-content/uploads/2012/03/2017-ACF-02_Kowalewski.pdf)
  - Claim: this is the same kind of event as ours, and in a commodity (potash) we cover.
    - Affected firms: about -1.15% over the first two days, and the reaction is concentrated in those two days.
      Natural disasters such as mine flooding hit harder (up to -4.8% in the working paper).
    - Direct competitors: tiny reactions (-0.35%, or +0.55% after natural disasters), not significant.
    - Greenfield or junior competitors: significantly *negative* after man-made accidents, which the authors read
      as fear of regulation.
    - The authors frame the result as a balance between a negative risk effect and a positive price/supply effect.
  - Numbers: 55 accidents, 1986-2019.
  - Verified? Yes: the abstract, plus the working-paper text for Table 3.

- **Fernandez, Pastén-Henríquez, Tapia-Griñen & Wagner (2023)**, "Commodity prices under the threat of
  operational disruptions: labor strikes at copper mines," *J. Commodity Markets* 32.
  https://ideas.repec.org/a/eee/jocoma/v32y2023ics2405851323000557.html
  - Claim: Chilean copper strikes (1910-2010) raise the copper price. The effect is stronger when inventories are
    tight, and the peso moves with it.
  - Numbers: CAR about +2% over 5 days; about +5% for strikes at large mines.
  - Verified? Yes, from the abstract.
  - Relevance: the commodity price itself does respond within days, which supports the first link of our graph.

- **Kramer & Vasconcellos (1996)**, "The economic effect of strikes on the shareholders of nonstruck competitors,"
  *ILR Review* 49(2), 213-222. https://ideas.repec.org/a/sae/ilrrev/v49y1996i2p213-222.html
  - Claim: large US strikes (1982-1990) transfer little value to rivals, and the rival effect is not significant.
  - Verified? Partly, from search snippets.

- **DiNardo & Hallock (2002)**, "When unions 'mattered': the impact of strikes on financial markets, 1925-1937,"
  *ILR Review*. https://www.nber.org/papers/w7794
  - Claim: strikes hurt industry stock values, and "most of the news was priced very early in the strike."
  - Verified? Partly, from snippets.

- **Ferstl, Utz & Wimmer (2012)**, "The effect of the Japan 2011 disaster on nuclear and alternative energy stocks
  worldwide." https://opus.bibliothek.uni-augsburg.de/opus4/files/94252/Ferstl2012_TheEffectOfTheJapan2011Disaste.pdf
  - Claim: nuclear utilities in France, Germany and Japan fell, and alternative-energy stocks rose. Markets priced
    the news quickly (semi-strong efficiency).
  - Verified? Partly, from snippets.

- **Kaplanski & Levy (2010)**, "Sentiment and stock prices: the case of aviation disasters," *JFE* 95(2), 174-201.
  https://ideas.repec.org/a/eee/jfinec/v95y2010i2p174-201.html
  - Claim: market-wide losses after air disasters far exceed the real loss, and they reverse within about 2 days.
    The effect weakens if a few extreme events are dropped (a later replication).
  - Verified? Partly, from the abstract via snippets.
  - Relevance: some day 0-1 moves are noise that reverses. That would hurt "follow the futures move on days 0-1"
    signals.

### C. Speed of price adjustment to public news

- **Busse & Green (2002)**, "Market efficiency in real time," *JFE* 65(3), 415-437.
  https://ideas.repec.org/a/eee/jfinec/v65y2002i3p415-437.html
  - Claim: individual stocks react within seconds of an analyst's report airing on CNBC.
    - Positive reports are fully priced within about one minute.
    - Negative reports move more and adjust more gradually; the 15-minute figure is unverified.
    - Only traders who execute within about 15 seconds earn small profits.
  - Numbers: 322 reports over 84 trading days in 2000.
  - Verified? Partly. "Seconds / one minute / 15 seconds" appear in two abstract versions. I did not get the
    original abstract page.

- **Chordia, Roll & Subrahmanyam (2005)**, "Evidence on the speed of convergence to market efficiency," *JFE*
  76(2), 271-292. https://escholarship.org/uc/item/8wb6140g
  - Claim: on large NYSE stocks, order-flow-driven predictability is arbitraged away in more than 5 but less than
    60 minutes ("by thirty minutes they are well along").
  - Numbers: the horizon of predictability shrank over time, from up to 30 min in 1996, to 10 min in 1999, to
    5 min in 2002.
  - Verified? Yes, from the working-paper PDF text.

- **Geman & Li (2018)**, "An analysis of intraday market response to crude oil inventory shocks," *J. Energy
  Markets* 11(2). https://www.risk.net/node/5728636
  - Claim: WTI futures react to surprises in the weekly EIA inventory report within minutes. Effects last about
    25 minutes, with a partial quick reversal.
  - Verified? Yes, from the abstract.

- **Lehecka, Wang & Garcia (2014)**, "Gone in ten minutes: intraday evidence of announcement effects in the
  electronic corn futures market," *AEPP* 36(3), 504-526.
  https://ideas.repec.org/a/oup/apecpp/v36y2014i3p504-526..html
  - Claim: USDA reports (including WASDE) are absorbed in corn futures within about 10 minutes. There is no
    systematic under- or over-reaction.
  - Verified? Yes, from the abstract summary.
  - Relevance: crop-supply news is priced in minutes in grains.

- **Roll (1984)**, "Orange juice and weather," *AER* 74(5), 861-880. https://authors.library.caltech.edu/95137/
  - Claim: orange-juice futures predict errors in National Weather Service temperature forecasts, so the futures
    price "knows" more than the forecast. But weather explains only a small share of futures volatility.
  - Verified? Partly, from secondary summaries.

### D. Post-event drift, limited attention and slow diffusion across linked firms

- **DellaVigna & Pollet (2009)**, "Investor inattention and Friday earnings announcements," *J. Finance* 64(2),
  709-749. https://econpapers.repec.org/RePEc:bla:jfinan:v:64:y:2009:i:2:p:709-749
  - Claim: Friday announcements get a 15% smaller immediate response and a 70% larger delayed response, with 8%
    lower volume. Inattention causes drift.
  - Verified? Yes. Abstract numbers confirmed via search, with a note that the working-paper numbers differ.

- **Hirshleifer, Lim & Teoh (2009)**, "Driven to distraction: extraneous events and underreaction to earnings
  news," *J. Finance* 64(5), 2289-2325. https://ideas.repec.org/p/pra/mprapa/3110.html
  - Claim: when many firms announce on the same day, the immediate reaction is weaker and the drift is stronger,
    especially for news from unrelated industries. A drift strategy is unprofitable on days with little competing
    news.
  - Verified? Yes, from the abstract. It gives no numbers.

- **Martineau (2022)**, "Rest in peace post-earnings announcement drift," *Critical Finance Review* 11(3-4),
  613-646. https://doi.org/10.1561/104.00000122
  - Claim: post-earnings drift has been absent in non-microcap stocks since about 2006 (fading from about 2001),
    and has only recently gone from microcaps. Prices now absorb earnings surprises fully on the day.
  - Verified? Yes, from the abstract via EconPapers snippet and the UCLA Anderson review.
  - Pushback (UCLA Anderson, https://anderson-review.ucla.edu/is-post-earnings-announcement-drift-a-thing-again):
    - Hirshleifer, Peng & Wang (2025, *RFS*) and Dickerson, Julliard & Mueller (2025, *JFE*) find the drift alive,
      but neither filters out microcaps.
    - Subrahmanyam (2025, working paper) finds the drift factor, 2001-2024, has t = 2.18 on all stocks and t = 1.43
      excluding microcaps.
  - Verified? Partly, via that review only.

- **Cohen & Frazzini (2008)**, "Economic links and predictable returns," *J. Finance* 63(4), 1977-2011.
  https://ideas.repec.org/a/bla/jfinan/v63y2008i4p1977-2011.html
  - Claim: stock prices do not promptly reflect news about a firm's principal customers. Going long suppliers whose
    customers rose and short suppliers whose customers fell earns over 150 bp/month in alpha (1.55%/month,
    quintiles).
  - Verified? Yes, the abstract. The 1.55% figure is from text snippets.
  - Relevance: this is the closest analogue to our supplier/customer lead test.

- **Pinchuk (2018/2023)**, "Customer momentum," arXiv:2301.11394. https://arxiv.org/abs/2301.11394
  - Claim: a replication of Cohen & Frazzini.
    - Full sample 1979-2018: equal-weighted (EW) about 1.2%/month, value-weighted (VW) about 1.0%/month.
    - After 2005: EW falls to about 0.6%/month and is marginally significant; VW is not significant.
    - Part of the effect is large customers leading small suppliers.
  - Verified? Yes, read via ar5iv. It is an unrefereed preprint.

- **Ali & Hirshleifer (2020)**, "Shared analyst coverage: unifying momentum spillover effects," *JFE* 136(3),
  649-675. https://ideas.repec.org/a/eee/jfinec/v136y2020i3p649-675.html
  - Claim: customer, supplier, industry, geographic and other "linked-firm momentum" effects are one phenomenon,
    captured by stocks that share analysts. A connected-stock momentum factor has an alpha of 1.68%/month
    (t 9.67). The customer and customer/supplier-industry factors are insignificant once it is controlled for.
  - Verified? Partly. This is the working-paper abstract via snippets.

- **Menzly & Ozbas (2010)**, "Market segmentation and cross-predictability of returns," *J. Finance* 65(4),
  1555-1580. https://ideas.repec.org/a/bla/jfinan/v65y2010i4p1555-1580.html
  - Claim: supplier and customer *industries* cross-predict each other's returns, more so when few investors hold
    both.
  - Verified? Partly, from the abstract fragment.

- **Scherbina & Schlusche (2016 WP)**, "Economic linkages inferred from news stories and the predictability of
  stock returns." https://ideas.repec.org/p/aei/rpaper/873600.html
  - Claim: firms mentioned together in news cross-predict each other, even after customer-supplier pairs are
    removed.
  - Verified? Yes, from the abstract.

- **Jiang, Li & Wang (2021)**, "Pervasive underreaction: evidence from high-frequency data," *JFE* 141(2),
  573-599. https://papers.ssrn.com/abstract=2679614
  - Claim: when daily returns are split into news-driven and non-news parts, news-driven returns drift. The drift
    is profitable after costs and stronger when investors are distracted.
  - Verified? Partly, from the abstract via snippets.

- **Driesprong, Jacobsen & Maat (2008)**, "Striking oil: another puzzle?" *JFE* 89(2), 307-327.
  https://ideas.repec.org/a/eee/jfinec/v89y2008i2p307-327.html
  - Claim: lagged monthly oil price changes predict stock market returns (negatively) in many countries.
    Predictability is stronger with a lag of a few trading days, which suggests delayed reaction to commodity
    prices.
  - Verified? Partly, from the abstract via EconPapers.

- **Jacobsen, Marshall & Visaltanachoti (2019)**, "Stock market predictability and industrial metal returns,"
  *Management Science* 65(7), 3026-3042. https://doi.org/10.1287/mnsc.2017.2933
  - Claim: copper and aluminium returns predict the stock market: negatively in expansions, positively in
    recessions. A one-standard-deviation rise in metal returns predicts about -1.5% next month in expansions and
    about +0.5% in recessions.
  - Verified? Partly. The direction is in the abstract; the magnitude is from a snippet.
  - Relevance: the sign of commodity-to-equity links depends on the state of the cycle. A fixed +/- sign misses
    that.

- **Hong, Torous & Valkanov (2007)**, "Do industries lead stock markets?" *JFE* 83(2), 367-396.
  https://escholarship.org/uc/item/6x49x543
  - Claim: some industries, including metals and petroleum, lead the market by up to 2 months. A replication by
    Tse (2015) finds this much weaker after data revisions and in longer samples.
  - Verified? Partly.

- **Hong, Li & Xu (2019)**, "Climate risks and market efficiency," *J. Econometrics* 208(1), 265-281.
  https://doi.org/10.1016/j.jeconom.2018.09.015 (WP: https://www.nber.org/papers/w22890)
  - Claim: drought trends predict lower profit growth *and* lower future stock returns for food companies across
    31 countries (1994-2014), so food stocks underreact to slow-moving climate risk.
  - Numbers: a long-short portfolio (short food stocks in drought countries) earns 9.2%/yr.
  - Verified? Partly. The 9.2% figure is from the NBER abstract via snippet (the page returned 403).
  - Relevance: this is the clearest case of documented slow pricing of a weather supply shock in food equities. It
    is a slow trend measured at country level, not a dated event.

- **McLean & Pontiff (2016)**, "Does academic research destroy stock return predictability?" *J. Finance* 71(1),
  5-32. https://doi.org/10.1111/jofi.12365
  - Claim: across 97 published predictors, returns are 26% lower out of sample and 58% lower after publication.
  - Verified? Yes, from the PDF abstract text.
  - Relevance: published drift effects such as customer momentum should be expected to have shrunk.

### E. Event-study methodology and power

- **Brown & Warner (1985)**, "Using daily stock returns: the case of event studies," *JFE* 14, 3-31.
  https://leeds-faculty.colorado.edu/bhagat/BrownWarner1985.pdf (I read it via OCR of the scan.)
  - Numbers:
    - **Day-0 power:** with 50 stocks, a 1% day-0 abnormal return is detected 75.6-80.4% of the time (one-tailed,
      5%).
    - **Wider window:** if the same 1% is spread over days (-5, +5), detection falls to about 13%.
    - **All events on the same date:** market-model tests stay roughly well specified (3.2-8.0% rejection under
      the null). Mean-adjusted returns over-reject badly (13.6%, or 25.2% when ignoring dependence).
    - **Same-industry caveat:** the authors warn that for same-industry samples on the same date, dependence in
      market-model residuals can cause "measurable misspecification".
    - **Daily residual s.d.:** about 2.6% (NYSE/AMEX, quoted in Kothari & Warner).
  - Verified? Yes, from OCR text.

- **MacKinlay (1997)**, "Event studies in economics and finance," *J. Economic Literature* 35(1), 13-39.
  https://www.bu.edu/econ/files/2011/01/MacKinlay-1996-Event-Studies-in-Economics-and-Finance.pdf (I read it via
  OCR.)
  - Numbers: analytic power for a two-sided 5% test with independent firms.
    - **CAR s.d. 2%** (a one-day window, no extra variance from the event):
      - 0.5% abnormal return: power 0.20 at N = 20, and needs N > 60 to reach 0.50
      - 2% abnormal return: power 0.99 at N = 20
    - **CAR s.d. 4%** (a multi-day window, or extra variance from the event):
      - 0.5%: power 0.09 at N = 20 and 0.42 at N = 200
      - 1.5%: power 0.54 at N = 30
  - Verified? Yes, from OCR text.

- **Kothari & Warner (2007)**, "Econometrics of event studies," in Eckbo (ed.), *Handbook of Corporate Finance*.
  https://www.bu.edu/econ/files/2011/01/KothariWarner2.pdf
  - **Short versus long windows:**
    - Short-window tests are powerful "if (but only if)" the abnormal return is concentrated in the window.
    - Long-horizon tests have low power even when they are well specified.
  - **Daily volatility:** mean daily s.d. for CRSP stocks 1990-2002 is 5.3% (decile 1: 1.4%, decile 10: 11.8%).
  - **Power examples:**
    - a 10% abnormal return on one known day is detected 100% of the time with 6 stocks
    - spread over 6 months, 200 stocks are needed for 65% power
    - decile-1 firms need 21 stocks to detect 1% on one day at 90% power
  - **Event-date clustering:** it biases the standard error down and the t-stat up. Gauge significance from the
    time series of the event portfolio's returns instead.
  - **Variance inflation from cross-correlation:** the ratio is √(1+(N−1)ρ). With ρ = 0.02 and N = 100 it is 1.73.
  - **Long-run tests (citing Jegadeesh & Karceski):** even a 25% five-year abnormal return in 200 firms is
    rejected less than 50% of the time.
  - Verified? Yes, from the PDF text.

- **Kolari & Pynnönen (2010)**, "Event study testing with cross-sectional correlation of abnormal returns," *RFS*
  23(11), 3996-4025. https://ideas.repec.org/a/oup/rfinst/v23y2010i11p3996-4025.html
  - Claim: when events cluster on the same date, even low cross-correlation of abnormal returns makes tests
    over-reject seriously. A later paper by the same authors says ρ ≈ 0.05 is already enough. They propose an
    adjusted BMP t-statistic, and portfolio tests lose power.
  - Verified? Yes for the abstract. The 0.05 figure is via a snippet of the later paper.

- **Xiang (1993)**, "The choice of return-generating models and cross-sectional dependence in event studies,"
  *Contemporary Accounting Research* 9(2), 365-394.
  https://ideas.repec.org/a/wly/coacre/v9y1993i2p365-394.html
  - Claim: in same-industry, same-date samples, an industry factor explains on average 6.7% of daily market-model
    residual variance (11.5% weekly). That implies pairwise residual correlation of roughly 0.07 after removing the
    market only.
  - Verified? Yes, from the abstract.

---

## Power arithmetic for our setup

**Assumptions:**

- daily residual s.d. σ = 2%
- K = 44 events, N = 271 firm reactions, so about m = 6.2 firms per event, all on the same date and often in the
  same commodity
- within-event pairwise residual correlation ρ
  - market-only adjustment, same industry: about 0.07 (Xiang 1993)
  - same commodity with a shared cycle factor: likely 0.2-0.3, which fits our placebo result where 18% of placebo
    pairs hit |t| ≥ 2

**Formulas:**

- σ_CAR(L days) = σ·√L
- design effect: DE = 1 + (m−1)ρ
- standard error of the mean CAR: SE = σ·√L · √(DE / N)
- minimum detectable effect (MDE), two-sided 5% test: 1.96·SE for 50% power, 2.80·SE for 80% power
- for a hit rate p, SE = 0.5·√(DE/N), with the same 1.96 and 2.80 multipliers

| Test (ours) | L (days) | N | σ_CAR | DE (ρ = 0.1 → 1.5; ρ = 0.3 → 2.6) | SE of mean | MDE, 80% power |
|---|---|---|---|---|---|---|
| Event, days 0-1 | 2 | 271 | 2.8% | 1.5-2.6 | 0.21-0.28% | **0.6-0.8%** |
| Event, days 0-5 | 6 | 271 | 4.9% | 1.5-2.6 | 0.37-0.48% | **1.0-1.4%** (×1.4 if the event raises variance, i.e. 1.4-2.0%) |
| Second-order drift, days 2-20 | 19 | 241 | 8.7% | 1.5-2.6 | 0.69-0.91% | **1.9-2.6%** |
| Direct-firm drift, days 2-20 | 19 | 30 | 8.7% | about 1 (different events) | about 1.6% (we observed t 1.3 on +2.7%, which implies SE ≈ 2.1%) | **about 5-6%** |
| Hit rate, 271 reactions | n/a | 271 | n/a | 1.5-2.6 | 3.7-4.9 pp | **detect ≥ 60-64% (80% power), ≥ 57-60% (50% power)** |
| Hit rate, 241 drift calls | n/a | 241 | n/a | 1.5-2.6 | 4.0-5.2 pp | **≥ 61-65%** |

How to read the table:

- **Days 0-5 hit rate.** We found 132/271 = 48.7%. Even fully independent reactions (SE 3.0 pp) could only rule
  out hit rates above about 55%. The test cannot tell 50% from 55%.
- **Second-order drift.** We found a hit rate of 55.2% (vs 46.7% on placebo dates) and a mean of −0.3% (t −0.3).
  An honest SE is about 0.8-1.0%.
  - The literature's plausible effect sizes for indirectly hit firms are:
    - Barrot-Sauvagnat customers: about 1%
    - potash competitors: ±0.35-0.55%
    - customer-momentum drift after 2005: about 0.6%/month EW and roughly 0 VW, which is about 0.4% over 19
      trading days
  - All of these are **2-5× below our MDE**.
- **Samples needed.** To detect a 0.5% signed drift over days 2-20 at 80% power with DE = 1.5:
  N ≈ (2.8 × 8.7 / 0.5)² × 1.5 ≈ 3,600 firm-events, or about 580 events at 6 firms each. A 53% hit rate needs
  about 3,300 calls.
- **Monthly forecasting test.** We found 50.85% on 10,628 calls, p 0.08 assuming independence. The calls share
  months and commodities. With, say, 45 firms × the same commodity move per month, DE could be 5-20, which takes
  the p-value to about 0.4-0.7. The raw p overstates the evidence. Economically, a 0.85 pp edge on a roughly ±6%
  monthly move is about 0.1%/month before costs.
- **"Explaining" regressions.** We found 18% of placebo pairs at |t| ≥ 2. This is exactly the √(1+(N−1)ρ) t-stat
  inflation Kothari & Warner describe. The 51/57 sign result should be judged against placebo pairs, not against
  5%.

---

## What this means for us

1. **Speed.** For widely reported news, prices move within minutes in futures (EIA crude, USDA corn, Chilean copper
   strikes within days). Large stocks move within seconds to 30 minutes. Our dated shocks are public news (wire
   stories, company statements), so the literature's default is that they are priced on day 0, or day 1 at the
   latest. A day-close event study measured from "what was published by when" is therefore already late for the
   first-order effect. Any edge would have to come from *slow diffusion* to linked firms, not from the shock itself.
2. **The drift literature is real but shrinking.**
   - Direct-firm glitch drift (Hendricks-Singhal, -10% over the year after) is a 1989-2000 long-horizon BHAR
     result, and those tests are weak and poorly specified.
   - Linked-firm drift (Cohen-Frazzini) was large before 2005 and then about halved (EW) or vanished (VW). Ali &
     Hirshleifer absorb it into shared-analyst momentum.
   - Earnings drift is gone for non-microcaps (Martineau).
   - McLean-Pontiff: published anomalies lose about 58% after publication.
   - Our firms are large, well-followed commodity producers and food/retail giants: the segment where drift is
     weakest.
3. **Competitor signs are ambiguous.** A competitor's reaction nets contagion (shared risk, shared regulation)
   against competitive gains: higher prices, market share. Lang-Stulz, potash and Fukushima all show contagion often
   dominates or cancels out. A rule that signs competitors "+" will be right only about half the time, which matches
   our 49%.
4. **Commodity-to-equity signs depend on the state of the cycle** (Jacobsen et al., Driesprong et al.). A fixed
   sign per link is a crude target.
5. **Power is the binding constraint.** With 44 clustered events we can detect only effects of about 1-2.5% CAR,
   or hit rates of about 60% or more. Effects the literature finds for indirect links are 0.3-1%. Our null results
   are what we would expect *whether or not* a small true edge exists. They are not evidence of absence.

## What would be needed for an edge

- **More events, much more.** Use roughly 500-1,000 dated shocks, not 44, to resolve effects of about 0.5%. That
  means scraping systematically (e.g. every mine strike, plant outage and frost in a news archive) rather than
  hand-curating.
- **Higher frequency at the start of the event.** Measure the first link (commodity futures reaction) intraday, and
  measure linked-firm reactions from the futures move onward. The literature says the futures move is priced within
  minutes to days. The question is whether *linked equities* follow over days 1-20.
- **Remove the commodity factor.** Use abnormal returns net of market *plus* industry or commodity factor returns
  (Xiang 1993; our 18% placebo rate). Use clustering-robust tests: the Kolari-Pynnönen adjusted BMP test, or
  calendar-time portfolio t-stats. Placebo dates belong in every test, not just one.
- **Use magnitude, not sign.** Use signed returns weighted by predicted exposure (share of revenue or cost in the
  shocked commodity). Hit rates throw away most of the information.
- **Target where inattention is plausible:**
  - small or foreign-listed firms, less-covered ones (no shared analyst with the shocked firm), and 2nd/3rd-order
    links (Carvalho et al. find real sales effects there)
  - announcements on busy news days or Fridays (DellaVigna-Pollet, Hirshleifer-Lim-Teoh)
  - slow-moving shocks such as drought trends (Hong-Li-Xu)
- **Expect it to be small and possibly already arbitraged.** Even if it exists, the post-2005 evidence suggests a
  value-weighted edge near zero for large caps after costs.

## Verdict

- **(1) Inherent efficiency: supported strongly for first-order effects** (the shock's own price impact is gone
  within minutes to a day). **Supported moderately for second-order, linked-firm effects** (the drift exists in
  older samples, but has decayed post-2005 and post-publication, especially for large caps).
- **(2) Data: supported strongly as the reason our tests cannot *distinguish* a small real edge from none.** With
  44 clustered events and about 270 reactions, MDEs are about 1-2.5% CAR, or about 60% hit rates. Plausible effects
  are 0.3-1%.
- **(3) Technique: supported moderately.**
  - Sign-only targets waste power and mis-sign competitors.
  - Not removing the commodity factor inflates t-stats (our 18% placebo rate).
  - Monthly averages and day-close windows miss the pricing window.

**Bottom line:** fixing (2) and (3) would let us measure the effect properly. The literature predicts that what we
would then find is a small, mostly arbitraged effect, which is explanation (1). Our current nulls are mainly a power
problem (2), not proof of (1).
