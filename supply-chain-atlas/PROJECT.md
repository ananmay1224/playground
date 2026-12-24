---
name: supply-chain-atlas
summary: Company-level graph of global supply chains, starting with laptops, for spotting supply-shock risk.
status: active
created: 2026-11-28
---

# supply-chain-atlas

Company-level graph of global supply chains, starting with laptops, for spotting supply-shock risk.

## Goal

Pick any product (start: laptops) and trace it back to the materials, components and
companies it depends on. Then find where the chain is fragile: concentrated producers,
single points of failure, routes through chokepoints.

Later:
- Overlay political, climate and "soft" signals on facilities and routes.
- Simulate shocks and price them, using volumes and shares.
- Backtest against past shocks (2011 Thailand floods, 2021 Renesas fire, 2022 Ukraine
  neon, the 2021 Suez blockage) using only data published before each event.

## Plan: shock events (agreed 2026-11-29, not built)

Input like "new sanctions on Russia" or "landslide in Nepal" should show which chains
are hit, when the shock is felt, whether a substitute exists and how long that takes,
and the expected recovery time. Shown on an events page and as a map overlay. When
this is built, these decisions move into `docs/model/events.md` and `shocks.md`.

1. **Events are facts. Impact is computed with no LLM involved.** An LLM may only
   write event files (`data/events/<id>.yaml`). Working out impact is plain code
   that reads YAML and never calls a model, so the same files always give the same
   result. Ingestion is a fresh API call that never sees computed impacts, so what
   one LLM session believes can't feed back into the model.
2. **Every claim has an evidence tier**, which replaces an LLM temperature
   (temperature controls randomness, not reasoning depth, and current Claude models
   reject it). 0 *reported*: a source says it, quoted. 1 *located*: the footprint
   overlaps a facility or route in the graph (code). 2 *statistical*: trade or
   production data shows the exposure (code). 3 *reasoned*: a plausible channel
   nobody has reported (LLM, labelled speculative). The UI filters by tier.
3. **Footprints and numbers, not event types.** `label` is free text. An event has
   one or more footprints, each a different lookup in code: `area` (geometry),
   `places` (countries, ports, straits), `entities` (companies, facilities, sites),
   `materials` (ids or HS codes), and `flows` (jurisdiction to jurisdiction, for
   sanctions, tariffs and bans). Effects are numbers given as ranges, each with a
   tier and a source: `capacity_loss`, `onset`, `duration`.
4. **Durations are low–high ranges built from parts.** Time until felt = transit lead
   time + downstream buffer. Substitution = spare capacity elsewhere +
   qualification time + `substitutes` edges, and it's "not feasible" when spare
   capacity can't cover the loss. Recovery = the event's own reported estimate,
   otherwise base rates from a curated table of past events (also the backtest set).
   A wide range with low confidence is a valid answer.
5. **"No material exposure" is a result.** Names that can't be matched to ids go in
   an `out_of_model` list. They're never forced onto the nearest node.
6. **A country layer underneath**: export shares by HS code (BACI or UN Comtrade) and
   USGS mineral data, so events that hit no facility in the graph still get tier-2
   exposure.

Build order and status:
1. **Done (2026-11-29):** the event schema, evidence tiers and deterministic impact
   (`atlas events`, `atlas impact`), with three past events entered by hand: the
   Hualien 2024 earthquake (an area hitting fabs in the graph), Ukraine neon 2022 (an
   input with no producers in the graph) and the Renesas Naka fire 2021 (no material
   exposure). See [docs/model/events.md](docs/model/events.md). Places weren't needed
   for country footprints, so they stay with ports and routes (#12).
2. **Done (2026-11-30):** the country trade layer: exports by HS code from UN Comtrade
   for 2020-2024 (`tools/comtrade.py`, `atlas trade`, an exports section in
   `atlas country`), used by countries footprints as tier-2 shares for materials
   the graph has no producers of. Impact now reads the graph at the event's start.
   See [docs/model/trade.md](docs/model/trade.md). Next: flows for sanctions (#17).
3. Lead times and buffers (#20), recovery base rates (#21), phased recovery (#19).
4. Events page and map overlay with a time scrubber (#22).
5. LLM ingestion (structured feeds first: GDACS, USGS, OFAC/EU lists, GDELT; then web
   search). Runs locally only for now.

Backlog: [human review of drafted events (#3)](https://github.com/ananmay1224/playground/issues/3),
[running ingestion without exposing an API key (#4)](https://github.com/ananmay1224/playground/issues/4).

## Plan: entity model and chain assembly (agreed 2026-11-30)

No partitioning by industry. One store of materials, companies, facilities, production
sites (company + material + optional plant, the map's nodes), countries and regions.
A supply chain is assembled on request from a root material, and the result keeps
only the facts that chain needs. Bread is the first chain to test it that doesn't
depend on laptops. Design, decisions and migration:
[docs/model/assembly.md](docs/model/assembly.md).

1. **Done (2026-11-30):** the store. `data/` moved to the new layout, `produces` edges
   became stored production sites, facilities got `operators[]`, and events, impact,
   trade, feeds, the CLI and the page export all run on it with unchanged results.
2. **Done (2026-12-01):** `atlas assemble <material>`: walks the recipe up from a
   material, keeps the sites (optionally in a country or region), supply links,
   coupled by-product sites and a one-line "other demand" per material, and reports
   what's known and missing for each material. Checks for `alt_choice`,
   `by_product_of` and supply links came with it.
3. **Done (2026-12-01):** bread and eggs, the first chains with no laptop data in them.
   They share ammonia and natural gas. Producer gaps are tracked in #30.
4. **Done (2026-12-01):** trade between countries. Who exports to whom by HS code
   (`tools/comtrade.py partners`), joined with company supply links in one view
   (`atlas/flows.py`): company links are named parts of a country flow, and the
   remainder is the total minus its parts, so nothing is counted twice. The map draws
   country arrows with an Off / Total / Remainder toggle. See
   [docs/model/flows.md](docs/model/flows.md). Graph walks don't follow flows yet (#40).
5. Running `impact`, `risk` and the page on an assembled chain (#37).

We're going deep on one vertical first to test the data model. The data model and the
reasoning behind it are in [docs/](docs/README.md), with one doc per part (nodes, edges,
observations, time, sources, feeds, analyses, map sites, events, trade, assembly).

## How to run

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m atlas validate              # check data/
.venv/bin/python -m atlas validate --against main   # also list numbers edited since main (add, don't edit)
.venv/bin/python -m atlas due                   # recurring sources: which releases are due or overdue
.venv/bin/python -m atlas tree laptop           # bill of materials plus producers
.venv/bin/python -m atlas risk laptop           # concentration (HHI) and upstream exposure
.venv/bin/python -m atlas risk laptop --as-of 2026-01-01   # as it was known then
.venv/bin/python -m atlas country TW             # what a country makes, as a share of world output
.venv/bin/python -m atlas export                # regenerate web/data.js after editing data/
.venv/bin/python -m atlas events                # list and check shock events in data/events/
.venv/bin/python -m atlas impact hualien-earthquake-2024   # what it hits, how much, how long
.venv/bin/python -m atlas impact ukraine-neon-2022 --max-tier 0 --as-of 2022-03-15
.venv/bin/python -m atlas trade dram                # top exporters of the material's HS code
.venv/bin/python -m atlas assemble ssd --country TW  # one chain from the store, with what's known and missing
.venv/bin/python -m atlas assemble bread             # also: eggs
.venv/bin/python tools/comtrade.py 2025              # fetch a new year of trade data (prints the source entry to add)
.venv/bin/python tools/faostat.py qcl.zip 2020-2024  # crop and egg production by country from FAOSTAT's bulk zip
.venv/bin/python tools/comtrade.py partners 2022-2024 100199   # who exports to whom, for the map's trade arrows
.venv/bin/python -m unittest discover tests
```

The web view is `index.html`: open it directly, or see it on the playground site. It
reads `web/data.js`, which `export` generates from `data/`. A test fails if it's stale.

Data lives in `data/` as YAML. Every number needs a source in `data/sources.yaml`.
Materials, companies, plants and production sites each have their own files (see
[docs/model/nodes.md](docs/model/nodes.md)). Market shares come in one file per release
under `data/obs/<material>/`, whose rows attach to sites, and
`data/feeds.yaml` lists the recurring sources they come from. The page's time slider
shows any quarter since 2018-Q4, either as it was or as it was known then.
