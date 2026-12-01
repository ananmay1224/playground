# Edges

## What it is

Edges are relationships between nodes. Each edge type has its own file,
`data/edges/<type>.yaml`, and the type comes from the filename. In YAML, edges use
`from` / `to`. In Python they're `src` / `dst`. Every number on an edge is a list of
[observations](observations.md), so one edge can carry a time series.

## Schema

### Envelope (every edge type)

| field | meaning |
|---|---|
| `from`, `to` | node ids (`src`, `dst` in code) |
| `id` | optional. Defaults to `type:from->to[:material]` |
| `type` | optional. Must match the filename if given |
| `sources` | source ids showing the relationship exists |
| `confidence` | `high` / `med` / `low`. Default `med` |
| `estimated` | inferred rather than reported |
| `valid_from`, `valid_to` | when the relationship held. See [time](time.md) |
| `notes` | free text. Quote it in one-line YAML maps if it has a comma |

### Edge types

| type | from → to | fields |
|---|---|---|
| `input_of` | material → material | `qty_per_unit`, `cost_share[]`, `essential`, `alt_group` |
| `supplies` | company/facility/site → company/facility/site | `material` (required), `volume[]`, `share_of_buyer_need[]`, `share_of_supplier_output[]`, `contract` (`spot` / `long_term` / `unknown`), `captive`, `lead_time_days[]`, `buffer_days[]`, `shipment_interval_days[]`, `transport` |
| `qualified_for` | company/facility/site → company | `material` (required), `qualification_time_days` |
| `substitutes` | material → material | `applies_to[]`, `switch_time_days`, `cost_premium`, `performance_penalty` |
| `by_product_of` | site → site | `ratio[]`: by-product per unit of the main product |
| `depends_on` | site/material → material/company | `dependency` (required: `equipment` / `service` / `licence` / `utility`), `essential` |

Who makes what isn't an edge any more. It's a production site, a node (see
[nodes](nodes.md)), and the numbers that used to sit on `produces` edges (capacity,
output, shares, share of company) sit on sites.

`transport` is `{mode, route[], cost_per_unit}`. `mode` is `sea`, `air`, `rail`,
`road`, or `pipeline`. `route` is an ordered list of place ids (ports, straits,
canals), so a Suez or Red Sea event can be matched to the shipments that pass through
it. `cost_per_unit` is a `Quantity`.

The three timing fields on `supplies` are quantities in days (`unit` defaults to
`days` and can be left out), each needing a source or `estimated: true`:

| field | meaning |
|---|---|
| `lead_time_days` | from the supplier shipping to the buyer receiving: transit, customs, and the last leg. Days for air, weeks for sea |
| `buffer_days` | how many days of this input the buyer holds, on average |
| `shipment_interval_days` | how often a shipment goes: `1` for daily, `180` for twice a year |

```yaml
- {from: tsmc, to: amd, material: leading-edge-logic-wafer,
   transport: {mode: air},
   lead_time_days: {value: 3, estimated: true},   # air, Taiwan to Malaysia or China
   shipment_interval_days: {value: 7, estimated: true}}
```

Fields in `[]` are lists of observations. A single observation can be written
without the list.

## Decisions

- **Two linked graphs.** `input_of` is the material graph: what goes into what
  (`dram → laptop`). Sites and `supplies` make up the supplier graph: who makes it
  where, and who sells to whom (`dram@samsung`, `tsmc → amd`). The material graph
  fills in faster, and keeping the two apart makes concentration a direct query.
- **Plant sites roll up to companies.** Once a plant's numbers are known, they go on
  its plant site, and the company's figure is their sum. Company-level numbers stay
  on the company-level site until then. Recording the same number (same field, basis
  or unit, and period) at both levels is an error, because it would be counted twice.
- **Supply ends can be a company, a plant or a site.** Most public links are
  company-level ("TSMC makes AMD's wafers"). The map spreads a company-level link
  across the company's sites and marks it `company` level (see [sites](sites.md)).
  A site end must make the edge's `material`.
- **`by_product_of` links sites, not materials.** Cobalt output follows a copper
  mine's output, but only at mines that produce both. A shared facility alone
  doesn't say this: a fab makes many wafer types independently. None are entered
  yet (#32).
- **`depends_on` is kept apart from the recipe.** Scanners, chip design software,
  licences and contracted services aren't used up, so they have no `qty_per_unit`.
  Mixing them into `input_of` would break quantity chaining. On a material, it
  applies to every site that makes it.
- **`alt_group` marks inputs that can stand in for each other** (commercial yeast or a
  sourdough starter). A site's `alt_choice` says which one it uses.
- **In-house supply is a `supplies` edge with `captive: true`.** Intel's own wafers
  and its TSMC purchases are both edges into Intel, so a shock at either looks the
  same to analyses. Self-supply without `captive: true` is an error.
- **Substitutability comes from facts, not a score.** It will be computed (see
  [analyses](analyses.md)) from these facts:
  - other producers of the same material, and their spare capacity (`capacity` minus
    `output` on their sites)
  - `qualified_for` edges, which record buyers who have already certified a second
    source, plus the qualification time, which is often the real bottleneck
  - `substitutes` edges, which name a *different* material that can do the job, with
    the switch time and cost premium. These are rare and curated by hand.

  Country-level Armington elasticities (GTAP) could serve as a rough prior later.
- **Only known supply links.** A `supplies` edge records a relationship a source
  reports. Possible or likely links belong in inference (not built), labeled as such,
  never as plain `supplies` edges.
- **Timing is three separate numbers, all observations.** Speed (`lead_time_days`)
  and frequency (`shipment_interval_days`) are different things: a weekly air lane
  and a twice-yearly sea contract can have the same buffer but very different
  exposure. They're observations, not single numbers, because they're usually
  estimates by mode and need to say so, and because they change (a lane moves from
  air to sea, or a contract from monthly to quarterly). When a shock is felt is
  computed from them; see [events](events.md).
- **Buffers come from inventory days for now.** `buffer_days` is filled from the
  buyer's 10-K: inventories / cost of sales x 365, one value per fiscal year, marked
  `estimated` with the 10-K as its source. That's the whole company's stock, not just
  this input, so it's how long the buyer could keep shipping rather than how long its
  wafer stock lasts. It's the only buffer figure that's public, and it moves the right
  way: Intel at ~125 days, AMD at ~160.
- **`shipment_interval_days` stands in for an unknown buffer.** Buyers that receive
  stock less often hold more of it. If the buffer isn't known, the buyer could be
  anywhere in its reorder cycle, so the shock is felt between `lead` and
  `lead + interval` days after it starts. That assumes no safety stock on top, and a
  stated `buffer_days` takes precedence over it.
- **One file per type, and only that type's fields.** Each type has a whitelist in
  `EDGE_TYPES` in `model.py`, so a field put on the wrong type fails loudly.

## Validation

- Both ends must exist and be a node kind the type allows.
- Fields outside the envelope and the type's whitelist are errors. So is a missing
  required field (`material` on `supplies` and `qualified_for`, `dependency` on
  `depends_on`).
- `material` must be a known material, and a site at the `from` end must make it.
  `confidence` must be one of the three levels.
- Edge `sources` must exist. `valid_from` can't be after `valid_to`.
- `transport.route` stops must be known countries or regions.
- Timing fields must be observations (not bare numbers) in `days`. None can be
  negative, and `shipment_interval_days` must be above 0.
- `supplies`: if both ends belong to the same company, the edge needs `captive: true`.
  `captive: true` across two companies is an error.
- `supplies`: the material must be one the buyer uses: an `input_of` a material it
  makes (at that plant, for a facility end), or the target of a `depends_on` from one
  of them or one of its sites. A buyer with no sites isn't checked. This catches a
  supply link entered against the wrong company or material.
- `by_product_of`: the two sites must make different materials, and share a plant or
  (when both are placed) a country. A by-product follows its main product's output
  only where they're made together.
- `input_of` can't form a cycle.
- Duplicate edge ids are errors. Two edges with the same ends and material need an
  explicit `id`.

## Open questions

- **Volumes.** No `supplies` edge has a volume yet. Company-to-company volumes are
  rarely public, and the supplier-concentration sections of 10-Ks are the next place
  to look. (#13)
- **ODMs.** Laptop contract manufacturers are next, so memory and CPU links can reach
  laptops. (#14)
