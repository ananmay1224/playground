# Time

## What it is

The atlas tracks two kinds of time, so a backtest can't use information nobody had
yet:

- **When something was true.** An edge's, company's or facility's `valid_from` /
  `valid_to`, and an observation's `period`.
- **When we could have known it.** A source's `published` date. See
  [sources](sources.md).

`Atlas(ds, at=DATE, known_by=DATE)` applies them separately. `at` picks the moment
being viewed; `known_by` hides anything published later. `as_of=DATE` sets both, which
is the backtest view (CLI: `--as-of DATE`). With neither, everything is visible and the
newest period wins.

## Schema

Times are strings, never parsed dates (the loader turns YAML dates back into
strings). Accepted forms:

| form | example | `period_start` | `period_end` |
|---|---|---|---|
| year | `2025` | `2025-01-01` | `2025-12-31` |
| quarter | `2025-Q4` | `2025-10-01` | `2025-12-31` |
| month | `2025-10` | `2025-10-01` | `2025-10-31` |
| date | `2026-02-26` | unchanged | unchanged |

`atlas/periods.py` has `period_start`, `period_end`, `quarter_of`, `quarters` and
`within`. `at`, `known_by` and `as_of` are always dates.

## Decisions

- **Two times, not one.** "What was true in 2021-Q1" (`at`) and "what could anyone
  have known by the end of 2021-Q1" (`as_of`) are different questions. The first uses
  every source, including ones published later; the second runs about a quarter
  behind, because rankings come out two to three months after a quarter ends. The
  supply chain page (`chain.html`) offers both as "What was true" and "What we knew
  then". The landing map (`index.html`) shows only "What was true", to keep it simple;
  the backtest page (`backtest.html`) uses `as_of` cut-offs per event instead of
  quarters (see [events](events.md)).
- **The view lives in the URL.** `?root=laptop&q=2024-Q2&mode=known&select=dram`
  (`web/common.js`), so a link between pages, or one shared with someone, opens on the
  same product, quarter and mode. The latest quarter and "what was true" are the
  defaults and stay out of the URL.
- **`at` hides** an edge, company, facility or site outside its validity window (and a
  site whose company or plant is hidden), and a number whose `period` hasn't started
  yet. A plant's output rolls up to whoever operated it at `at` (`operators[]`, see
  [nodes](nodes.md)).
- **`known_by` hides** a number whose source was published later, even if its `period`
  is earlier: a 4Q25 share published in February 2026 is invisible at
  `known_by: 2026-01-01`. It also hides an edge whose sources all came out later.
- **The newest period wins; for the same period, the newest publication wins.** That's
  how revisions work: a restated figure is a new observation citing a later source
  (see [observations](observations.md)), and it replaces the original only from its
  publication date. Before that, a backtest sees the first version.
- **Validity windows include their whole end period.** `valid_to: 2025-02` holds until
  2025-02-28; `valid_from: 2025-Q4` starts on 2025-10-01. Both ends are compared as
  `period_start` / `period_end` dates, so mixed forms (`2025-Q4` against `2025-10`)
  compare correctly.
- **Forecasts stay visible under `known_by`.** A projection published mid-quarter is
  exactly what someone knew then. It carries `forecast: true` so nobody mistakes it
  for an actual.
- **Unsourced edges and estimated numbers are always visible.** They have no
  publication date to check. If they encode hindsight, a backtest will leak (#6).
  Give estimates a source (the data the estimate came from) when possible.
- **Strings, not dates.** Quarters and years are how sources report, and converting
  them would invent precision.
- **The web page gets precomputed snapshots.** `export.py` runs both views at the end
  of every quarter, from the first observed period to the quarter of the newest
  source (fixed by the data, not today's date, so `data.js` is reproducible). The page
  swaps snapshots and never filters by time itself, so it can't disagree with the CLI.

## Validation

- `valid_from` can't be after `valid_to`, on edges and nodes.
- A source's `published` can't be after its `retrieved`.
- Warning: a number whose `period` is outside its edge's validity window.
- Warning: `forecast: true` on a number whose source came out after the period ended.

## Open questions

- Estimated and unsourced facts have no publication date, so they can leak hindsight
  into backtests (#6).
- Snapshots are taken at quarter ends only. Events in the middle of a quarter (a fab
  fire) will want finer steps; see [events](events.md). (#25)
- An edge is hidden until its first source is out, so links that only cite recent filings vanish from backtests of older shocks. (#26)
