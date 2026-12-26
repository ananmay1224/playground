# Ingestion

## What it is

`tools/ingest.py` reads hazard feeds and news and writes **drafted** event files to
`data/events/drafts/<id>.yaml`. A draft isn't a fact. `atlas impact`, `atlas events`
and the page ignore drafts unless asked (`--drafts`), and a draft becomes an event
only when a person accepts it with `atlas review`. Hazards (earthquakes, cyclones,
floods, droughts) are turned into drafts by code alone. News articles go through a
model, whose answer code then checks against the article. Impact is still computed
by `impact.py` with no model, from the files alone (see [events](events.md)).

```sh
.venv/bin/python tools/ingest.py --dry-run                 # what passes, and every prompt; no API call, nothing written
.venv/bin/python tools/ingest.py --feeds usgs,gdacs        # hazard drafts only; needs no key
.venv/bin/pip install -r tools/requirements-ingest.txt     # the Anthropic SDK, for news
ANTHROPIC_API_KEY=... .venv/bin/python tools/ingest.py     # all feeds, last 7 days (--days N)
.venv/bin/python -m atlas review                           # list drafts with their checks and sources
.venv/bin/python -m atlas review --accept <id>             # or --reject <id>
.venv/bin/python -m atlas impact <id> --drafts             # impact of a draft before accepting it
```

Options: `--model` (default `DEFAULT_MODEL`, `claude-opus-5-5`), `--effort`
(default `medium`), `--max-items` (most articles fetched and sent per run, default
30), `--no-fallback`, `--today`.

## Schema

### Feeds (`FEEDS`)

| feed | what | becomes |
|---|---|---|
| `usgs` | USGS FDSN earthquakes, M6+, shallower than `EQ_SKIP_DEPTH_KM` | an `area` footprint centred on the epicentre, radius from `EQ_RADIUS` (by magnitude, x0.7 below `EQ_DEEP_KM`) |
| `gdacs` | GDACS orange and red alerts, earthquakes excluded (USGS covers them) | cyclones, floods, volcanoes, wildfires: an `area` with a fixed radius per type (`GDACS_RADIUS`); droughts: a `countries` footprint for the affected countries that have sites, narrowed to the materials with country-level sites there |
| `gdelt` | GDELT DOC 2.0 article lists for store names next to shock words (`GDELT_SHOCK`), English only | one model call per article |

Each feed item is an `Item`: `feed`, `id` (feed-scoped: `usgs:<id>`,
`gdacs:<type>-<id>`, `gdelt:<url hash>`), `title`, `url`, `published`, `publisher`,
`text` (article text, news only), `label`, and for hazards `lat`, `lon`,
`radius_km`, `radius_note`, `countries`. `source_id` is the id its citation gets
(`usgs-<id>`, `gdacs-<type>-<id>`, or `<domain>-<yyyymmdd>-<hash>`).

### The `drafted` block

Every draft has one, and an accepted event keeps it as provenance. Fields of
`Drafted` (in `atlas/events.py`):

| field | meaning |
|---|---|
| `by` | the script and feed, e.g. `tools/ingest.py gdelt` |
| `at` | when it was written (UTC) |
| `model` | the model id, or null for hazard drafts |
| `items` | the feed items read: `feed`, `id`, `url` |
| `sources` | new citations in the `Source` schema; moved into `data/sources.yaml` on accept |
| `checks` | every change code made to the model's answer: quotes not found, tiers downgraded, ids resolved or moved to `out_of_model`, numbers dropped |
| `reviewed` | the date a person accepted it. Empty in a draft, required outside `drafts/` |

### The ledger

`data/ingest/ledger.yaml` (`LEDGER`) lists every feed item handled, with `item`,
`url`, `title`, `seen`, `outcome` and, where there is one, `event` and `model`.
Outcomes: `drafted`, `accepted`, `rejected` (set by `atlas review`), `irrelevant`,
`duplicate`, `out-of-model` (nothing it touches is in the atlas), `invalid` (the
draft failed the loader's checks). Ingestion skips any item already in it, so a
rejected article is never drafted, or paid for, again. `load_ledger` and
`save_ledger` read and write it.

### What the model sees and returns

The system prompt (`SYSTEM` plus `Store.catalogue()`) is the rules and every
material, company, facility and country id with its name. It doesn't change
between calls, so it's sent with `cache_control`. The user message has the ids,
starts and names of events and drafts on file (to spot duplicates), then the
article: title, URL, publisher, date, the catalogue names it mentions, and up to
`MAX_TEXT` characters of text, saying so when it's cut.

The answer is constrained to `SCHEMA` (structured outputs): `relevant`, `why`,
`duplicate_of`, and an `event` with `name`, `label`, `start`, `end`, `footprints`,
`claims`, `out_of_model` and `notes`. Numbers and claims cite the article as
`source_item` (`a1`), never a source id: code makes the citation.

## Pipeline

1. **Fetch** each feed through `tools/_fetch.py` (cached; GDELT paced at one call
   per 6 s).
2. **Skip** items in the ledger, and hazards whose source id an event or draft
   already cites.
3. **Prefilter in code.** Hazards pass when their circle holds a facility, or their
   countries have sites (`hazard_matches`). News passes its title first (a store name
   or a `SHOCK_TERMS` word), then, after its page is fetched, needs a company or
   material name, or a country name next to a shock word (`Store.text_matches`,
   `news_passes`). Short all-caps names (AMD, VIS) match case-sensitively.
4. **Draft.** Hazards: `hazard_draft`, no model. News: `call_model`, one fresh
   request per article, then `news_draft` checks the answer:
   - a tier-0 number or claim must cite the article and quote it word for word
     (`norm` unifies quotes, dashes, entities and spacing first). If it doesn't,
     it's downgraded to tier 3 when the model gave a reason, otherwise dropped
     (`check_evidence`);
   - tiers 1 and 2 are dropped (only code sets them), and tier 3 needs a reason;
   - entity, material and country ids must resolve (an exact id, or a catalogue
     name or alias). Anything else moves to `out_of_model`;
   - ranges outside `RANGE_FIELDS` bounds, and `share_of_world` without exactly one
     material, are dropped. A bad `start` becomes the article's date;
   - with no footprint left, the outcome is `out-of-model` and nothing is written.
5. **Validate** with the loader's own checks (`validate_draft`: `parse_event` and
   `check_event`), then write it (`write_draft`) and add a ledger row.

`atlas review` (`atlas/review.py`: `summary`, `accept`, `reject`) shows each draft's
footprints, numbers, quotes, sources and checks. `accept` refuses a draft with
errors or an id that's taken. Otherwise it appends the draft's sources to
`sources.yaml`, writes the file to `data/events/`, stamps `drafted.reviewed`, and
prints every change it makes. `reject` deletes the draft and marks the ledger.

## Decisions

- **Code drafts hazards; the model drafts only news.** A quake's epicentre and
  magnitude are already structured, so there's nothing for a model to read. Keeping
  the model to text keeps the facts reproducible wherever they can be.
- **The model writes facts and never sees impact.** It gets the article, the store's
  ids and names, and the names and dates of events on file. Nothing computed (impact,
  risk, shares) goes into the prompt, so a model's beliefs can't loop back through the
  files. Each article is a fresh request with no memory of earlier ones.
- **Quotes are checked against the text the model was given.** "Reported" (tier 0)
  means the words are in the source, and code can check that. A quote it can't find
  is either a reasoned claim (tier 3, with the model's reason) or nothing. Each
  change is listed in `drafted.checks` for the reviewer. Nothing is dropped silently.
- **The model cites `a1`, code writes the citation.** The model can't invent a
  source id, URL or publish date. `published` is the date GDELT first saw the article,
  which is what a backtest needs.
- **Unknown names go to `out_of_model`, never to the nearest id** ([events](events.md)
  principle 5). Names are resolved by exact id or exact catalogue name or alias only.
- **A ledger, not a cache, remembers what was read.** It's committed, so both
  collaborators skip the same items, and it records rejections, so a rejected
  article isn't drafted again.
- **The model is `claude-opus-5-5` at medium effort by default**, with structured
  outputs and the server-side refusal fallback (`fallbacks: "default"`). No
  temperature: current models reject it, and tiers do its job. `--model
  claude-sonnet-5-5` halves the cost.
- **The key stays local** (#4). The Anthropic SDK reads `ANTHROPIC_API_KEY` from the
  environment. The script never prints, logs or writes it, and nothing in CI runs
  ingestion.
- **Fixed radii are labelled as rules of thumb.** `EQ_RADIUS` was set so M7.4 gives
  about 186 km, against 170 km entered by hand for Hualien 2024, and finds the same
  fabs. Each area's `notes` says which rule set it and to check the ShakeMap or GDACS
  outline.

## Cost

About 2.5k tokens of system prompt (cached when long enough) and up to 4k of article
per call, plus 1–3k tokens out with thinking at medium effort. With
`claude-opus-5-5` ($4 in, $20 out per million) that's roughly $0.05–0.10 per article
sent, so $1–3 for a full 30-article run. Most articles never reach the model:
the title filter, the text filter and the ledger drop them first. `--dry-run`
prints an estimate.

## Validation

`load_drafts` (run by `atlas validate` and `atlas review`) applies every
[events](events.md) check to drafts, with the draft's own `drafted.sources` counted
as known sources, and also rejects:

- a draft without a `drafted` block, or with `reviewed` set
- a drafted source whose id is already in `sources.yaml`
- outside `drafts/`: a `drafted` block without `reviewed`, or with sources still in it
- a draft whose id matches an accepted event (`load_events(drafts=True)`)

## Open questions

- **Article text.** GDELT lists articles but not their text. Pages are fetched and
  their paragraphs kept, but paywalls and script-rendered pages leave only the title,
  so most quotes can only come from the title. (#54)
- **One event, many articles.** Each article is drafted on its own and the model is
  shown the events on file to spot duplicates. Articles about the same event in one
  run aren't merged into one draft with several sources. (#55)
- **Earthquake radius** comes from a magnitude rule of thumb (`EQ_RADIUS`), not the
  USGS ShakeMap. (#57)
- **Off-topic matches.** The prefilter matches names and shock words, so "frozen eggs"
  at a fertility clinic passes as an egg shock and costs a model call to reject. (#59)
- **Sanctions and export controls.** OFAC and EU lists aren't read yet; they need the
  `flows` footprint. (#17)
- **Whole-country drought footprints** overstate a regional drought. (#33)
- **Running on a schedule** without a key on a shared machine. (#4, #42)
