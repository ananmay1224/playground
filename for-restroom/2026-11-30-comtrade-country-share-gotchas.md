---
source: supply-chain-atlas
date: 2026-11-30
---

## What happened
We computed each country's share of world exports by HS code from UN Comtrade's free API. The first results were misleading in five ways:

- Taiwan looked minor in chips.
- Hong Kong looked like a memory-chip powerhouse.
- Ukraine looked irrelevant to neon.
- Early-year backtests used a world total built from only a handful of countries.
- Norway's code loaded as `false`.

## The insight
Before trusting a country trade share, check these:

- **Missing reporters.** Taiwan doesn't report to Comtrade. Code 490 ("Other Asia, nes") is only part of its trade, so treat it as a floor or use BACI's mirror data.
- **Re-export hubs.** Hong Kong reports no separate re-export flow; Singapore, the Netherlands, Belgium and the UAE re-export heavily too. Give them a low end of 0.
- **Code breadth.** An HS code can be far broader than the product. Prefer a sourced product-level share whenever one exists.
- **Release dates.** Countries release a year's data over months or years. For `as_of` backtests, keep each reporter's own release date and widen the range for reporters that haven't released yet.
- **YAML codes.** Quote ISO codes in YAML.

## Evidence
- `supply-chain-atlas/docs/model/trade.md` (Decisions)
- `supply-chain-atlas/atlas/trade.py` (`REEXPORT_HUBS`, `UNDERREPORTED`, `export_share`)
- `supply-chain-atlas/tools/comtrade.py`
- `supply-chain-atlas/LEARNINGS.md`
