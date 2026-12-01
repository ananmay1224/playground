# Observations

## What it is

Every number in the atlas is an observation: a value, the period it describes, and
the source that reported it. There are two kinds. A `Quantity` is an absolute amount,
and a `Share` is a fraction of a named total. They live in lists on
[edges](edges.md), so an edge can carry the same measure across many periods.

Market data arrives as releases (one ranking table per quarter), so it's stored that
way: one **release file** per material and period under `data/obs/<material>/`, whose
rows attach to production sites (see [nodes](nodes.md)). Other numbers (a plant's
`share_of_company`, a supply edge's `volume`) can still sit inline on the site or edge.

## Schema

```yaml
Quantity: {value: 19.30e9, unit: USD, period: 2025-Q4, source: trendforce-dram-4q25}
Share:    {value: 0.36, basis: revenue, denominator: global DRAM revenue,
           period: 2025-Q4, source: trendforce-dram-4q25}
```

| field | Quantity | Share |
|---|---|---|
| `value` | number | 0 to 1 |
| `unit` | e.g. `USD`, `wafers/month` | — |
| `basis` | — | `revenue` / `units` / `volume` / `capacity` / `bom_cost` / `unstated` |
| `denominator` | — | what it's a share *of*, in words, e.g. `global DRAM revenue` |
| `period` | the time the number describes. See [time](time.md) | same |
| `source` | source id. See [sources](sources.md) | same |
| `estimated` | `true` if not reported directly | same |
| `forecast` | `true` if it's a projection published before `period` ended | same |
| `quote` | optional: the sentence or table row the number came from | same |

Where they appear: `capacity`, `output`, `volume`, `qty_per_unit`,
`transport.cost_per_unit`, and the supply timing fields (`lead_time_days`,
`buffer_days`, `shipment_interval_days`, all in days) are quantities. `shares`, `cost_share`,
`share_of_company`, `share_of_buyer_need`, and `share_of_supplier_output` are shares.

## Release files

```yaml
# data/obs/logic-wafer/2025-Q2.yaml
source: trendforce-foundry-2q25
period: 2025-Q2
shares: {basis: revenue, denominator: global foundry revenue}   # defaults for every row
output: {unit: USD}
total: {value: 41.718e9, unit: USD}   # what the listed rows add up to, as printed
covers: 0.97                          # their share of the market, as printed
rows:
  - {from: tsmc, shares: 0.702, output: 30.239e9}
  - {from: samsung, shares: {value: 0.073, estimated: true}, notes: "..."}
```

| key | meaning |
|---|---|
| `source`, `period` | defaults for every number in the file. The file name must start with the period: `2025-Q2.yaml`, `2023-Q1-restated.yaml`, `2019-Q1-forecast.yaml` |
| `shares`, `output`, `capacity`, `share_of_company` | defaults for that field (`basis` and `denominator`, or `unit`). A row gives a bare number or a full observation that overrides them |
| `forecast`, `estimated` | mark every number in the file |
| `total`, `covers` | the sum of the listed rows and the share of the market they make up, when the source prints them (top-10 tables) |
| `market` | the whole market's total, when the source prints it (tables with an "Others" row) |
| `rows[]` | `from` (a company, facility or site id with a site for this material in `data/sites/<material>.yaml`), the fields above, `quote`, `notes`, `estimated`, `forecast` |

## Decisions

- **Numbers are observations, not attributes.** "Samsung has 36% of DRAM" is
  meaningless without the period and source. Storing a list means a new quarter is an
  append, not an overwrite, and backtests can see what was known at the time.
- **Shares always name their basis and denominator.** Vendors report shares by
  revenue, units, or capacity, often without saying which. Shares are only summed or
  compared when basis, denominator, and period all match.
- **Use `unstated` rather than guessing.** If a source doesn't say what a share is
  of, record that. Mercury's CPU shares, for example, are x86-only, so Apple Silicon
  laptops fall outside the denominator.
- **Store absolute amounts as well as shares.** A shock can only be priced with
  volumes. Where a source gives both, store both. Check what a printed
  total covers before deriving anything from it: TrendForce's "$41.7B" for 2Q25 foundry
  is the top-10 sum, which its table says is 97% of the market (so ~$43B in all), and
  its 4Q25 NAND table says the top five are 89.9% of the market. Don't derive a share
  from revenue and present it as reported; mark it `estimated`.
- **One file per release, not one list per edge.** A new quarter is a new file, so
  the pull request diff is exactly what the release said, and old quarters are never
  touched. Edges stay as the structural facts (who makes what, and when).
- **Numbers are added, never edited.** When a source revises a figure (TrendForce
  restated 1Q23 foundry shares when it narrowed Samsung to Samsung Foundry), the
  revision is a new file citing the newer release. Analyses use the latest *published*
  version for a period, so a backtest before the revision still sees the original.
  Edit an existing number only to fix a typo against its own source.
  `python -m atlas validate --against main` lists numbers that changed.
- **Forecasts are marked, not dropped.** TrendForce's foundry rankings before 1Q21
  were projections published mid-quarter. They're what an analyst knew at the time,
  which is what backtests need, but they aren't actuals. `forecast: true` keeps them
  apart, and the page says so.
- **One denominator per series, with definition changes noted.** TrendForce changed
  what it counts several times (Samsung foundry without System LSI from 2Q23, calendar
  quarters from 1Q23, Chinese DRAM vendors from 1Q25). Each release file's comments
  say which applies. Splitting the denominator at every change would break the time
  series into fragments too short to use, and the revisions already carry the
  restated numbers.
- **Keep the quote.** `quote` holds the sentence or table row a number came from, so
  a reviewer can check it without opening the source. Keep it short: the repo is
  public.
- **`estimated` is the only way to skip a source.** It marks the number as ours, so
  it can be told apart from reported figures everywhere downstream.

## Validation

- A number with no `source` is an error unless it has `estimated: true`. A `source`
  must exist.
- `basis` must be one of the listed values. A share's `value` must be between 0 and 1.
- `shares` on one material with the same basis, denominator, and period can't add up
  to more than 100% (+1% for rounding).
- Unknown fields are errors. So is a non-numeric `value`. (PyYAML reads `6e+08` and
  `19.30e9` as strings; the loader converts them.)
- The same number (edge, field, period, basis or unit) twice from one source is an
  error. From two sources it's a revision, and only the newest counts toward the 100%
  check.
- In a release file: every row needs an existing site of the material, and the file name
  must start with `period`.
- Warnings (check against the source, then fix or leave):
  - a row whose revenue / share implies a market more than 5% off the other rows
    (plus the share's rounding: a share printed as "7%" can be half a point off)
  - listed shares that don't add up to `covers`, or outputs that don't add up to
    `total`
  - `market` (or `total` / `covers`) that disagrees with what the rows imply
  - a share moving more than 10 points from one quarter to the next
  - a number whose period falls outside its edge's `valid_from` / `valid_to`
  - `forecast: true` on a number whose source came out after its period ended
