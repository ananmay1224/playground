# Country trade layer

## What it is

Each country's exports of an HS code, as reported to UN Comtrade, one file per code
and year. It sits underneath the company graph, so when an event hits a country with
no plants in the atlas, impact still gets a sourced number: that country's share of
world exports. That is evidence tier 2, `statistical` (see [events](events.md)).
Shares are computed in `atlas/trade.py` and never stored.

```sh
.venv/bin/python tools/comtrade.py 2020-2024          # fetch every code in data/materials/
.venv/bin/python tools/comtrade.py partners 2022-2024 100199   # who exports to whom (see flows.md)
.venv/bin/python -m atlas trade dram                  # top exporters of DRAM's HS code
.venv/bin/python -m atlas country UA --as-of 2022-03-01
```

Materials link to codes through `hs_codes` on the material (see [nodes](nodes.md)).

## Schema

`data/trade/<hs>/<year>.yaml`, written by `tools/comtrade.py`:

```yaml
source: comtrade-exports-2023
hs: "854232"
description: "Electronic integrated circuits; memories"   # optional
period: "2023"
flow: export
unit: USD
rows:
  - {country: "CN", value: 5.576e+10, released: 2024-04-07}
  - {country: "TW", value: 2.02e+10, released: 2024-10-16, notes: "reported as 'Other Asia, nes' (Comtrade 490)"}
  - {reporter: 899, value: 1.2e+06, released: 2024-06-01}   # a Comtrade area with no ISO code
```

### `TradeRelease`

| field | meaning |
|---|---|
| `hs` | 6-digit HS code, same as the folder |
| `period` | the year, same as the filename |
| `source` | source id. One per year: `comtrade-exports-<year>` |
| `flow` | one of `TRADE_FLOWS`: only `export` so far |
| `scope` | one of `TRADE_SCOPES`: `world` (default, `<year>.yaml`: each reporter's exports to the world) or `partners` (`<year>-partners.yaml`: who exports to whom, read by [flows](flows.md)) |
| `unit` | `USD` (Comtrade's primary value, FOB for exports) |
| `description` | what the code covers, in Comtrade's words |
| `rows` | `TradeRow`s, every reporter with a non-zero value |
| `notes` | free text |

### `TradeRow`

| field | meaning |
|---|---|
| `value` | exports to World, in `unit` |
| `country` | ISO alpha-2, quoted (`"NO"` unquoted is YAML for false) |
| `reporter` | Comtrade's numeric code, only for reporters with no ISO country |
| `released` | when that reporter first published this year in Comtrade |
| `partner` | `partners` files only: the importing country. `country` is then the exporter |
| `weight` | `partners` files only: net weight in kg, when the reporter gave one. Missing means unknown, never 0 |
| `mirror` | `partners` files only: the row comes from the importer's report, for an exporter that doesn't report (Russia since 2022). Valued CIF, so a few percent higher than the exporter's FOB figure would be |
| `notes` | free text |

### Functions

| function | does |
|---|---|
| `load_trade(ds, scope="world")` | read and check every file of that scope: `({hs: [releases, oldest first]}, errors)`. Callers that want world totals get only those, so partner rows never leak into export shares |
| `check_release(rel, ds, ...)` | the checks below, for one release |
| `visible(rel, ds, as_of)` | the rows known on `as_of` |
| `latest(trade, hs, ds, as_of, countries)` | the newest year usable for those countries |
| `export_share(trade, hs_codes, countries, ds, as_of)` | the countries' share of world exports, as `low`–`high` |
| `top_exporters(trade, hs, ds, as_of)` | the biggest exporters, for `atlas trade` |

In impact, a hit material's `trade` list holds one entry per countries footprint
that used this layer: `share` (`low`, `high`, tier 2), `denominator` (which HS
code), `period`, `sources`, `countries`, `hubs`, `underreported`, `exports`,
`world`, `hs_shared_with`, and `reporters_not_yet_released`. `substitution` gains
`other_exporters_share`: the rest of world exports, as a range.

## Decisions

- **UN Comtrade first, not BACI.** Comtrade's preview API needs no key and returns
  every reporter for one code and year in one call. BACI reconciles exporter and
  importer reports, which fixes non-reporters and Taiwan, but it ships as
  multi-gigabyte yearly files. Comtrade was enough to build and test the layer.
- **Trade fills in only for materials the graph has no producers for.** A countries
  footprint uses trade data for a material only when no site of that material matched,
  no `share_of_world` was given, and the graph knows no producer of it at the event's
  start. Where the graph has producers, a country with no plants really has none of
  the material, and an HS code is far broader: Korea exports $36B of HS
  854231 (processors and controllers), none of it notebook CPUs. So the order is:
  sites (tier 1), then a stated share (tier 0), then trade (tier 2).
- **A stated share beats trade data.** HS codes lump materials together. Ukraine is
  2.3% of world exports of HS 280429 (all rare gases, mostly helium and xenon by
  value) but 45–54% of chip-grade neon by the sources in
  `data/events/ukraine-neon-2022.yaml`. That's also why the result names its
  `denominator`, and `hs_shared_with` flags codes shared by two materials (DRAM and
  NAND are both 854232).
- **Exports aren't production.** A share of world exports leaves out what a country
  makes and uses itself, and counts goods assembled there from imported parts. Both
  are reasons a tier-2 number ranks below a reported one.
- **Re-export hubs count as 0 at the low end.** `REEXPORT_HUBS` (HK, SG, NL, BE, AE)
  export a lot that was made elsewhere, and Comtrade doesn't split it out for them:
  Hong Kong reports no re-export flow at all, yet it's 17% of world memory exports.
  Their exports count in full at the high end. Unknowns widen ranges.
- **Taiwan is a floor.** Taiwan doesn't report to Comtrade. Its row is Comtrade's
  "Other Asia, nes" (code 490), which holds only part of its trade: $17B of HS 854231
  in 2024, far below its own customs figures for chips. `UNDERREPORTED` makes the high end
  unknown for any footprint that includes it. Its missing exports also shrink the
  world total, so every other country's share leans high. (#27)
- **Every reporter is kept, with its own release date.** World exports are the sum
  of the rows, so dropping small reporters would change every share. Reporters
  release a year over many months (2021 ran from January 2022 to September 2026), so
  one date per year would either leak data into backtests or hide it for years. Under
  `as_of`, the code uses the newest year in which every footprint country had
  released. Reporters still missing that year widen the range: the low end adds
  their previous-year exports to world, and the high end leaves them out.
- **`released` errs late.** It's Comtrade's `firstReleased` for the reporter's
  current dataset, so a later revision moves it later (Korea's 2023 data shows
  January 2025). For a backtest that's the safe direction. The values are the
  current revision, not what was first published.
- **No year after the event.** Impact passes the event's start year as `until`, so a
  2021 fire isn't judged on 2024 trade.
- **Tiny exporters are left out.** Below `TRADE_MIN_SHARE` (0.1% of world exports) a
  country doesn't count as exposure, so a landslide in a country that exports a few
  laptops doesn't read as a laptop shock.
- **The fetcher is separate.** Only `tools/comtrade.py` touches the network. The
  atlas reads the files, so impact stays deterministic.

## Validation

`load_trade` (run by `atlas validate`, `atlas impact`, and `tests/test_trade.py`)
rejects:

- unknown fields in a file or a row
- an `hs` that isn't 6 digits or doesn't match its folder, a `period` that isn't a
  year or doesn't match the filename, an unknown `source`, a `flow` outside
  `TRADE_FLOWS`, a file with no rows
- a row with both or neither of `country` and `reporter`, a country that isn't ISO
  alpha-2 or is listed twice, a negative value, a `released` that isn't a date
- a `scope` outside `TRADE_SCOPES`, or a file name that doesn't match it
  (`<year>.yaml` for `world`, `<year>-partners.yaml` for `partners`)
- in a `partners` file: a row without both `country` and `partner`, a partner that
  isn't ISO alpha-2, a country exporting to itself, a negative weight, or the same
  pair twice. In a `world` file: any `partner`, `weight` or `mirror`

## Open questions

- **Taiwan and other non-reporters.** Fill Taiwan from its own customs statistics or
  BACI's mirror data. Russia hasn't reported since 2021, so 2022-2024 wheat, ammonia
  and gas world exports leave out one of the largest exporters. Partner files already
  fill Russia from its importers' reports (`mirror`); world files don't yet. (#27)
- **Sanctions and trade flows.** Partner files exist now (see [flows](flows.md)); the
  `flows` event footprint that reads them doesn't. (#17)
- **Area footprints.** An earthquake's circle doesn't map to a country share yet:
  only `countries` footprints use this layer. (#28)
- **Mineral production.** USGS mine output would cover raw materials that trade
  data misses, for materials the graph doesn't model. (#29)
