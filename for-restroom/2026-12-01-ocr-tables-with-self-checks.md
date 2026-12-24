---
source: supply-chain-atlas
date: 2026-12-01
---

## What happened
Tallying past session transcripts showed that image reads cost the most context, mostly
full-size screenshots and table images transcribed by eye. We replaced the
by-eye transcription of TrendForce ranking tables with a script: macOS Vision OCR (a
small Swift file compiled on first use), parsed into rows, checked against itself, and
written straight to YAML with one line of output per file.

## The insight
- On-device OCR is free, but don't trust its confidence: Vision reported 1.0 on a
  wrong digit (72,800 as 12,800). Make the data check itself instead: rows sum to the
  printed total, revenue / share gives the same market size on every row, and growth
  matches the two period columns.
- When a check fails, re-run OCR on a 2x or 3x upscaled copy before asking anyone.
  In our tests that fixed every digit error.
- If it still fails, show the agent or person only a crop of the doubtful row
  (`sips -c`), not the whole image. A 200x30 strip costs almost nothing to view.
- Regression-test the script against the files people already transcribed by hand.
  On 67 tables: 58 came out identical, 9 were flagged, and none was silently wrong.
- More generally, scripts that write the data files and print one line each, plus a
  shared disk cache for every fetch, keep data capture from filling the context.

## Evidence
- `supply-chain-atlas/tools/extract.swift`, `supply-chain-atlas/tools/_extract.py`
- `supply-chain-atlas/tools/trendforce.py` (`check()`, the scale retry in `capture()`)
- `supply-chain-atlas/tools/_fetch.py`
- `supply-chain-atlas/docs/model/feeds.md` ("Table images are read by OCR...")
