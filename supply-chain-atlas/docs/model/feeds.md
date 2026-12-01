# Feeds

## What it is

A feed is a source that publishes on a schedule: TrendForce's quarterly DRAM, NAND
and foundry rankings, Mercury Research's CPU shares, the Intel and AMD 10-Ks. They're
listed in `data/feeds.yaml`. Each issue is an ordinary source in `sources.yaml` with
`feed: <id>`. `python -m atlas due` says which issues are due or overdue, and which
quarters were never captured.

Most of the atlas's numbers come from a handful of feeds. Watching them is cheaper
and more reliable than searching for data from scratch each time.

## Schema

| field | meaning |
|---|---|
| `id` | kebab-case, e.g. `trendforce-dram-quarterly` |
| `publisher` | who publishes it |
| `title` | what the release is |
| `materials` | material ids it reports on |
| `cadence` | `quarterly` or `annual` |
| `url` | where new issues appear |
| `find` | how to spot the next issue there (title words, where the table is) |
| `notes` | quirks: typical lag, revisions, coverage changes |

## Capturing an issue

1. `python -m atlas due` lists what's due, with the `find` hint and URL.
2. Fetch the release. TrendForce pages fetch with curl and a User-Agent. The ranking
   is usually a table image, so transcribe it from the image, not the prose: the
   prose covers only the top vendors and is easy to misparse.
3. Add the source to `sources.yaml` with its `feed`, and its `published` date from the
   page.
4. Write `data/obs/<material>/<period>.yaml` (see [observations](observations.md)).
   Copy the table's printed total into `total` and `covers` (top-N tables) or `market`
   (tables with an "Others" row), so the loader can cross-check the rows. If the table
   restates last quarter, add `<period>-restated.yaml` for that quarter too.
5. If a company is new, add it (`data/companies/<id>.yaml`) and its site in
   `data/sites/<material>.yaml` first. Use `valid_from` / `valid_to` on the site for
   entries and exits.
6. `python -m atlas validate` (fix errors; read every warning against the source),
   `python -m atlas export`, then open a PR with only that release.

## Decisions

- **The rhythm comes from history, not a setting.** A quarterly feed's expected date is
  the next quarter's end plus the median lag between its past quarters ending and
  their first report. TrendForce's DRAM ranking runs about 57 days, foundry about 70.
  Annual feeds expect the next issue a year after the last one.
- **Forecasts don't count as coverage.** A mid-quarter projection doesn't mean the
  quarter has been reported.
- **Gaps are listed, not filled in.** `due` names quarters between the first and last
  captured that have no numbers from the feed. Some never had a release of their own
  (TrendForce skipped 3Q25 NAND); those can usually be taken from the next release's
  prior-quarter column.
- **Overdue means three weeks late.** Releases slip; anything sooner would be noise.

## Validation

- A source's `feed` must exist. A feed's `materials` must exist, and `cadence` must be
  `quarterly` or `annual`.

## Open questions

- `due` only knows feeds we already follow. Candidates: IDC or Gartner PC shipments
  (laptop OEMs), panel and battery-cell rankings for the inputs with no producers yet
  (#8).
- Capture is manual. A scheduled job could fetch the press index and draft the
  release file for review (#4).
