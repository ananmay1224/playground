# Literature: economic links between firms and return predictability

Angle: does information travel slowly along supply chains, and when does that give a forecastable edge?
Compiled 2026-12-25. "Verified" means I checked the number against the paper's text (full PDF or the
publisher's abstract). "Abstract only" means I read the abstract but not the tables. "Unverified" means I
couldn't get to a primary source.

## Findings

### Core papers on slow diffusion along economic links

- **Cohen & Frazzini (2008), "Economic Links and Predictable Returns", J. Finance 63(4):1977-2011.**
  https://doi.org/10.1111/j.1540-6261.2008.01379.x (PDF read: https://tevgeniou.github.io/EquityRiskFactors/bibliography/SuppyChainReturns.pdf)
  - *Claim:* the customer's return in month t-1 predicts the supplier's return in month t ("customer momentum").
    The proposed cause is limited attention.
  - *Sample:* 1980/81-2004, 288 months. Links come from Compustat segment files: customers above 10% of the supplier's sales,
    hand-matched to CRSP. In total 30,622 firm-year links, or 11,484 unique supplier-customer pairs. A typical year
    has 918 supplier firms (min 390, max 1,470) and 433 customers. About 1.6 customers per firm.
  - *Effect:* a value-weighted quintile long-short earns 1.58%/month raw (t 3.79). Its 3-factor alpha is 1.55% (t 3.60)
    and its 4-factor alpha 1.37% (t 3.12). Equal-weighted alpha is 1.3% (t 4.93). After hedging out own momentum,
    industry momentum, reversal and lead-lag in regressions, the effect is about 0.88%/month. Most of the profit
    comes from the short leg, i.e. slow reaction to bad news. Event-time returns build over the following months
    and do not reverse.
  - *Subsamples:* VW 1.96%/month in 1981-92 vs 1.27% in 1993-2004 (t 1.99). EW is 0.70% (t 1.66) in 1993-2004.
    The effect was already shrinking inside the paper's own sample.
  - *Heterogeneity:* the effect is weaker when mutual funds hold both firms (common ownership). It survives when
    the supplier is larger than the customer.
  - *Costs:* not computed in the paper. The authors only note that the regression-weighted version is hard to
    implement.
  - **Verified** (full text).

- **Menzly & Ozbas (2010), "Market Segmentation and Cross-predictability of Returns", J. Finance 65(4):1555-1580.**
  https://doi.org/10.1111/j.1540-6261.2010.01578.x ; Internet Appendix https://afajof.org/wp-content/uploads/files/supplements/Internet_Appendix_to_Market_.pdf
  - *Claim:* last month's returns in an industry's supplier industries and customer industries predict its
    returns. Links come from the BEA benchmark input-output tables (about 60-80 industries). The effect is weaker
    where there are more informed investors (higher analyst coverage and institutional ownership).
  - *Effect (Internet Appendix Table IA.V):* VW industry portfolios, top minus bottom quintile, sorted on last
    month's related-industry return. Supplier strategy 6.6%/yr (about 0.55%/month, Sharpe 0.59). Customer strategy
    6.5%/yr (Sharpe 0.48). Composite 7.8%/yr (Sharpe 0.59). With 1-month formation and 1-month holding, t is
    roughly 3.4-4.3. Longer holding periods give weaker results.
  - *Stock-level regressions:* customer t about 4.1, supplier t about 5.0, according to the Chen-Zimmermann and
    JKP documentation spreadsheets.
  - *Sample period:* 1963-2005 per the JKP sheet. The Chen-Zimmermann sheet gives 1986-2005 for the stock-level test.
    **Sample period unverified**; I could not get the main paper.
  - *Costs:* not reported in what I read.
  - **Partly verified** (appendix tables and abstract).

- **Hong, Torous & Valkanov (2007), "Do Industries Lead Stock Markets?", J. Financial Economics 83(2):367-396.**
  https://doi.org/10.1016/j.jfineco.2005.09.010 (WP read: https://escholarship.org/uc/item/6x49x543)
  - *Claim:* lagged monthly returns of 34 industry portfolios predict next month's market return. Metal and
    petroleum predict with a negative sign and reach out to 2 months.
  - *Sample:* US 1972-2001 baseline, extended back to 1946. Also the 8 largest non-US markets.
  - *Effect:* 8 of 34 industries significant at 5% and 13 at 10%. With 34 tests, about 3-4 would pass at 10% by
    chance. For retail, a 2-sd shock moves next month's market by about 2% (45% of market sd). For metal and
    petroleum the effect is about 28% of market sd.
  - *Robustness:* in the split-sample check, about half the industries keep their predictive power.
  - **Verified** (2002 WP text; published numbers may differ slightly).
  - *Replication:* **Tse (2015), "Do industries lead stock markets? A reexamination", J. Empirical Finance 34:195-203**,
    https://doi.org/10.1016/j.jempfin.2015.10.003. It rebuilds the test on revised data and finds the results much
    weaker, in line with market efficiency. It also finds the market leads industries more than the reverse.
    **Abstract only.**

- **Hou (2007), "Industry Information Diffusion and the Lead-lag Effect in Stock Returns", RFS 20(4):1113-1138.**
  https://doi.org/10.1093/rfs/hhm003 ; abstract https://ideas.repec.org/a/oup/rfinst/v20y2007i4p1113-1138.html
  - *Claim:* big firms' returns lead small firms' returns, mostly within the same industry. The effect is driven by
    slow reaction to bad news. It is stronger in small, less competitive and neglected industries, and it is linked
    to small firms' drift after big firms announce earnings.
  - *Sample and size:* weekly returns, 1972-2001. The weekly regression t is about 11, per the Chen-Zimmermann
    signal documentation.
  - **Abstract verified; numbers unverified** (paywalled).

- **Cohen & Lou (2012), "Complicated Firms", J. Financial Economics 104(2):383-400.**
  https://doi.org/10.1016/j.jfineco.2011.08.006 (WP read: https://www.fmg.ac.uk/sites/default/files/publications/DP683.pdf)
  - *Claim:* a "pseudo-conglomerate" is built from standalone firms weighted by the conglomerate's segment sales.
    Its lagged return predicts the conglomerate's next-month return. The same news is easy to price for simple
    firms and slow to reach complicated ones.
  - *Sample:* 1977-2009. About 98,000 firm-years: 68k standalone and 30k conglomerate. On average 2.64 segments.
  - *Effect:* decile long-short 0.95%/month VW (t 3.18) and 1.18% EW (t 5.51). No later reversal. The effect is
    larger for more complicated firms. Analysts show the same lag in their forecast revisions.
  - *Costs:* net of Nomura's transaction-cost estimates, returns are lower but the authors say they stay
    significant (net figure not extracted).
  - **Verified.**

- **Barrot & Sauvagnat (2016), "Input Specificity and the Propagation of Idiosyncratic Shocks in Production Networks", QJE 131(3):1543-1592.**
  https://doi.org/10.1093/qje/qjw018 (author manuscript: https://dspace.mit.edu/handle/1721.1/111134)
  - *Claim:* when a natural disaster hits a supplier's county, the customer's sales growth falls by 2-3 percentage
    points. The fall happens only when the input is specific (hard to substitute). Each $1 of sales the supplier
    loses costs the customer $2.40. The shock also spills over to the customer's other suppliers.
  - *Sample:* 1978-2013, 41 major US disasters. 139,976 firm-quarters (4,686 firms) and 80,574 customer
    firm-quarters (2,051 firms).
  - *Stock effect:* 1,082 firm-disaster events. Customer CAAR over trading days [-10,40] is -1.13% (t ≈ -1.98).
    Most of it comes in [-10,10]: -0.36% (t -1.91) for [0,10], then -0.18% (t -0.27) for [11,20], then about zero.
    Directly hit suppliers lose 2.46% (t -3.03) over the same window. Untreated customers are about zero.
  - *Point:* the market prices the indirect hit within about 2 weeks, and there is no exploitable drift after day
    10, even with 1,082 events.
  - **Verified.**

### Decay after publication and replications

- **McLean & Pontiff (2016), "Does Academic Research Destroy Stock Return Predictability?", J. Finance 71(1):5-32.**
  https://doi.org/10.1111/jofi.12365
  - *Claim:* across 97 published predictors, returns are 26% lower out-of-sample and 58% lower after publication.
    That implies about 32% decay from publication-informed trading. Predictors with larger in-sample returns decay
    more. Returns are higher in illiquid, high-idiosyncratic-risk stocks.
  - **Verified** (abstract and text).

- **Hou, Xue & Zhang (2020), "Replicating Anomalies", RFS 33(5):2019-2133.**
  NBER WP https://www.nber.org/papers/w23394 (slides read: https://conference.nber.org/conf_papers/f102921/f102921.slides.pdf)
  - *Method:* NYSE breakpoints and value weights, which damp microcaps.
  - *Customer momentum:* the 1-month version (Cm1) replicates at **0.79%/month (t 3.74)**, half the original
    1.58%. The 6-month version (Cm6) fails: 0.11% (t 0.84). The paper lists customer momentum as an anomaly whose
    size is "much lower than originally reported".
  - *Related signals:* segment momentum (Cohen-Lou) 6- and 12-month versions fail (t 0.88 and 1.87). Menzly-Ozbas
    supplier-industry momentum 6- and 12-month versions fail (t 1.11 and 1.80). From the slides I could not confirm
    whether the 1-month versions of Sm, Ilr, Sim and Cim replicated. The sample runs to about 2016, but this shows
    only how big the effect is in their data, not whether it lasted after 2004.
  - **Verified** (2018 conference slides; final RFS tables may differ slightly).

- **Jensen, Kelly & Pedersen (2023), "Is There a Replication Crisis in Finance?", J. Finance 78(5):2465-2518.**
  https://research.cbs.dk/en/publications/is-there-a-replication-crisis-in-finance/ ; factor list https://github.com/bkelly-lab/ReplicationCrisis (GlobalFactors/Factor Details.xlsx)
  - *Claim:* most of 153 factors replicate, including out-of-sample in 93 countries.
  - *Coverage of our signals:* **none of the supply-chain signals are among the 153.** Their factor-details sheet
    marks customer momentum and segment momentum as "unfeasible in global data". It marks Hou's lead-lag and both
    Menzly-Ozbas signals as "needs industry data". So JKP gives **no evidence either way** on these signals.
  - **Verified** (spreadsheet inspected).

- **Pinchuk (2018/2023), "Customer Momentum", arXiv 2301.11394.** https://arxiv.org/abs/2301.11394 (unrefereed)
  - *Sample:* Compustat links 1977-2018, 255,747 firm-month links across 4,746 firms. After merging, 145,489
    firm-months.
  - *Full sample:* decile long-short 1.22% EW (t > 4) and 1.06% VW (t ≈ 2.8).
  - ***Post-discovery, 2005-2018:*** the EW spread falls from 1.5% to 0.6% (marginal significance). The VW spread
    falls from 1.3% to 0.6% (not significant). No 5%-significant alpha. The customer-momentum factor has a
    negative return over 2005-2018.
  - *Lead-lag share:* about half or more of the effect is the big-to-small lead-lag. On the links where the customer
    is least big relative to its supplier, the effect is 2-4 times smaller.
  - **Verified** (full text). Caveat: not peer-reviewed.

- **Ali & Hirshleifer (2020), "Shared Analyst Coverage: Unifying Momentum Spillover Effects", J. Financial Economics 136(3):649-675.**
  https://ideas.repec.org/a/eee/jfinec/v136y2020i3p649-675.html (WP read: https://sites.uci.edu/dhirshle/files/2019/04/Shared-analyst-converage_0319_AH.pdf)
  - *Claim:* firms linked by shared sell-side analyst coverage give a "connected-stock" momentum factor with a
    1.68%/month alpha (t 9.67), US 1984-2015. Once that factor is controlled for, the alphas of customer, supplier
    and customer-industry, industry, geographic, segment and technology momentum become insignificant or negative.
  - *Recent half (2000-2015):* connected-stock momentum still earns 1.13% (t 4.48). **All but two of the other
    spillover factors are small or insignificant even on their own.**
  - **Verified.**

### Newer and data-vendor networks

- **Lee, Sun, Wang & Zhang (2019), "Technological Links and Predictable Returns", JFE 132(3):76-96.**
  https://doi.org/10.1016/j.jfineco.2018.11.008
  - *Claim:* returns of patent-similar firms predict the focal firm's return. EW decile long-short earns 117 bp/month
    (t 5.47) and VW 69 bp (t 3.19). The effect is stronger with low attention and high arbitrage costs.
  - *Later evidence:* subsumed by shared analyst coverage (Ali-Hirshleifer).
  - **Abstract and summary numbers verified.**

- **Agarwal, Leung, Konana & Kumar (2017), "Cosearch Attention and Stock Return Predictability in Supply Chains", Information Systems Research 28(2):265-288.**
  https://doi.org/10.1287/isre.2016.0656
  - *Claim:* supplier/customer links from **Bloomberg**. Lagged partner returns predict the focal stock only when
    Yahoo! Finance users rarely co-search the two firms. A low-co-attention strategy beats the all-partners strategy.
  - **Abstract only; numbers unverified.**

- **Wu & Birge (2014/15), "Supply Chain Network Structure and Firm Returns", SSRN WP.**
  https://www.econbiz.de/Record/supply-chain-network-structure-and-firm-returns-jing/10013034332
  - *Claim:* supplier momentum earns a 56 bp/month abnormal return. Customer momentum adds little once concurrent
    returns and own momentum are controlled for.
  - **Abstract via a secondary page only**. I could not confirm the data source (I believe Bloomberg SPLC).

- **Yamamoto, Kawadai & Miyahara (2021), "Momentum Information Propagation through Global Supply Chain Networks", J. Portfolio Management 47(8):197-211.**
  (journal DOI not checked) Summary: https://insight.factset.com/propagating-momentum-information-through-global-supply-chain-networks?hs_amp=true
  - *Claim:* uses **FactSet Revere**, about 27k listed companies globally. Customer momentum weighted by edge
    centrality works best using links up to 4 hops away. A 12-month customer return beats a 1-month one and needs
    less turnover.
  - **Unverified** (vendor summary only; no numbers seen).

- **Bloomberg Quant Research, "Supply chain customer momentum" white paper** (SPLC: 23k public firms, 800k+ relationships, backtests 2013-2018).
  https://www.bloomberg.com/professional/insights/data/supply-chain-customer-momentum
  - *Claim:* the effect is significant "in certain regions and over specific horizons". This is vendor marketing.
  - **Unverified** (page blocked; claims taken from a search snippet).

- **Shahrur, Becker & Rosenfeld (2010), "Return Predictability Along the Supply Chain: The International Evidence", Financial Analysts Journal 66(3):60-77.**
  https://rpc.cfainstitute.org/research/financial-analysts-journal/2010/return-predictability-along-the-supply-chain-the-international-evidence
  - *Claim:* in 22 developed markets, customer-industry returns lead supplier-industry returns.
  - **Abstract only.**

- **Breitung & Müller (2025), "Global Business Networks", JFE 166:104007.** https://doi.org/10.1016/j.jfineco.2025.104007
  - *Method:* LLM embeddings of the business descriptions of about 79k firms, giving *similarity* links, not
    supply-chain links.
  - *Claim:* peer-return portfolios built this way beat industry-classification peers; a secondary source quotes up to
    281 bp/month in global samples.
  - **Abstract only; the 281 bp figure is unverified.** Mentioned because text-built networks are the current frontier.

### Commodity price to equity (closest to our commodity-sign tests)

- **Driesprong, Jacobsen & Maat (2008), "Striking Oil: Another Puzzle?", JFE 89(2):307-327.**
  https://doi.org/10.1016/j.jfineco.2007.07.008 (WP read: https://repub.eur.nl/pub/1017)
  - *Claim:* last month's oil price change predicts next month's stock *market* returns, negatively, in 12 of 18
    developed markets and the world index. The effect is stronger when a few trading days are skipped between the
    oil change and the return month.
  - *Economic size:* a market-timing strategy in the 2003 WP earns about 4%/yr alpha after 0.10% switching costs.
  - **Verified** (2003 WP; published numbers may differ).

- **Jacobsen, Marshall & Visaltanachoti (2019), "Stock Market Predictability and Industrial Metal Returns", Management Science 65(7):3026-3042.**
  https://doi.org/10.1287/mnsc.2017.2933
  - *Claim:* metal returns predict the market, with a sign that depends on the business cycle. A 1-sd metal rise
    goes with about -1.5% next month in expansions and about +0.5% in recessions.
  - **Abstract and summary only.**

## What this means for us

1. **Every positive result used thousands of links and decades of data, in a cross-sectional long-short sort.**
   - Cohen-Frazzini: about 900 suppliers a year, 11,484 unique pairs, 288 months, roughly 260k firm-months. Even so,
     VW t was only about 3.6, and in their second half (1993-2004) t was about 2.
   - Pinchuk: 145k firm-months, and the post-2005 VW result is still insignificant.
   - Barrot-Sauvagnat: 1,082 events to get t ≈ 2 on a 1% effect.
   - We have 4 pairs (1,052 monthly calls), about 45 firms and 44 events: two to three orders of magnitude fewer
     link-months.

2. **The per-stock edge implied by the literature is a hit rate of about 51-51.5%, not 55%.** This is my own
   back-of-envelope, not from the papers.
   - Cohen-Frazzini's quintile spread of 1.58%/month, with about 11% monthly cross-sectional return sd, implies an
     information coefficient of about 0.05. The top and bottom quintile means are about 2.8 signal-sd apart.
   - For a normal signal, a sign hit rate is about 0.5 + arcsin(IC)/π. That gives **about 51.6% in-sample** and
     **about 50.6% post-publication** (0.6%/month, IC ≈ 0.02).
   - Detecting 51.6% at 2 standard errors needs about 3,900 *independent* calls. Detecting 50.6% needs about 28,000.
     Calls in the same month are correlated, so the real number is larger.
   - With 1,052 calls our smallest detectable hit rate is about 53%, an IC near 0.1. That is twice the original
     in-sample effect and about 5 times the post-2005 effect.
   - So our 49.7% supplier-to-customer result is fully consistent with a true 50.6-51.6% effect that we simply
     cannot see.
   - Likewise, our 50.85% of 10,628 commodity calls (p 0.08) is right where a real but tiny effect would sit. The
     calls are clustered by month and commodity, so the true p is higher than 0.08.

3. **The effect is concentrated where our firms aren't.**
   - Cohen-Frazzini's profit is mostly in small suppliers, bad news, low common ownership, and before 1993.
   - Pinchuk finds half or more is big-to-small lead-lag.
   - Hou: neglected industries. Agarwal et al.: low co-search. Cohen-Lou: complex firms.
   - Our pairs are large, heavily covered firms that are commonly co-owned and co-searched, such as Walmart. Those
     are the links the literature says are priced fastest.

4. **Salient shocks are priced fast.**
   - Barrot-Sauvagnat's customer reaction is mostly inside [-10,+10] trading days, with nothing significant after
     day 10.
   - That matches our day-0-5 event study (49%) and our second-order drift on days 2-20 (signed mean -0.3%, t -0.3).
   - Our "directly hit firms keep drifting" result (+2.7%, t 1.3, 30 cases) is in the range the literature would call
     noise at that sample size.

5. **Our 18% placebo significance rate is the common-factor problem the literature controls for.**
   - Cohen-Frazzini control for industry momentum. Ali-Hirshleifer show most link-momentum is one shared
     "connected stock" factor. Hong-Torous-Valkanov show metal and petroleum industries co-move with the market.
   - Without an industry or commodity-cycle factor, our "explaining" regressions overstate link-specific signal.

6. **The decay evidence is consistent.**
   - McLean-Pontiff: 58% average decay after publication.
   - Hou-Xue-Zhang: customer momentum is half its original size, and the 6-month version fails.
   - Pinchuk: VW insignificant 2005-2018, factor negative.
   - Ali-Hirshleifer: most spillover factors are insignificant on their own in 2000-2015.
   - Our price data run 2000-2026, almost all post-publication.

## What would be needed for an edge

- **Breadth.** Thousands of supplier-customer links refreshed yearly: Compustat segment customer files (about 900
  suppliers a year), FactSet Revere (about 27k firms), or Bloomberg SPLC (800k+ relationships). Even a hand-built
  atlas of 45 firms can't reach the roughly 10^4-10^5 effectively independent link-months needed to see a 50.6-51.6%
  hit rate.
- **Cross-sectional ranking, not sign calls.** Each month, rank all suppliers by their customers' last-month
  abnormal return and go long the top and short the bottom. Measure with factor-adjusted alpha. Weight links by share
  of sales. Use value weights or NYSE breakpoints so microcaps don't drive the result.
- **Controls.** Industry momentum, own momentum, short-term reversal, and size lead-lag (big leads small). Ideally
  also the shared-analyst connected-stock factor. Otherwise the "edge" is a known factor.
- **Target low-attention links.** Small or obscure suppliers of big customers, little common ownership or analyst
  co-coverage, multi-hop or complex links (Cohen-Lou, Yamamoto et al.), and specific inputs (Barrot-Sauvagnat).
  The literature says these are the only places it is still plausibly alive.
- **Timing.** Use daily returns and exact publication timestamps, not monthly-average commodity prices. Hong-Torous-
  Valkanov and Driesprong used month-end prices, and Driesprong finds a few-day skip strengthens the effect. For
  events, the window that matters is days 0-10.
- **Costs and out-of-sample discipline.** The surviving effect is roughly 0.3-0.8%/month gross on a high-turnover
  long-short book. It is concentrated in small, costly-to-trade names, so expect much of it to go to costs.
  Pre-register (as already done for the "keeps drifting" idea) and test only on post-registration data.
- **Aggregate alternative.** If the goal is to use commodity prices, the published edge is at *index* level: oil and
  metals predicting the market (Driesprong et al., Jacobsen et al.). That can be tested with our data at market or
  industry level without many links. Its post-publication record is unverified here.

## Verdict

**This literature mainly supports explanation (2): our data are too small. It partly supports (1): the remaining
effect is small, decayed, and absent for salient, large-cap links. Explanation (3), technique, matters for
measurement but would not by itself produce an edge.**

- **(2) Strong support.** Slow diffusion along economic links is real in large samples: Cohen-Frazzini,
  Menzly-Ozbas, Cohen-Lou, and Barrot-Sauvagnat for fundamentals. But it is only detectable with hundreds of firms a
  year over decades, and even then t is about 2-4. The implied per-stock hit rate is about 51%, which 4 pairs and
  about 1,000 calls cannot detect. Our null results are what the literature predicts for our sample size, *whether or
  not* the effect exists.
- **(1) Moderate support.** Customer momentum halved in replication and was insignificant VW after 2005 (Pinchuk).
  Most link-momentum factors are insignificant in 2000-2015 and are subsumed by one connected-stock factor
  (Ali-Hirshleifer). Disaster shocks to suppliers are priced within about 2 weeks (Barrot-Sauvagnat). For
  well-followed large firms and public, dated shocks, which is exactly our setting, the market looks close to
  efficient. "Inherently unattainable" is too strong, though: small, low-attention, complex links may still carry a
  little.
- **(3) Weak to moderate support.** Sign-only rules, monthly averages and no industry or commodity-factor controls
  cost power and contaminate the "explaining" results (the 18% placebo rate). Fixing them is necessary to measure
  anything correctly. But the literature's best techniques on full CRSP still give only about 0.6%/month VW
  post-publication, so better technique on 45 firms would not reveal an edge.

## Not verified / gaps

- Menzly-Ozbas main-paper sample period and stock-level coefficients.
- Hou (2007) magnitudes.
- Tse (2015) details beyond the abstract.
- Wu-Birge data source.
- Agarwal et al. numbers.
- Yamamoto et al. and the Bloomberg white paper numbers.
- Breitung-Müller's 281 bp figure.
- Final RFS numbers for Hou-Xue-Zhang (I used the 2018 slides).
- Cohen-Lou net-of-cost figure.
- No paper reports a sign "hit rate"; the 51-51.6% figure is my own conversion (see above).
