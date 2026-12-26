# Prices and listings

## What it is

Two kinds of price, kept in two places. **Commodity prices** (gas, urea, wheat, eggs)
are series in `data/prices/`, each tied to a material and a region, committed with a
source and a licence. **Share prices** are fetched for every company that has
`listings[]`, into `tools/.cache/prices/`, and never committed. Backtests
([backtests.md](backtests.md)) compare the two through the graph.

```sh
.venv/bin/python tools/prices.py commodities     # World Bank monthly + BLS eggs -> data/prices/
.venv/bin/python tools/prices.py shares          # every listing + each exchange's index -> local cache
.venv/bin/python tools/prices.py intraday        # intraday bars around recent events -> local cache
.venv/bin/python tools/prices.py futures         # daily front-month commodity futures -> local cache
```

Daily futures (`FUTURES` in the tool, read by `futures_prices`) go to
`tools/.cache/prices/futures/<material>.csv`. They're exchange data, so local only, like
share prices. Continuous front-month series jump at each roll; that adds noise to
single days, not a direction. Cocoa is missing: Yahoo's continuous contract returns
one row, and single contracts only reach back about 18 months.

Intraday bars go to `tools/.cache/prices/intraday/<event>/<interval>/<MIC>/<ticker>.csv`,
the finest size Yahoo still serves for the event's date: 1-minute bars for about 30
days (7 days per request), 5-minute for 60, hourly for 730. Run it within a week
of an event to get 1-minute bars; after that they're gone.

## Schema

### `Listing` (on a company, `listings[]`)

| field | meaning |
|---|---|
| `ticker` | the exchange's own symbol: `CF`, `YAR`, `2330`, `285A`. Quote numeric ones in YAML |
| `exchange` | ISO 10383 MIC: `XNYS`, `XNAS`, `XOSL`, `XTAI`, `ROCO` (Taipei Exchange), `XKRX`, `XTKS`, `XHKG`, `XSHG`, `XMEX`, `XLON` |
| `currency` | ISO 4217 code of the quote |
| `valid_from`, `valid_to` | first and last trading day under this ticker |
| `primary` | false for a secondary line (an ADR, a second exchange). Backtests use the primary one |
| `notes` | free text |

### `PriceSeries` (`data/prices/series.yaml`, points in `<id>.csv`)

| field | meaning |
|---|---|
| `id` | kebab-case, also the CSV's name unless `file` says otherwise |
| `name` | the publisher's name for it |
| `material` | the material it prices, or stands in for (see `proxy`) |
| `region` | where the price applies: `world`, a country code, or a region group (`europe`) |
| `unit` | e.g. `USD/mmbtu`, `USD/t`, `USD/dozen` |
| `frequency` | one of `daily`, `weekly`, `monthly` (`PRICE_FREQUENCIES`) |
| `basis` | one of `average` (the period's mean), `close` (its last value), `retail_average` (`PRICE_BASES`) |
| `source` | the `sources.yaml` entry for the release the CSV came from |
| `licence` | the terms we republish it under. Required |
| `proxy` | set when it prices a related good, saying why it's used anyway |
| `file` | the CSV, if not `<id>.csv` |
| `notes` | free text |

Each CSV is `date,value`, oldest first; dates are `YYYY-MM` for monthly series.
`load_series` reads them, `region_covers` says whether a region's price applies to a
plant in a country, and `share_prices`, `market_prices` and `month_end` read the
local share prices (`local_path` says where they live).

## Decisions

- **Share prices stay out of git.** Free equity data (Yahoo, Stooq) doesn't allow
  redistribution, and the repo is public. Prices go to `tools/.cache/prices/`, which
  git ignores; the repo and site get only what's computed from them (loadings, t
  statistics). Anyone can rebuild the cache with `tools/prices.py shares`. `--write`
  never puts a price in `web/backtest.js`.
- **Commodity prices are committed, with a licence.** The World Bank's Pink Sheet is
  CC BY 4.0 and BLS data is a US government work, so both can be republished and
  charted. A series without a `licence` fails validation, so nothing gets committed
  without someone checking.
- **A price has a region, because the same material costs different amounts in
  different places.** US gas (Henry Hub) and European gas (TTF) are separate series
  of `natural-gas`, and a plant pays the one whose `region` covers its country. The
  `europe` group is the TTF/NBP market, not the EU: Norway and the UK are in it,
  Russia isn't.
- **Proxies are labelled, not hidden.** The World Bank has no ammonia price, so urea
  (made from ammonia, the most traded nitrogen product) stands in, with `proxy`
  saying so. The page shows the note in the tooltip.
- **One market index per exchange.** The market model needs the company's own market,
  not the S&P 500: a pilot against the S&P made Yara look unrelated to anything. The
  exchange-to-index table lives in `tools/prices.py` (`EXCHANGES`), since it's about
  fetching, and its output sits next to the tickers as `_market.csv`.
- **Tickers belong to exchanges, not to vendors.** A listing stores the exchange's
  symbol and MIC; the Yahoo suffix (`.OL`, `.TW`) is added by the fetch tool. Changing
  vendors means changing one table.
- **Publication dates are estimated for monthly releases.** The Pink Sheet comes out
  on the 2nd working day of the following month and BLS average prices mid-month; the
  source entries say the date is estimated. Price-link tests compare months, so a few
  days don't matter; event studies on daily data will need exact ones.

## Validation

- `atlas validate` loads every series: unknown fields, an unknown material, region or
  source, a bad `frequency` or `basis`, a missing `licence` or CSV, dates out of order
  or repeated, and non-positive prices (returns are log changes) are errors.
- Listings: see [nodes.md](nodes.md#validation).
- `tools/prices.py shares` prints `# CHECK:` (exit 2) when a quote currency disagrees
  with the listing or an exchange has no mapping, and notes prices that start after a
  listing's `valid_from`.

## Open questions

- **Weekly wholesale egg prices.** The BLS series is a monthly retail average, which
  trails the wholesale market by weeks, so it understates how tightly Cal-Maine
  follows eggs. (#52)
- **Exact release dates** for monthly series, before event studies use them. (#46)
- **Look-ahead in the committed series.** BLS eggs are published after the forecast call,
  the World Bank file is one vintage, and potash looks back-filled before 2019. (#69)
