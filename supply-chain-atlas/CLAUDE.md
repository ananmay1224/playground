# supply-chain-atlas

You're working in the `supply-chain-atlas` project. Rules (see the root MANIFESTO.md):

- Keep every file for this project inside `supply-chain-atlas/`.
- Don't read, import, or link to other top-level project folders. You may use `shared/`.
- Keep dependencies and build config local to this folder.
- Add non-obvious discoveries to `LEARNINGS.md` as you go.

## Data model docs

`docs/model/` has one doc per part of the model (nodes, edges, observations, time,
sources, feeds, analyses, sites, events, trade, assembly). `docs/README.md` indexes them and gives the outline each
doc follows. Read the docs for whatever you're about to change.

- When you add or change a field, node kind, edge type, validation rule, or analysis,
  update the matching doc in the same change. Record the decision and the reason for
  it, not just the field.
- New areas (places and routes, events, shocks, inference, backtests, or anything
  else) get their own `docs/model/<area>.md` and a row in the `docs/README.md` table,
  written alongside the first code for that area.
- `tests/test_docs.py` fails if a field, kind, edge type, allowed value, or public
  `Atlas` method isn't documented, or a model doc isn't indexed. When you add a new
  area with its own classes, add a check for it there too.

## Getting data: scripts first, reading last

Context is the expensive part of data work. Run code that writes the YAML; read pages
or images yourself only for what no script covers. Start with `tools/refresh.py`.

| Source | Command |
|---|---|
| Everything due | `.venv/bin/python tools/refresh.py [--year 2025]` |
| TrendForce rankings | `tools/trendforce.py` (due quarters), `tools/trendforce.py dram 3Q26`, `--url <release>` |
| UN Comtrade trade | `tools/comtrade.py 2024 [hs...]`, `tools/comtrade.py partners 2024 <hs>` |
| FAOSTAT crops | `tools/faostat.py 2020-2024 [material]` (downloads its own zip) |
| USGS minerals | `tools/usgs_mcs.py 2026 [material]`, `--find <commodity>` to see what's there |
| SEC 10-Ks | `tools/sec.py filings/facts/grep/add <ticker>` |
| Wikipedia as of a date | `tools/wikipedia.py grep <title> <date> <pattern>`, `add <title> <date> --as <id>` (early evidence for backtests) |
| Press releases in SEC filings (8-K, 6-K), by text and date | `tools/efts.py search '"Grasberg" mud' --forms 8-K --from 2025-09-01 --to 2025-09-30`, then `grep <url> <pattern>` |
| PDF text, image OCR | `tools/_extract.py` (`pdf_text`, `ocr_boxes`), on the Mac, no tokens |

- Scripts print one line per file written. Don't `cat` what they wrote unless a check failed.
- Every fetch goes through `tools/_fetch.py`: cached in `tools/.cache/`, paced, retried.
  Use it in new scripts too, so re-runs and later sessions don't download again.
- A script flags what it can't verify (`# CHECK:` lines, exit code 2) and prints a crop
  of the doubtful row. Look at that crop, not the whole image or page.
- When nothing covers a source: pull only the numbers you need with `curl … | python3`,
  or send a narrow question to a `web-fetch` subagent so only the answer comes back.
  Don't read whole pages or PDFs into context. Crop and shrink images with `sips` first.
- If you capture the same kind of source by hand twice, write a script for it.

## Open questions go to GitHub issues

An open question is a known gap, missing data, a bug you noticed but didn't fix, a
design choice left undecided, or follow-up work. If the user hasn't asked you to deal
with it in this session, file it as a GitHub issue before you finish the turn. Don't
leave it only in a doc, a code comment, `LEARNINGS.md`, or your reply.

- Check for duplicates first: `gh issue list --state all --search "<keywords>"`. If
  one exists, comment on it instead of opening a new one.
- Title: `supply-chain-atlas: <the question, in a few words>`. Label it `bug`,
  `enhancement`, or `question`.
- Body: what's unknown or broken, why it matters, where it lives (file paths and doc
  links), and what we'd try first. The repo is public, so nothing private goes in.
- In the matching doc's "Open questions" section, keep one line per question ending
  with the issue link, e.g. `- **Joint ventures.** Kioxia and SanDisk share plants
  but a facility has one operator. (#12)`. The doc says what the gap is. The issue
  tracks the work.
- When you resolve one, close its issue with a comment saying what changed, and
  remove the line from the doc in the same change.
- In your final message, list the issues you opened, with their numbers.
