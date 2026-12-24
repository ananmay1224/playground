# Natural-hazard scores per country (draft research)

Status: research only, parked for later as #41. Nothing here is loaded by `atlas/`.
See "To integrate" below.

## What's here

- `scores.yaml`: INFORM Risk Index scores for the 10 countries that have plants in
  the atlas (CN, CR, IE, IL, JP, KR, MY, SG, US, VN), for every edition from 2016
  to 2026 plus the 2024 mid-year update. Per country: the natural-hazard score and
  its five parts (earthquake, flood, tropical cyclone, tsunami, drought), plus
  INFORM's overall risk score for reference.
- `fetch.py`: re-fetches the raw scores from the INFORM API. Run it with
  `python3 -I fetch.py <out_dir>`, then rebuild the table.

## Source

INFORM Risk Index, European Commission Joint Research Centre (DRMKC). Free, open,
and with an unauthenticated API:

```
https://drmkc.jrc.ec.europa.eu/inform-index/API/InformAPI/workflows/GetByWorkflowGroup/INFORM2025
https://drmkc.jrc.ec.europa.eu/inform-index/API/InformAPI/countries/Scores/?WorkflowId=482&IndicatorId=HA.NAT.EQ
```

Indicator ids: `HA.NAT` (natural hazard), `HA.NAT.EQ`, `.FL`, `.TC`, `.TS`, `.DR`, and
`INFORM` (overall). Scores run 0 to 10; higher means more exposed.

## Findings

1. **Taiwan isn't covered.** INFORM scores only the 191 UN member states, and
   Taiwan isn't one. It's the most important country in the atlas (most leading-edge
   logic, a large share of DRAM), so it needs another source. See "Taiwan" below.
2. **Use the edition that existed at the time.** Each edition re-computes the past
   with its own method and labels them like "INFORM Risk 2025 - 2018". Those
   back-calculated years are not what was published in 2018. The scores also move
   with method changes, not just with the world:
   - South Korea's earthquake score went from 0.1 to 7.3 in the 2020 edition.
   - The 2024 edition reworked floods: Japan went from 3.9 to 7.8 and Israel from
     2.3 to 0.3.
   A backtest that reads the latest edition would see risks nobody had scored yet.
3. **The natural-hazard score is the one to use, not the overall score.** The overall
   INFORM score folds in vulnerability and coping capacity, which is why Japan scores
   a low 2.1 overall despite the highest earthquake, tsunami and cyclone scores. For
   "will a plant get hit", `natural` and its parts are the relevant numbers.
4. **It measures people, not factories.** The hazard scores are built from how many
   people live in each hazard zone (e.g. people exposed to earthquake shaking of
   intensity VI and VIII, cyclones of category 1 and 3). A country can score high
   because of a hazard far from its fabs. Country level is a first step; per-plant
   scoring is the real answer for this atlas.
5. **The scores are coarse and slow-moving.** Most numbers didn't change between
   2020 and 2023. Treat them as a background signal, not a forecast.

## Publication dates (needed for `--as-of`)

The API gives each edition's internal "data saved" date (`saved`), but not its public
release date. Two editions are verified:

| edition | saved | public by | evidence |
|---|---|---|---|
| 2026 | 2026-03-23 | 2026-04-21 | DKKV announcement of the new index |
| 2024 | 2023-09-12 | 2024-03-15 | INFORM Report 2024 (JRC136641) presents it; may have been public earlier |

The rest have `public_by: null`. Before using them in backtests, either verify a date
per edition (the INFORM annual reports, or launch news) or adopt a conservative rule.
Using `saved` as the publish date risks look-ahead: the 2026 edition went public about a
month after its save date.

## Taiwan

Options to check next. None of these are verified yet:

- **Per-plant scoring from gridded hazard maps.** This covers Taiwan automatically,
  since every plant has coordinates. Candidates: the Global Earthquake Model's global
  seismic hazard map, WRI Aqueduct flood maps, and the IBTrACS cyclone track archive.
  Check each one's licence before use (some GEM products are non-commercial).
- **Taiwan's own sources**, e.g. the Central Weather Administration's seismic hazard
  data, for a Taiwan-only country score.

## To integrate (after the other sessions finish)

- Store the scores as a dated country-level release, like `data/trade/<hs>/<year>.yaml`.
  `data/places/countries.yaml` already says country facts should attach there.
- Add a `docs/model/` doc for it and a check in `tests/test_docs.py`.
- An analysis that combines hazard with country shares, e.g. "between X% and Y% of
  world DRAM is made in countries with earthquake score 7 or higher".
- Show the scores in the map's country tooltip.
- Backtest against `data/events/hualien-earthquake-2024.yaml`. This needs a Taiwan
  score, so it depends on the Taiwan source above.
