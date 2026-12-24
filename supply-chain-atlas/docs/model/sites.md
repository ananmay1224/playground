# Sites, links, and countries (the map layer)

## What it is

The map doesn't draw companies or facilities directly. It draws **sites**: one
material at one place, like "DRAM @ SK hynix Wuxi". The sites themselves are stored
(production sites, see [nodes](nodes.md)). What's computed here, in `graph.py`, is
each site's estimated share of world output, a placeholder for output not yet placed
at a plant, the supply links between sites, and per-country shares. They're exported
to `web/data.js`.

The page still says "product" where the model says "material": `export.py` renames
`material` keys to `product` (and `materials` to `products`) in `data.js`, in one place.

## Schema (computed)

A site, from `Atlas.sites(material)`:

| field | meaning |
|---|---|
| `id` | the stored site's id (`material@facility`), or `material@company` for a placeholder |
| `material`, `company`, `facility` | what, who, where (`facility` is null on a placeholder) |
| `placeholder` | true if this is output not yet tied to a plant |
| `sector` | only on a sector-level site: true. It has a `country` but no plant |
| `lat`, `lon`, `country`, `city` | from the facility. Null on a placeholder |
| `share` | estimated share of world output: company share × `fraction` |
| `fraction` | `{value, how, basis, period, source}`: this site's slice of the company |
| `unsplit_plants` | on a placeholder: plants that exist but have no fraction |
| `via` | parent material the share came from, if any |

A site link, from `Atlas.site_links()`: `{from, to, material, captive, confidence,
edge, level}`. `level` is `plant` when both ends of the `supplies` edge are plants or
sites, or `company` when the plant pairing is a guess.

Each `supplies` edge in `data.js` also carries `timing`: `{mode, lead_time_days,
buffer_days, shipment_interval_days}`, each number the newest observation as
`{value, period, source, estimated}`, or null.

A country row, from `Atlas.country_shares(material)`: `{low, high, plants, companies,
sole, via}`. `Atlas.countries()` groups these by country.

## Decisions

- **A plant that makes several materials appears once per material.** Each site has
  one share and one color, and "where is DRAM made" is a filter, not a join.
- **Company shares are split across plants by `plant_fractions`, and the split is
  labeled.** A plant's `share_of_company` is used first. Failing that, if every plant
  has a capacity in the same unit, the split is by capacity. Otherwise there's no
  split. Site shares are always estimates.
- **Whatever can't be placed stays on a placeholder.** If a company has no listed
  plants, or its plant fractions add up to less than 100% (<99.5%), the rest becomes
  a site with no location ("DRAM @ Samsung, plants unknown"). The map lists these in a
  tray and never puts them at headquarters, which would put the risk in the wrong
  place.
- **A country total is drawn at its country's centre, marked as such.** A sector-level
  site (`wheat@FR`) is where its output is: the whole country. The page puts it at
  the centre of the largest piece of the country's outline (so France isn't pulled
  toward French Guiana), draws a dashed ring around it, and names it "France (country
  total)", never as a company. Only the page does this. `lat` and `lon` stay null in
  the data, so `area` footprints (an earthquake's circle) never hit a country total:
  its output has no point to test. Added 2026-12-01 with the bread and egg chains,
  whose farm inputs are almost all country totals.
- **A chain opens on the region it's in.** The map opens on East Asia when the chain
  has plants there (laptops), and on the world otherwise (bread, eggs).
- **Only known supply links are drawn.** A `supplies` edge links the supplier's sites
  for that material to the buyer's sites for every material that uses it. When the edge
  names companies, every plant pair is drawn dashed (`level: company`). No "possible"
  links are inferred.
- **Country shares are a range, not a number.** `low` is share placed at plants in
  the country. `high` adds unplaced share from companies with an unsplit plant there,
  plus share whose location is entirely unknown. `high` is null when a company with a
  plant there has no known share, because then the most the country could hold is
  unknown. `sole` is true only when every known producer is placed and all of them
  are in this one country. All of this is relative to what the atlas knows. Missing
  producers aren't counted anywhere.
- **Shipments move along the arrows.** When a supply edge has both
  `lead_time_days` and `shipment_interval_days`, dots travel along each of its arrows.
  One trip takes `1.5 + 1.6 × log2(1 + lead days)` seconds, so 3-day air (~4.7 s) and
  35-day sea (~9.8 s) are both readable. A new dot leaves every interval on that same
  compressed clock, so the number of dots on an arrow at any moment is the number of
  shipments in transit (lead / interval, capped at 24). Speed shows how slow a lane
  is, density shows how often it ships, and a lane that ships twice a year sits
  empty most of the time, which is the point. Dots are filled with the text color
  and ringed in the supplier's color, because hollow already means "share unknown"
  on plant dots. Faint dots are estimates.
  - Each arrow gets a fixed phase from its ends, so lanes with the same timing don't
    move in lockstep.
  - Dots are placed from `requestAnimationFrame` and one shared clock, not SVG
    `<animateMotion>`, so redrawing on zoom doesn't restart them. Under
    `prefers-reduced-motion` there are no dots, and the hint says why.
  - Timing is the newest number, not sliced by the time bar yet.
- **Color follows the company, not its rank.** `export.py` assigns 8 color slots
  once, by each company's largest share of anything. Everyone else is "Other".

## Gotchas

- Arcs are drawn in projected screen space, so Arizona → Malaysia goes the long way.
  Use `d3.geoInterpolate` if it starts to mislead (#16).
- An offscreen WKWebView (`tools/screenshot.swift`) never advances SVG animation or
  `requestAnimationFrame`, so moving dots look frozen there. Each redraw places them
  from the clock, and a `wheel` event on the map forces a redraw, so dispatching one
  between steps shows them moving.
- `web/data.js` is generated, and a test fails if it's stale. Run
  `python -m atlas export` after changing `data/` or any analysis.

## Open questions

- **Assembly locations.** CPU assembly and test sites are placed, from the Intel and
  AMD 10-Ks. Laptop ODMs are next. (#14)
- **Plant splits.** Most companies have no `share_of_company` or capacity per plant,
  so most country ranges are wide. (#15)
- **Timing and the time bar.** Shipment dots and link tooltips use the newest timing in every quarter and mode. (#34)
