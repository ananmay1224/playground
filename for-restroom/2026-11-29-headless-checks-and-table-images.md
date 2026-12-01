---
source: supply-chain-atlas
date: 2026-11-29
---

## What happened
To check a page change on a Mac with no Node or Chrome, a 50-line Swift script using
WKWebView loaded index.html, ran JS steps (click a tab, drag a slider), collected
`window.onerror` and saved PNG screenshots. Separately, backfilling seven years of
TrendForce market-share rankings: regex over the press-release prose garbled about a
third of the numbers, but the ranking table images read cleanly and include the prior
quarter's restated column.

## The insight
- macOS always has `swiftc` with the Command Line Tools. A WKWebView harness is a
  dependable headless browser for rendering and screenshot checks. For a quick JS
  syntax check, `osascript -l JavaScript` with `new Function(src)`.
- When a source publishes its data as table images, read the images. Don't parse
  the surrounding prose, which covers only the headline numbers and phrases them
  inconsistently.

## Evidence
- `supply-chain-atlas/tools/screenshot.swift`
- `supply-chain-atlas/data/obs/` (95 release files transcribed from table images)
- `supply-chain-atlas/LEARNINGS.md` (2026-11-29 bullets)
