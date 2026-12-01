# Events and impact

## What it is

A shock event (an earthquake, a war, a factory fire, an export ban) is stored as a
fact in `data/events/<id>.yaml`: where it landed, and the numbers sources give for
it. What it does to supply chains is **computed** by `atlas/impact.py`. That code
matches the event against production sites, works out the share of world supply
lost, follows it downstream, and reports timing. No LLM is involved in that step,
so the same files always give the same answer, and whatever produced an event file
can't shape its impact.

```sh
.venv/bin/python -m atlas events                        # list and check events
.venv/bin/python -m atlas impact hualien-earthquake-2024
.venv/bin/python -m atlas impact ukraine-neon-2022 --max-tier 0 --as-of 2022-03-15
.venv/bin/python -m atlas impact renesas-naka-fire-2021 --json
```

## Schema

### `Event`

| field | meaning |
|---|---|
| `id` | kebab-case, same as the filename |
| `name` | human-readable name |
| `label` | free text: "earthquake", "war", "factory fire". There's no fixed list of event types |
| `start`, `end` | dates (`end` optional) |
| `status` | `developing` or `settled` |
| `sources` | source ids for the event as a whole |
| `footprints` | one or more `Footprint`s: what the event touches |
| `claims` | `Claim`s: sourced statements that aren't numbers on a footprint |
| `out_of_model` | `OutOfModel` entries: things it hits that the atlas has no node for (`name`, `why`) |
| `notes` | free text |

### `Footprint`

`kind` is one of `area`, `countries`, `entities`, `materials`. Each one is a
different lookup in `impact.py`:

| kind | needs | matches |
|---|---|---|
| `area` | `area` (`Area`: `lat`, `lon`, `radius_km`, optional `source`, `notes`) | placed sites within `radius_km` (great-circle) |
| `countries` | `countries` (ISO alpha-2) | placed sites in those countries; for materials the graph has no producers of, the countries' share of world exports ([trade](trade.md)) |
| `entities` | `entities` (company, facility or site ids) | one site, a facility's sites, or every site of a company, its unplaced output included |
| `materials` | `materials` | every site of those materials |

On the other kinds, `materials` is a filter. Agreed but not built
(`PLANNED_FOOTPRINT_KINDS`, rejected by the loader): `places` and `flows`.

A footprint's numbers are all `Range`s:

| field | meaning | bounds |
|---|---|---|
| `capacity_loss` | fraction of the matched output offline | 0..1 |
| `duration_days` | until the matched output is back to normal (recovery) | ≥ 0 |
| `substitution_days` | for buyers to switch to other supply, as a source states it | ≥ 0 |
| `share_of_world` | fraction of world supply inside the footprint, for materials the graph has no producers for. Needs exactly one material | 0..1 |

### `Range` and evidence tiers

A `Range` is `low`, `high`, `tier`, and the evidence: `source`, `quote`, `reason`,
`notes`. A `Claim` has `text`, `tier`, `source`, `quote`, `reason`.

| tier | name | meaning | who sets it |
|---|---|---|---|
| 0 | `reported` | a source says it; needs `source` and `quote` | written in the event file |
| 1 | `located` | the footprint matched a site in the graph | code only |
| 2 | `statistical` | trade or production data shows the exposure | code only: export shares from the [trade layer](trade.md) |
| 3 | `reasoned` | a plausible channel nobody has reported; needs `reason` | written in the event file |

`TIERS` names them. `INPUT_TIERS` is the set allowed in files: 0 and 3.

### What `impact()` returns

`impact(event, atlas, max_tier)` builds an `Impact` and calls its `run()`, which calls, in order:

| method | does |
|---|---|
| `direct()` | match footprints to sites; per material, the share of world supply lost |
| `downstream(material)` | materials that use it, at any depth, through `input_of` |
| `buyers(material, companies)` | known `supplies` edges out of hit companies, and when the shock is felt |
| `substitution(material, hit)` | other producers, spare capacity, `substitutes` and `qualified_for` edges |

It returns a dict:

- `exposed`: False means **no material exposure in this atlas**, which is a real
  answer, not an error.
- `materials`: one entry per material hit directly, with these keys:
  - `world_supply_lost` (`low`, `high`, `tier`, `unplaced_share_in_high`, `via`)
  - the hit `sites`, any `stated` shares, any `trade` shares (see [trade](trade.md)),
    and `sites_with_unknown_loss`
  - `recovery_days`
  - `downstream`: materials that use it, with `essential` True, False, or None
    (unknown)
  - `buyers`: known `supplies` edges, with `mode`, `shipment_interval_days`, and
    `felt_after_days` (`low`, `high`, `from`, `estimated`, `sources`), or `missing`
    listing what would fill it in. The latest visible observation of each timing
    field is used. Felt = lead + buffer when the buffer is known; otherwise lead to
    lead + shipment interval. See [edges](edges.md).
  - `substitution`: `alternatives`, `alternative_share`, `feasible`, `why`,
    `substitutes`, `qualified_second_sources`, `stated_days`, and
    `other_exporters_share` when trade data was used
- `at`: the event's start, the date the graph is read at
- `claims` and `out_of_model`, copied through.

`report()` formats it for the terminal.

## Decisions

- **Events are facts; impact is computed with no LLM.** This keeps "risk is
  computed, never stored" (see the [index](../README.md)). An LLM may later *write*
  event files (ingestion), but impact never calls a model. Ingestion must run as
  its own call that never sees computed impacts, so a model's beliefs can't loop
  back into the facts.
- **Evidence tiers instead of an LLM temperature.** Temperature changes randomness,
  not how far a model reasons, and current Claude models reject it. A tier on every
  number says why it's there, and `--max-tier` filters what's shown. Files may only
  hold tiers 0 and 3, because "located" and "statistical" are claims about the
  graph, and only code can check those.
- **Footprints, not event types.** There's no list of event types: `label` is free
  text. Code needs to know what an event *touches*, so footprint kinds form a closed
  set, one per lookup. New kinds of shock usually fit an existing kind.
- **Unknowns widen ranges; they're never filled in.** A hit site with no stated loss
  counts as 0 at the low end and its whole share at the high end. A hit plant whose
  share of its company's output isn't known adds the company's unplaced share to
  the high end, once per company, as [sites](sites.md) does for country ranges. If a
  hit company has no share at all, the high end is unknown (`None`). Missing lead
  times show as "felt after: unknown", not as a default.
- **Overlapping footprints take the widest bounds.** When two footprints hit the same
  site, its loss range is the largest low and the largest high. Its tier is the
  weakest of the evidence used. Nothing is summed, so a plant can't lose more than
  100%.
- **A stated world share stands in for missing producers, and only for them.**
  `share_of_world` is used only when the footprint matched no site of that material.
  Once the graph has the producers, their sites are used instead, so nothing is
  counted twice.
- **`essential` passes along a path.** A downstream material is `essential: True`
  only if every `input_of` step is marked essential. It's None if any step doesn't
  say (neon → DRAM today).
- **Substitution is judged from facts.** "Feasible" or "not feasible" needs the other
  producers' spare capacity and the hit producers' output in the same unit. Without
  that, the answer is "unknown", along with the share the other producers hold.
  `alternative_share` leaves out a hit company's unhit plants, so it's a lower bound.
  A source's own estimate shows as `stated_days`.
- **The graph is read at the event's start.** `Impact` builds its own `Atlas` with
  `at` set to `start` and the caller's `known_by` (see [time](time.md)). A 2024
  earthquake is judged on 2024 market shares, not today's, and a producer that had
  already exited (Western Digital's NAND, spun off as SanDisk in 2025) doesn't show
  up as an alternative in a later event.
- **`as_of` applies to events too.** `Atlas(as_of)` hides graph facts as usual (see
  [time](time.md)). On top of that, any event number whose source was published
  after `as_of` drops out. So `--as-of 2024-04-04` doesn't know that TSMC reported
  full recovery on 5 April.
- **Country footprints don't need `places.yaml`.** They match ISO codes against
  `facility.country`. Ports and straits will need place nodes.

## Validation

`load_events` (run by `python -m atlas validate`, `atlas events`, `atlas impact`,
and `tests/test_events.py`) rejects:

- unknown fields; an id that isn't kebab-case or doesn't match the filename; a
  `start` that isn't a date; a `status` outside `EVENT_STATUSES`
- footprints of an unknown or planned kind; a kind missing its field; `area` on a
  non-area footprint; a bad lat, lon or radius
- country codes that aren't ISO alpha-2; entities that aren't companies,
  facilities or sites; unknown materials; unknown sources
- `share_of_world` without exactly one material
- a range with `low` above `high`, or outside its bounds (`RANGE_FIELDS`)
- tier 1 or 2 in a file; tier 0 without `source` and `quote`; tier 3 without `reason`

It can't yet check that a quote really appears on its source page (#3).

## Open questions

- **Sanctions and trade flows.** The `flows` footprint isn't built. (#17)
- **Phased recovery.** One loss level per footprint can't show "down for hours, then 30% down for two days". (#19)
- **Time until felt.** Buffers come from 10-K inventory days (whole company, not per input), and lead times and shipment intervals are unsourced estimates. (#20)
- **Recovery base rates.** With no stated duration, recovery is unknown; past events should supply a range. (#21)
- **Showing events.** Not in `export.py` or `index.html` yet. (#22)
- **Ports and straits.** The `places` footprint waits on place nodes and routes. (#12)
- **Reasoned numbers under `as_of`.** Tier-3 ranges have no source date, so backtests always see them. (#6)
- **Quote checks and review.** (#3)
- **Unsplit plant shares** make ranges wide (Hualien: leading-edge wafers 0–18.7% lost, all of it unplaced TSMC share). (#15)
