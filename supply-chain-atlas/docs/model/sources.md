# Sources

## What it is

Every citation lives once in `data/sources.yaml`. Edges, facilities, and numbers
point to sources by id. A source is where a fact came from, and when the world could
have known it.

## Schema

| field | meaning |
|---|---|
| `id` | kebab-case, e.g. `trendforce-dram-4q25` (publisher, topic, period) |
| `title` | the page or document title |
| `url` | where to read it |
| `publisher` | who published it (the outlet, which may differ from the research firm) |
| `published` | date it became public. Backtests hide it before this date |
| `retrieved` | date we read it |
| `feed` | optional: the recurring release this is one issue of. See [feeds](feeds.md) |

## Decisions

- **Two levels of citation.** An edge's `sources` show that the relationship exists.
  An observation's `source` backs that specific number. A supply edge can be sourced
  from a 10-K, while its volume comes from somewhere else.
- **`published` is the date that matters most.** `--as-of` uses it to decide what
  was knowable (see [time](time.md)). Use the first public date, not the date the
  page was last updated.
- **Prefer primary sources.** Use SEC filings and vendor press releases before
  articles that quote them. When an article is the only access (e.g. Mercury Research
  via The Register), cite the article and make `publisher` the outlet.
- **One source per release.** TrendForce's 2Q25 foundry ranking is
  `trendforce-foundry-2q25`; a mid-quarter projection gets `-forecast`. A release that
  also restates the previous quarter is still one source: the restated numbers cite it,
  and its later `published` date is what makes them replace the first version.
- **Early evidence for long-lived facts.** A plant or a producing country cited only to
  a 2026 report is invisible to a backtest of a 2014 shock. Where a fact was already
  true and public earlier, add an earlier source alongside the current one: a
  Wikipedia revision live on the date you need (`tools/wikipedia.py add <title> <date>`
  links the revision, and `published` is the revision's own date), or an older filing.
  The coffee, cocoa and potash country sites cite 2008 revisions this way.
- **Everything is public.** This repo is public, so no paywalled excerpts or private
  documents.

## Validation

- Unknown fields and duplicate ids are errors.
- Every source id referenced anywhere must exist.
- `published` can't be after `retrieved`.

## Gotchas

- The repo's secret scanner once flagged SK hynix URLs (`...-sk-hynix-...`) as API
  keys. The rule is fixed, but watch for it with SK Group links.
- SEC EDGAR: use `tools/sec.py` (`filings`, `facts`, `grep`, `add`) rather than reading
  a filing. The 10-K "Properties" and risk-factor sections name countries for fabs and
  assembly, rarely cities, so `sec.py grep` for the country names finds them.
- Fetch scripts add their own entries here (`tools/_sources.py`), and never overwrite
  an existing id.

## Open questions

- **SEC filing text needs a contact User-Agent.** `data.sec.gov` works without one,
  `www.sec.gov/Archives` answers 403, so `sec.py grep` needs `ATLAS_USER_AGENT`. (#43)
