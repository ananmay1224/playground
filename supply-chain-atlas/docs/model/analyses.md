# Analyses

## What it is

Everything the atlas concludes is computed in `graph.py` by the `Atlas` class, from
the loaded dataset and an optional `as_of`. Nothing writes back to `data/`. The CLI
(`tree`, `risk`) and the web export both call these methods.

## Queries

| method | returns |
|---|---|
| `edges(type, src, dst)` | visible edges of a type, optionally filtered by their ends |
| `company_of(node)` | the node itself for a company, the operator at `at` for a facility, or a site's company. A sector-level site stands for itself |
| `site_nodes(material)` | visible production sites of the material: company-level ones, then plants |
| `known_for(company)` | materials it has sites for, plus hand-entered tags marked unverified |
| `visible_shares(site, basis)` | a site's `shares` whose sources are visible at `as_of` |
| `inputs(material)` | direct `input_of` parents |
| `upstream(material)` | every material feeding in, at any depth |
| `producers(material, basis)` | one `Producer` per company (with its `sites`), with its latest visible share. Plant sites' shares are summed into the company |
| `market_producers(material)` | producers with shares, falling back to parent materials. Returns `(via, rows)` |
| `concentration(material)` | HHI, coverage, top producer |
| `exposure(material)` | for each upstream producer, its largest share of any input |

The map-layer methods (`sites`, `plant_fractions`, `site_links`, `country_shares`,
`countries`) are covered in [sites](sites.md).

## Decisions

- **Risk is computed, never stored.** See the [index](../README.md).
- **Parent fallback is limited to known makers.** When a material has no shares,
  `market_producers` walks up `parent` and uses the parent's shares, but only for
  companies known to make the child. UMC's share of all logic wafers says nothing
  about the leading edge, which it doesn't make. The result is labeled `via`. For the
  leading edge this understates concentration until we find a sourced figure (#9).
- **HHI is a lower bound, and it reports coverage.** HHI is the sum of squared
  percentage shares (0 to 10000). Above 2500 is "highly concentrated" by US antitrust
  convention. Producers without a share are left out, so `coverage` says how much of
  the market the known shares account for. Read an HHI with low coverage as "at
  least".
- **One denominator per HHI.** Shares are grouped by (basis, denominator, period),
  and the group that covers the most of the market is used. Mixing groups would add
  revenue shares to unit shares.
- **Exposure is deliberately crude.** It's a first "who could hurt this material"
  list: the maximum share, not weighted by cost share or substitutability. Replace it
  once shocks are modeled, and document the replacement in `shocks.md`.

## Not built yet

- **Substitutability.** It will be computed from the facts listed in
  [edges](edges.md): spare capacity, `qualified_for`, and `substitutes`.
- **Shock simulation and pricing.** These need volumes and `cost_share`. Write
  `shocks.md` when they're added.

## Open questions

- **Leading-edge share.** No sourced share of production at 7 nm and below, so the
  parent fallback understates concentration. (#9)
- **Input shares.** Silicon wafers, polysilicon, neon, display panels, and Li-ion
  cells have no producers yet, so `concentration` and `exposure` can't see them. (#8)
