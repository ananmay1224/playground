# Data model docs

How supply-chain-atlas stores and reasons about supply chains, and why. There's one
doc per part of the model. Read the ones that cover what you're changing.

| Doc | Covers | Code |
|---|---|---|
| [model/nodes.md](model/nodes.md) | materials, companies, facilities, production sites, countries, regions | `model.py` node classes, `data/materials/`, `data/companies/`, `data/facilities.yaml`, `data/sites/`, `data/places/` |
| [model/edges.md](model/edges.md) | the edge envelope and each edge type | `model.py` `Edge`, `EDGE_TYPES`, `data/edges/` |
| [model/observations.md](model/observations.md) | numbers: `Quantity`, `Share`, basis and denominator, release files, reconciliation | `model.py`, `load.py`, `history.py`, `data/obs/` |
| [model/time.md](model/time.md) | periods, validity windows, publication dates, `at` / `known_by` / `--as-of`, revisions, the page's time slider | `periods.py`, `graph.py` visibility, `export.py` timeline |
| [model/sources.md](model/sources.md) | citations and what `published` means | `data/sources.yaml`, `Source` |
| [model/feeds.md](model/feeds.md) | recurring sources, `atlas due`, and how to capture a new release | `data/feeds.yaml`, `Feed`, `feeds.py` |
| [model/analyses.md](model/analyses.md) | producers, parent fallback, HHI, exposure | `graph.py` `Atlas` queries |
| [model/sites.md](model/sites.md) | the map layer: sites, plant splits, links, country ranges | `graph.py` sites section, `export.py` |
| [model/events.md](model/events.md) | shock events, footprints, evidence tiers, and computed impact | `events.py`, `impact.py`, `data/events/` |
| [model/assembly.md](model/assembly.md) | why the store is split into materials, companies, sites and places, and how chains are assembled on request, with a coverage report | `load.py`, `graph.py`, `assemble.py` |
| [model/trade.md](model/trade.md) | the country trade layer: exports by HS code, tier-2 shares, re-export hubs, Taiwan | `trade.py`, `tools/comtrade.py`, `data/trade/` |
| [model/ingestion.md](model/ingestion.md) | drafting events from hazard feeds (code) and news (a model), quote checks, the ledger, and `atlas review` | `tools/ingest.py`, `atlas/review.py`, `data/events/drafts/`, `data/ingest/ledger.yaml` |
| [model/flows.md](model/flows.md) | trade flows: country-to-country totals with company supply links as parts, remainders, no double counting | `flows.py`, `tools/comtrade.py partners`, `data/trade/<hs>/<year>-partners.yaml` |
| [model/prices.md](model/prices.md) | commodity price series, share listings, and why share prices stay out of the repo | `prices.py`, `tools/prices.py`, `data/prices/`, `Listing` |
| [model/backtests.md](model/backtests.md) | does the graph predict share prices? Signs set from the graph, loadings measured, placebos, scoring | `backtest.py`, `atlas links`, `web/backtest.js` |
| [model/scenarios.md](model/scenarios.md) | what if a price moves: measured loadings as exposures, who gains or loses and through what | `scenarios.py`, `atlas scenario`, `scenario.html` |

Research notes (literature reviews and one-off analyses, dated) are in
[research/](research/README.md). Start with
[research/forecasting-edge.md](research/forecasting-edge.md): why the graph explains share
prices but can't forecast them.

Not built yet. Write the doc in the same change that adds the code:

- `model/places-and-routes.md`: places, chokepoints, and `transport.route` (the
  `Place` class exists but there's no `places.yaml` yet)
- `model/shocks.md`: pricing shocks with volumes and costs (what a shock *costs*;
  what it hits and for how long is in [events](model/events.md))
- `model/inference.md`: anything estimated from other facts, like missing shares,
  substitutability, or links

## Principles that apply everywhere

1. **Risk is computed, never stored.** Concentration, exposure, and later shock
   simulations are derived from the facts. Storing a risk score would tie the data
   to one model and leak hindsight into backtests.
2. **Every number has a source and a period.** See [observations](model/observations.md).
3. **Nothing the atlas couldn't have known.** Every analysis respects `as_of`. See
   [time](model/time.md).
4. **Inferred values are labeled.** Anything not reported directly (`estimated`,
   `via parent`, `split by capacity`) says so all the way to the web page.

## Storage

```
data/sources.yaml          every citation; edges and numbers point here by id
data/feeds.yaml            sources that publish on a schedule (see model/feeds.md)
data/materials/<id>.yaml   one material each (see model/nodes.md)
data/companies/<id>.yaml   one company each
data/facilities.yaml       plants, with their operators over time
data/sites/<material>.yaml production sites making that material: company, plant, or sector
data/places/countries.yaml countries, by ISO code
data/places/regions.yaml   groups of countries, and areas inside a country
data/edges/<type>.yaml     one file per edge type; type comes from the filename
data/obs/<material>/<period>*.yaml
                           one release's numbers for one material and period; rows attach to sites
data/events/<id>.yaml      shock events (see model/events.md)
data/events/drafts/<id>.yaml
                           drafted events waiting for review (see model/ingestion.md)
data/ingest/ledger.yaml    feed items ingestion has already handled
data/trade/<hs>/<year>.yaml
                           exports by country for one HS code and year (see model/trade.md)
data/trade/<hs>/<year>-partners.yaml
                           who exports to whom, for one HS code and year (see model/flows.md)
data/prices/series.yaml, <id>.csv
                           commodity prices we may republish (see model/prices.md)
tools/.cache/prices/<MIC>/<ticker>.csv
                           daily share prices: local only, never committed
web/backtest.js            generated by `python -m atlas links --write`; statistics only
web/data.js                generated by `python -m atlas export`; never edit
```

The data is YAML in git, loaded into Python dataclasses and a NetworkX `MultiDiGraph`.
YAML gives reviewable diffs and a citation on every edge. A graph DB isn't worth
running at this size (about 150 nodes now, thousands later). Supply relationships
connect more than two things (supplier, buyer, material, route, sources), which a
property-graph edge can't hold, so a DB would make us turn them into nodes anyway.
If query needs grow, loading the YAML into Neo4j or similar is cheap, because the
YAML stays the source of truth.

The web pages (`index.html`, `chain.html`, `backtest.html`) do no analysis of their
own. `export.py` runs the `graph.py` and `impact.py` analyses and writes the results
into `data.js`, so the pages and the CLI always agree.

## Keeping these docs current

Any change that adds or changes a field, node kind, edge type, validation rule, or
analysis updates the matching doc in the same change. A new area of the model gets a
new doc in `model/`, plus a row in the table above. `tests/test_docs.py` fails if a
field, kind, edge type, or `Atlas` method in the code isn't mentioned in its doc, or
if a doc in `model/` isn't linked here.

Each doc follows the same outline. Leave out sections that don't apply.

1. **What it is**: one paragraph.
2. **Schema**: fields, types, and allowed values.
3. **Decisions**: each design choice and the reason for it. This is the part future
   sessions can't get from the code.
4. **Validation**: what `load.py` rejects or warns about.
5. **Open questions**: known gaps, and what we'd do about them.
