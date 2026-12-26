# Nodes

## What it is

Nodes are the things in the graph. They come in three layers (see
[assembly](assembly.md) for why):

1. **What things are made of:** materials. Company-agnostic and not on the map.
2. **Who makes them, and where:** companies, facilities, and production sites. A
   site is one material made by one company, at one plant if we know it. Sites are
   the map's nodes.
3. **Where in the world:** countries and regions.

Each node has `id`, `name`, and `notes`. The loader sets `kind` from where the node
is stored.

## Schema

| kind | stored in | fields |
|---|---|---|
| `material` | `data/materials/<id>.yaml`, one per file | `category`, `hs_codes[]`, `parent`, `utility`, `shelf_life_days[]`, `global_output[]`, `demand_split[]` |
| `company` | `data/companies/<id>.yaml`, one per file | `hq_country`, `aliases[]`, `valid_from`, `valid_to`, `parent_company`, `external_ids`, `known_for[]`, `listings[]` |
| `facility` | `data/facilities.yaml` | `operators[]`, `country`, `city`, `area`, `lat`, `lon`, `location_precision` (`site` / `city` / `country`), `sources[]`, `valid_from`, `valid_to` |
| `site` | `data/sites/<material>.yaml` | `material`, `company`, `facility`, `country`, `alt_choice`, `sources[]`, `confidence`, `estimated`, `valid_from`, `valid_to`, `capacity[]`, `output[]`, `shares[]`, `share_of_company[]` |
| `country` | `data/places/countries.yaml` | the id is the ISO 3166-1 alpha-2 code |
| `region` | `data/places/regions.yaml` | `type` (`group` / `area`), `countries[]`, `boundary`, `valid_from`, `valid_to` |

A file named after its id must hold a node with that id. A site file's name is the
material, and every site in it makes that material.

Field notes:

- **Material numbers.** `shelf_life_days[]` and `global_output[]` are `Quantity`
  observations, and `demand_split[]` is `Share` observations: output by end use, with
  the end use in `denominator`. See [observations](observations.md). None are
  filled in yet (#32).
- **`operators[]`** is a list of `{company, share, valid_from, valid_to}`. `share` is
  the company's stake, when known.
- **`external_ids`** maps a registry to an id: `{wikidata: Q..., lei: ...}`.
- **Site numbers.** `capacity[]`, `output[]` and `shares[]` are the site's
  observations. Release files in `data/obs/` attach most of them (see
  [observations](observations.md)). `share_of_company[]` goes on plant sites only.

### Site ids

A site's `id` is worked out unless given:

| site | id |
|---|---|
| a plant, company from the facility | `material@facility`, e.g. `nand-flash@samsung-xian` |
| a company's total, or its output not yet placed at a plant | `material@company`, e.g. `dram@micron` |
| one partner at a jointly run plant | `material@facility:company` |
| a sector-level site, with no company | `material@CC`, e.g. `wheat@FR` |

Release-file rows and supply edges can name a site by its id, or by the company or
facility it belongs to.

## Decisions

- **Materials are kinds of things, not specific makers.** `dram` is a node.
  "Samsung's DRAM" is a site. That keeps "how concentrated is material X" a direct
  query, and lets data about a material be reused by every chain that needs it.
- **A site is company + material + (optional) plant.** It's the unit the map draws,
  so every dot's inputs and outputs can be traced. A company-level site
  (`dram@samsung`) holds the company's total. Plant sites (`dram@samsung-hwaseong`)
  hold plant numbers, which roll up to the company (see [edges](edges.md) and
  [analyses](analyses.md)). Sites used to be `produces` edges, worked out into map
  dots at runtime. Storing them gives them ids, validity and their own numbers.
- **A plant site's company comes from the facility, over time.** Leave `company` out
  and the site counts for whichever operator runs the plant at the time viewed, so
  Dalian's NAND is Intel's before 2022 and SK hynix's after. Name a `company` only for
  one partner at a jointly run plant. It must be one of the facility's operators.
- **Company optional, for sectors.** Wheat is grown by millions of farms, and a lot of
  cobalt comes from artisanal mines. A site with only a `country` stands for that
  sector in that country. Analyses treat it as one producer placed in the country.
  Its output as "the country total minus the named sites" isn't built yet (#30).
- **Place sites by production, never headquarters.** A site without a facility gets
  its country from `country`. A company's `hq_country` is never used to place output:
  Micron is American but makes its memory in Taiwan and Japan.
- **Facilities can have several operators.** `operators[]` covers joint ventures
  (Kioxia with Western Digital, then SanDisk) and changes of hands (Intel to SK hynix
  at Dalian) in one field. Among the operators valid at a date, the first listed is
  the primary one, and plant sites without a `company` count for it.
- **"Known for" is derived.** `Atlas.known_for` lists the materials a company has
  sites for. `known_for[]` on a company is only for materials it has no site for
  yet, and those come out marked unverified, so tags can't disagree with sites.
- **Listings sit on the company that's listed.** `listings[]` says where its shares
  trade (ticker, exchange, currency, dates; see [prices](prices.md)). A subsidiary
  with none is priced through its nearest listed `parent_company`: AB Mauri through
  Associated British Foods. Private companies (CXMT, Lesaffre, EW Group) have none and
  stay out of share-price backtests.
- **Companies get validity windows when their identity changes.** A spin-off or merger
  makes a new id rather than renaming one: `sandisk` has `valid_from: 2025-02` (the
  spin-off from Western Digital), and Western Digital's NAND site ends then. Usually
  the site's window is enough. Use the company's own window only when the company
  itself didn't exist. A rename that keeps the business (Toshiba Memory to Kioxia)
  keeps the id and adds an alias, because the time series is one company's.
- **Materials can have a `parent`.** Logic wafers split into leading-edge (7 nm and
  below) and mature nodes, both with parent `logic-wafer`. Market data is often
  reported only for the parent. [Analyses](analyses.md) fall back to it and label the
  result `via parent`.
- **`utility` marks inputs used almost everywhere**, like electricity and water. Chain
  assembly leaves them out unless asked (#30).
- **HS codes only where we're sure of them.** They join the
  [trade layer](trade.md). A wrong code is worse than none.
- **Locations say how precise they are.** Most coordinates are city-level. The map
  shouldn't suggest a fab is at an exact spot when only the city is known.
- **Two kinds of region.** `group` is a set of countries (EU, ASEAN). `area` is part of
  a country with a `boundary` (Hualien, Hsinchu) that a facility's `area` can name.
  None are entered yet, and where boundaries come from is open (#33).

## Validation

- A file-per-node file must hold one mapping whose `id` matches the file name.
- A facility needs at least one operator. Each must be a known company, its
  `share` in (0, 1], and its `valid_from` not after its `valid_to`. Current operators'
  shares can't add up to more than 100% (+1% for rounding).
- A site needs a `company`, a `facility` or a `country`, and its material must match
  its file. A plant site can't also give a `country`. If it names a `company`, that
  company must be one of the facility's operators.
- A site's `alt_choice` must be an input of its material that has an `alt_group`.
- Countries on companies, facilities, sites and region groups must be in
  `places/countries.yaml`. A facility's `area` must be an `area` region.
- A region's `type` is `group` or `area`. A group needs `countries[]`, an area a
  `boundary`.
- `known_for[]` must name known materials, and none the company already has a site
  for.
- A listing's `exchange` must look like a MIC and its `currency` like an ISO 4217
  code; the same exchange and ticker can't appear twice; a warning if a listed company
  has no `primary` listing.
- A node's `valid_from` can't be after its `valid_to`.
- Give `lat` and `lon` together or not at all. They must be in range, and if present
  `location_precision` must be `site`, `city`, or `country`.
- Facility and site `sources` must exist in `sources.yaml`.
- A material's `parent` must be a known material, with no cycles. A company's
  `parent_company` must be a known company.
- Unknown fields and duplicate ids are errors.
- Warning: a material with no inputs, no sites, and no children.

## Open questions

- **Joint ventures.** Kioxia and its partner now both appear in `operators[]`, but
  the partner's output still counts as Kioxia's until each partner gets its own site
  with a split. AMD's assembly sites list only AMD (15%) because Tongfu isn't in the
  atlas. (#10)
- **Per-plant citations.** Plant locations are public company information, but most
  facilities don't cite a source yet. (#11)
- **Ports and straits.** Countries and regions exist, but ports, chokepoints and routes
  don't. Write `places-and-routes.md` when they're added. (#12)
