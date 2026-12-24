# Trade flows

## What it is

One view of who sends what to whom, at two levels of detail. A **country flow**
(Russia to Egypt, wheat, 2024) is a total from customs statistics. A **company
supply link** (a `supplies` edge, see [edges](edges.md)) whose two ends sit in those
two countries is a named **part** of that total. The **remainder** is the total
minus its parts. `atlas/flows.py` builds the view; the map draws country flows as
arrows between country centres, with a toggle between totals and remainders.

Production already works this way: a country's output is a total (`wheat@FR`), and a
named producer there is a part of it (see [nodes](nodes.md), #30). Trade uses the same
rule so the two never drift apart.

```sh
.venv/bin/python tools/comtrade.py partners 2022-2024 100119 100199 100590 120190
```

## Schema

Country flows are stored in the trade layer as `partners` files,
`data/trade/<hs>/<year>-partners.yaml` (fields in [trade](trade.md)):

```yaml
source: comtrade-partners-2024
hs: "100199"
period: "2024"
scope: partners
flow: export
unit: USD
rows:
  - {country: "CA", partner: "ID", value: 6.82e+08, weight: 2.423e+09, released: 2025-02-27}
  - {country: "RU", partner: "EG", value: 3.038e+09, mirror: true, released: 2025-04-17}
```

Company links stay `supplies` edges. Nothing about them changes. A `volume` on one
(`USD`, or `kg` / `t`) is what lets the remainder be computed.

### `Flow` (computed, never stored)

| field | meaning |
|---|---|
| `material`, `exporter`, `importer`, `period` | what moved, from which country to which, in which year |
| `value` | USD, summed over the material's HS codes |
| `weight` | kg, or None if any code's row had no weight |
| `mirror` | some of it comes from the importer's report |
| `released` | the latest `released` date among its rows |
| `sources` | the partner files' sources |
| `parts` | ids of the `supplies` edges inside it |
| `parts_value`, `parts_weight` | the parts' volumes that are comparable with the total (USD, and kg) |
| `unknown_parts` | parts with no comparable volume |
| `remainder_value`, `remainder_weight` | total minus parts, or None when any part has no volume |
| `over` | the parts add up to more than the total; the remainder is clamped to 0 |

### Functions

| function | does |
|---|---|
| `country_flows(trade, ds, material, as_of, until)` | country flows in the newest year, no later than `until`, that every HS code of the material has partner data for: `(year, {(exporter, importer): Flow})` |
| `flows(atlas, trade, material, as_of, until)` | country flows with company links attributed: `{material, period, flows, domestic, unplaced}` |
| `size(flow, basis)` | how big a flow is drawn: `FLOW_BASES` is `total` or `remainder` (falls back to the total where the remainder is unknown) |

`MASS` lists the volume units comparable with customs net weight.

## Decisions

- **A total is never shown or summed alongside its own parts.** Analyses and the map
  use either the total, or the named parts plus the remainder. This is the rule that
  stops double counting, for trade and for production alike.
- **Storage follows what the data is.** Country flows are bulk yearly statistics with
  a release date per reporter, so they live in the trade layer, keyed by HS code.
  Company links are curated, reported relationships, so they stay edges. Neither is
  copied into the other's store. edges.md's "only known supply links" stays true:
  a country flow never becomes a `supplies` edge.
- **One computed view joins them.** `flows()` places each company link in a country
  pair through its sites' countries, so a link that crosses levels (TSMC Taiwan to
  AMD's plant in Malaysia) needs no special case.
- **A link is attributed only when it falls in exactly one pair of different
  countries.** Within one country it's `domestic` (not trade). Spread over several
  pairs (a company-level edge whose plants are in different countries), or with an
  end that has no location, it's `unplaced`. Both are listed, never guessed.
- **No volume, no remainder.** Supply links have no volumes yet (#13). Until a part
  has one in USD or mass, the remainder is unknown and the total stands. That can
  attribute too little trade to companies, but it never counts any twice. Customs
  data gives value and net weight, so a link's volume in either can be carved out.
- **A known link with no customs record still counts.** If a company link falls in a
  country pair the partner files don't have (a small flow, or a material with no
  HS code), `flows()` keeps it as a flow with `value` 0 and the link as its part.
- **The exporter's report first, the importer's where the exporter is silent.**
  Comtrade has each flow twice and the two disagree (valuation, timing, and how each
  side classifies goods: Egypt books much of its Russian wheat as durum). Exporters
  are queried until they cover 95% of world exports; countries that stopped
  reporting (`MIRROR` in the tool: Russia) are filled from their partners' imports and
  marked `mirror`. The view sums a material's codes, so classification differences
  between wheat codes cancel out.
- **Flows don't enter graph walks yet.** Chain assembly, `risk` and `impact` read
  only the company graph and the world trade shares. Country flows are a map layer and
  a function so far. Whether walks should follow them is open (#40).
- **The page shows the biggest flows.** `export.py` keeps the 15 biggest flows per
  material and year (`FLOWS_PER_YEAR`), plus every flow that has company links in it.
  In "what was true" mode a quarter shows the newest year up to its own; in "what we
  knew then" only rows released by the end of the quarter.
- **The toggle is the viewer's choice.** `Remainder` (default) sizes each arrow by
  what's left after known company links; `Total` by the whole customs figure; `Off`
  hides them. Where a remainder is shown smaller than its total, the arrow is dashed.

## Validation

Partner files are checked by `load_trade(ds, scope="partners")`, which `atlas
validate` runs (see [trade](trade.md)). `tests/test_flows.py` covers attribution,
remainders, mirror rows and release dates.

## Open questions

- **Flows in graph walks.** Should assembly, risk and impact follow country flows
  (for example, Egypt's bread exposed to Russian wheat)? (#40)
- **Volumes on supply links.** No `supplies` edge has a `volume`, so no remainder is
  smaller than its total yet. (#13)
- **Re-export hubs.** A flow from the Netherlands or Singapore is partly someone
  else's goods. World shares handle this (`REEXPORT_HUBS`); flows don't yet. (#40)
