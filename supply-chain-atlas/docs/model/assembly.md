# Entity model and chain assembly

**Status:** design agreed on 2026-11-30. The store is built: `data/` uses the layout
below, and every analysis runs on it. `atlas assemble` and its coverage report were
built on 2026-12-01. Bread and eggs, the first chains with no laptop data, came in
the same day.
[Built so far](#built-so-far) lists what is and isn't done.

## What it is

The atlas stores facts about things on their own: materials, companies, plants,
countries. None of them belongs to an industry or a supply chain. A supply chain is
*assembled* on request by starting at one material (laptop, bread) and walking
upstream through what goes into it. Assembly keeps only the facts that matter to
that chain. It works like a mask over one shared store. Data about yeast or cobalt can
be added before anyone asks for bread or batteries, and every chain that uses them
picks it up.

Data is organised in three layers:

1. **What things are made of.** Materials and their recipes. Company-agnostic and not
   on the map. On its own this renders a "what goes into it" graph for a general
   reader.
2. **Who makes them, and where.** Companies, facilities, and production sites. A
   production site is one company making one material, optionally at one plant. Sites
   are the map's nodes, so each node's inputs and outputs can be traced.
3. **Where in the world.** Countries and regions, with facts of their own, referenced
   by facilities and sites.

## Where things are stored

The schema lives with the rest of the model: entities in [nodes](nodes.md), edges in
[edges](edges.md), numbers in [observations](observations.md).

```
data/materials/<id>.yaml       one material
data/companies/<id>.yaml       one company
data/facilities.yaml           plants, with operators over time
data/sites/<material>.yaml     every production site making that material
data/places/countries.yaml     countries, by ISO code
data/places/regions.yaml       groups of countries, and areas inside a country
data/edges/<type>.yaml         input_of, supplies, qualified_for, substitutes,
                               by_product_of, depends_on
data/obs/<material>/<period>*.yaml   release files; rows attach to sites
```

Relationships with no data of their own are plain fields (a site's `material`,
`company` and `facility`, a facility's `country`, a region's `countries[]`). Ones with
data of their own (quantities, lead times, sources, validity) are edges.

## Assembly

`atlas assemble <material>` builds one chain (`atlas/assemble.py`). Built on
2026-12-01.

```sh
python -m atlas assemble laptop
python -m atlas assemble ssd --country TW --as-of 2024-01-01
python -m atlas assemble bread --region eu --include utility --json
```

| option | effect |
|---|---|
| `--as-of` | as everywhere: only what existed and was known by then |
| `--depth` | how many recipe steps to walk up from the root |
| `--min-share` | drop inputs whose latest `cost_share` is below this fraction (0–1). Inputs with no cost share are kept |
| `--country` / `--region` | keep only sites in these places (repeatable). A `group` region adds its countries; an `area` keeps plants whose facility sits in it |
| `--include` | add what's left out by default (`INCLUDES`): `utility` materials, `depends_on` edges |
| `--json` | the whole chain as JSON instead of the report |

It works in four steps:

1. **Walk the recipe.** Start at the root and follow `input_of` upstream, breadth
   first, so each material gets its shortest `depth` from the root. A material
   already in the chain isn't walked again, so loops stop. Where inputs share an
   `alt_group`, every option is kept, and each lists the `users`: sites whose
   `alt_choice` picks it. Inputs left out (utility, depth, min share) are recorded
   in `cut` with the reason.
2. **Collect sites.** Every visible production site of a chain material, filtered
   by place, plus every `supplies` edge with at least one end among those sites.
   The other end may be outside the filter: imports into "UK bread" matter, so the
   link is kept and its far end listed in `outside`.
3. **Follow coupling.** A `by_product_of` edge from a chain site brings in the main
   product's site as `coupled`, with its latest `ratio`. Its recipe isn't walked.
4. **Apply the mask.** For each chain material, the materials outside the chain it
   also goes into, and its latest `demand_split`, become one `other_demand` line.
   Companies, plants and countries come in only through the chain's sites.

`assemble(atlas, root, ...)` returns a `Chain`:

| field | meaning |
|---|---|
| `root`, `as_of`, `place` | what was asked for |
| `materials` | id → `ChainMaterial`: `id`, `depth`, `used_by[]` (chain materials it goes into), `inputs[]` (kept), `alt_group`, `users[]`, `cut[]` |
| `sites` | site ids kept |
| `coupled` | main-product sites of chain by-products |
| `links` | `supplies` edges touching the chain, with the chain sites at each end |
| `dependencies` | `depends_on` edges from chain materials or sites (only with `--include depends_on`) |
| `other_demand` | material → `{uses, split}` |
| `coverage` | material → counts and `gaps` (below) |
| `left_out` | how many inputs, sites and dependencies the defaults and filters dropped |
| `unplaced` | with a place filter: sites with no known location, per material |

`to_dict(chain)` gives the JSON form and `report(atlas, chain)` the text form.
`site_place(atlas, site)` is where a site produces: its plant's country and area,
or a sector-level site's country.

**Coverage.** Each material's entry counts its inputs and how many have a
`qty_per_unit` or `cost_share`, its sites and how many are located, and the world
market shares known for it (`coverage`, HHI, period, and `via` when they're only
known for a parent material). Its `gaps` say what's missing:

- `no inputs recorded`: nothing goes into it yet (and nothing was cut)
- `no input quantities`: inputs, but none quantified
- `no producers` (`in this place` with a filter), or `no producer locations`
- `N producers with no known location`: with a place filter, company-level sites
  of companies with no plant for the material, which could be in the place
- `no market shares`, or `shares cover N% of the market` when under `PARTIAL` (90%)
- `other uses have no demand split`

## Decisions

- **One store, chains are views.** Industry is a property of the question, not the
  data. Cobalt isn't an "EV node". Splitting data by industry would duplicate shared
  inputs (cells, neon, mature-node chips, natural gas) and hide exactly the
  competition between industries that drives shortages, like carmakers and consumer
  electronics in 2021.
- **The mask summarises other demand. It doesn't drop it.** That 70% of a material
  goes to another industry is often the most important risk fact about it for this
  chain.
- **Production sites are entities, not edges.** They're the map's nodes and carry the
  shares and capacity, so they need ids, validity and observations of their own. The
  map used to draw almost the same thing, computed from `produces` edges each time
  (see [sites](sites.md)). Storing it lets a site exist before we know its company's
  share, and lets supply, by-product and depends-on links point at it. Ids kept the
  map's old form (`material@facility`) so links and saved views didn't change.
- **Company optional on a site.** Wheat is grown by millions of farms, and a lot of
  cobalt comes from artisanal mines. A sector-level site (`wheat@FR`) stands for
  "everyone else" in that country. Its output is the country total minus the named
  sites, worked out by code and labelled inferred, so adding a named producer later
  never double counts.
- **Place sites by production, never headquarters.** A site without a facility takes
  its `country` from production data. If we don't know the country, the site stays
  off the map and shows as a gap.
- **Plants can have several operators,** each with an optional share and validity dates.
- **"Known for" is derived.** It comes from production sites. Hand-entered tags are
  allowed only where no site exists yet, and are shown as unverified, so they can't
  disagree with the sites.
- **Supply links can be company or site level at each end.** Most public links are
  company-level ("TSMC makes AMD's wafers"). The map spreads a company-level link
  across that company's plants and marks it inferred.
- **Each material has its own site, even when one plant makes several.** Separate nodes
  make chain assembly simple. `by_product_of` records that cobalt output follows a
  copper mine's output, which a shared facility alone doesn't say: a fab makes many
  wafer types independently.
- **`depends_on` is kept apart from the recipe.** Scanners, chip design software,
  licences and contracted services aren't consumed, so they have no `qty_per_unit`.
  Mixing them into `input_of` would break quantity chaining.
- **Two kinds of region.** Groups of countries (EU, ASEAN) and areas smaller than a
  country with a boundary (Hualien, Hsinchu), so events can point at either.
  Routes, ports and straits stay with places and routes (#12).
- **Coupling is followed by default.** The first draft put `by_product_of` behind
  `--include`. But the main product's site decides how much of the by-product
  exists, so leaving it out would hide the chain's real constraint. Only its recipe
  is skipped.
- **`--min-share` reads `cost_share` only.** A `qty_per_unit` can't be compared with
  a threshold without prices. Inputs with no cost share are kept: an unquantified
  input is a gap, not a small one.
- **A place filter never drops what might be there.** A company total with no plant
  for the material has no known location, so it's reported as a gap ("could be
  here"), not as "no producers here". A company with plants is placed through them.
- **No `--max-tier` or `out_of_model`.** Both were planned by analogy with events.
  Stored facts don't carry evidence tiers (they're all reported or located), and
  assembly takes ids, so an unknown one is an error, not an unmatched name.
- **Coverage shares are world shares.** With a place filter, HHI and coverage still
  describe the whole market. Concentration within one country isn't a supply risk
  measure.
- **Units are explicit and never guessed.** Each `qty_per_unit` has a unit. Assembly
  won't multiply through an `input_of` with no quantity. It reports the gap.
- **Validity dates on every new relationship.** Region membership (Brexit), recipes
  (cobalt-free LFP), operators and the new edges all have `valid_from` and `valid_to`,
  so `--as-of` stays honest.
- **External ids on companies.** A Wikidata id where one exists, and an LEI where
  known. That stops near-duplicates like Samsung Electronics vs Samsung SDI as the
  corpus grows.
- **Cited numbers only.** The repo is public (P6). Store individual numbers with a
  source and a short quote. Bulk datasets are downloaded when needed and kept out of
  git, and each source records its licence.
- **Sites are grouped by material on disk, edges by type.** A site belongs equally to
  a company and a material. The path is only for people: the loader indexes by id.
  Most numbers arrive in per-material market reports, so grouping sites by material
  means one release touches one file.
- **Release files didn't move.** A row's `from` still names a company or plant, as the
  source reports it, and the loader attaches it to that one's site. The 96 release
  files under `data/obs/` work unchanged.

## Built so far

Built on 2026-11-30:

- The layout above, the node kinds (`material`, `company`, `facility`, `site`,
  `country`, `region`) and edge types, and their checks (see the Validation sections
  of [nodes](nodes.md) and [edges](edges.md)).
- `operators[]` on facilities, including joint ventures (Kioxia with Western Digital,
  then SanDisk) and changes of hands (Intel to SK hynix at Dalian).
- `Atlas.known_for`, sector-level sites (placed in their country on the map and in
  country shares), and supply edges that end at a site.
- Every existing analysis on the stored sites: `tree`, `risk`, `country`, `trade`,
  `impact`, `export`, `due`.

The move changed no results. Every `impact` result, every quarter of the page's
timeline, and the `tree`, `risk` and `country` reports came out the same before and
after. Two things did change: companies with no known share now list alphabetically
(they used to follow their order in the old `companies.yaml`), and the page's facility
records gained `operators`.

Built on 2026-12-01:

- `atlas assemble` and its coverage report (above).
- Checks: a site's `alt_choice` must be an `alt_group` input of its material;
  `by_product_of` sites must be different materials and share a plant or country;
  a `supplies` material must be an `input_of` something the buyer makes, or something
  the buyer makes must `depends_on` it.

- Bread and eggs (2026-12-01). Bread: flour, wheat, baker's yeast or sourdough starter
  (`alt_group: leavening`), salt, water, molasses. Eggs: maize, soybean meal, soybeans,
  laying hen breeding stock, water. Both reach ammonia (nitrogen fertiliser) and
  natural gas, so `assemble bread` lists maize as ammonia's other demand and `assemble
  eggs` lists wheat. Wheat, maize, soybeans and eggs are sector-level sites per
  country from FAOSTAT (`tools/faostat.py`, 2020-2024). Salt and ammonia are
  sector-level sites from USGS Mineral Commodity Summaries 2026 (2024-2025). Yeast
  makers and the two layer breeders are company-level sites with no shares or plants
  yet. Wheat to flour to bread has `qty_per_unit` from Kansas Wheat's bushel facts.
  `tests/test_assemble.py` checks that the food chains share only ammonia and natural
  gas with each other, and nothing with laptops.

Not built yet:

- Bread and eggs gaps: bread bakers and flour mills, yeast shares and plants, the
  split between the two layer breeders, and named ammonia and salt producers (#30).
- Running `impact`, `risk` and the page export on an assembled chain instead of the
  whole store (#37).
- A sector-level site's output as the country total minus the named sites (#30).
  Today it's one producer with whatever share it's given.
- `input_of` cycles allowed only through recycled inputs like scrap. Today any cycle
  is an error (#30). (`qty_per_unit` already needs a unit: every `Quantity` does.)
- A `licence` on every source (#35).
- The web page still says "product". `export.py` renames keys for it in one place
  (see [sites](sites.md)) (#36).

## Migration from the old model

Done on 2026-11-30.

| before | after |
|---|---|
| `data/nodes/products.yaml` | `data/materials/<id>.yaml` |
| `data/nodes/companies.yaml` | `data/companies/<id>.yaml` |
| facility `operator` + `previous_operators[]` | `operators[]` |
| `produces` edges (company or facility → product) | sites in `data/sites/<material>.yaml` |
| facility `share_of_company` on `produces` edges | `share_of_company` on plant sites |
| `supplies` / `qualified_for` `product` | `material` |
| events footprint kind `products` | `materials` |
| feeds `products` | `materials` |
| `Place` class (never populated) | countries and regions in `data/places/` |
| impact result `products` / `product` / `material` (the exposure flag) | `materials` / `material` / `exposed` |

## Open questions

- **FAOSTAT coffee outliers.** The Central African Republic and Guinea get 2–3% of world
  coffee each from imputed figures. (#65)

- **Bread and eggs.** Producers for bread and flour, yeast and layer breeder shares,
  sector-level remainders, and cycles through recycled inputs. (#30)
- **Analyses on a chain.** `impact`, `risk` and the page export still run on the
  whole store. (#37)
- **Source licences.** Each source should say what it may be used for, before bulk
  datasets are added. (#35)
- **The page's vocabulary.** The page still says "product" and doesn't show operators.
  Sector-level sites are shown (see [sites](sites.md)). (#36)
- **Recipe quantities.** No `input_of` has a `qty_per_unit` or `cost_share` yet, so
  `--min-share` and quantity chaining can't work. Teardowns for laptops, baking ratios
  for bread. (#31)
- **Demand splits and by-product ratios.** No sourced `demand_split` or
  `by_product_of` ratios yet. USGS Mineral Commodity Summaries first. (#32)
- **Region boundaries.** We need a source and a format for area boundaries that's
  redistributable from a public repo. Natural Earth admin-1 first. (#33)
