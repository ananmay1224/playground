# Scenarios: what if a price moves?

## What it is

The price-link backtest ([backtests.md](backtests.md)) read the other way round. The
backtest asks whether the graph's signs match how shares moved. A scenario takes those
measured loadings as **exposures** and pushes a price move through them: if copper rises
20%, which listed companies gain or lose, through what part of their supply chain, and
roughly how much.

It answers a conditional question ("if X happens, who is hit?"), not a forecast ("will
X happen, and will the shares move next month?"). The backtests found that the second
can't be done from public supply-chain facts: markets price these links within a day.
The first is what the graph is demonstrably good at (every seller moved with what it
sells). It's useful for seeing what a view on a price implies, what a holding depends
on, or why a stock moved.

```sh
.venv/bin/python -m atlas scenario wb-copper 20          # who's exposed to copper +20%
.venv/bin/python -m atlas scenario wb-natural-gas-europe -30 --json
.venv/bin/python -m atlas scenario --company cf-industries   # everything one company depends on
.venv/bin/python -m atlas links --write                  # refresh web/backtest.js for scenario.html
```

## Schema

### `Exposure` (from `exposures`, one per informative link result)

| field | meaning |
|---|---|
| `company` | a listed company |
| `series` | a price series id ([prices.md](prices.md)) |
| `basis` | what the size rests on (`SCENARIO_BASES`, below) |
| `sign` | the graph's prediction: `+1` sells, `-1` buys, `0` no link |
| `role`, `depth`, `via`, `sites` | copied from the `LinkPrediction`: how the graph links them |
| `countries` | where those `sites` are, for the page's sentence |
| `verdict` | the link test's verdict (`confirmed`, `unclear`, `contradicted`, `spurious`) |
| `loading` | share log-return beyond the market per log-unit move in the price, from `LinkResult` |
| `low`, `high` | `loading` ± `SCENARIO_Z` standard errors |
| `listing` | `MIC:ticker` the loading was measured on |
| `n` | months measured |

`SCENARIO_BASES`:

- `measured`: the graph links them and the loading was measured.
- `graph_only`: the graph links them but there isn't enough share history to size it
  (direction only).
- `unexplained`: no link in the graph, yet the shares moved with the price
  (|t| ≥ `T_CUTOFF`). Shown apart, never mixed into the linked list.

Quiet placebos (no link, no co-movement) aren't exposures and are dropped.

### Functions

- `exposures(ds, results)`: link results → exposures, by the rule above.
- `share_move(loading, move)`: `exp(loading × ln(1 + move)) − 1`, the share move beyond
  the market for a fractional price move. Moves are clamped to −95% .. +`SCENARIO_MAX_MOVE`
  (+100%), the same as the page: a price can't fall to zero.
- `run(exposures, series, move)`: every exposure to one price with its implied move and
  range, measured rows first, largest first. This is what `atlas scenario` prints.
- `to_dict(e)`: JSON row.
- `payload(ds, results)`: what `scenario.html` reads, under `scenarios` in
  `web/backtest.js` (written by `page_payload`). Statistics only, as with the backtest.

## The rule (`SCENARIO_RULE`, now `scenarios-v1`)

1. Sizes come only from measured loadings. Nothing new is fitted; a scenario can't be
   more confident than the backtest it reads.
2. A contradicted link keeps its measured sign (CF Industries rises with European gas),
   flagged as a miss. Showing the graph's sign with the measured size would be
   invented.
3. An unclear link (range crosses zero) keeps its point estimate but is drawn striped,
   and the page says the size can't be told apart from no effect.
4. One price at a time. Exposures are never summed across prices.

## Decisions

- **Why log arithmetic.** The loading was measured on log changes, so a +20% price move
  is `ln(1.2)` log units. Linear `loading × 20%` would overstate big moves and allow
  impossible falls below −100%.
- **What the size means.** The loading is the sum of the same-month and next-month
  coefficients on the monthly-average price ([backtests.md](backtests.md#timing)), so
  the move is "beyond the market, over the month of the price move and the next".
  The page says so next to every number.
- **No summing across prices.** Each loading comes from a regression on one price and
  the market, so it also carries whatever moves with that price. Copper and aluminium
  both carry the metals cycle; adding a copper and an aluminium scenario would count it
  twice. A joint fit (#49) is the fix.
- **Unexplained rows are shown.** Hiding them would overstate how cleanly supply chains
  explain shares. They're real shared risk (aluminium smelters rise with copper) but not
  a supply-chain effect, so they sit in a separate, collapsed list. With 783 unlinked
  pairs, about 40 look linked by chance alone, so some are noise.
- **Not a forecast.** The page and the CLI say so every time. A scenario says what
  happens *if* the price moves; it never says it will.

## On the page

`scenario.html?view=price&series=<id>&move=<percent>` has a price picker grouped by
industry, a slider (−50% to +50%) with presets, and a line saying how often a monthly
move that big has happened since 2000, so a scenario reads as ordinary or extreme.
Rows are bars from zero to the expected move with a whisker for the range, in a
diverging blue (gain) and orange (loss) pair. Status colours stay for verdicts. Each
row says, in a sentence, how the company is linked ("Makes chocolate in Switzerland
from cocoa products, made from cocoa beans. A cost two steps up.").
`?view=company&company=<id>` turns it round: every price a company is linked to, sized
for a 10% rise. Clicking a row moves between the two views. The page does no analysis:
it multiplies `scenarios.exposures` by the move with the same formula as `share_move`.

## Validation

`tests/test_scenarios.py` checks the basis rule, the arithmetic, the ordering and that
quiet placebos are dropped. `tests/test_docs.py` checks every name here is documented.

## Open questions

- **Supply-loss scenarios.** "Knock out this site" needs a price response to lost supply,
  which the atlas doesn't have yet (stage 5 of #50). (#67)
- **Combining several price moves.** Needs a joint fit on several prices, which is also
  the fix for overstated sizes. (#49)
