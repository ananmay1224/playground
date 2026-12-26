# Research notes

Reviews of the literature and one-off analyses that inform the model, kept so later work
can cite them instead of redoing them. Unlike `docs/model/`, these describe questions,
not code, and they're dated: each says what was true when it was written.

| Note | Question |
|---|---|
| [forecasting-edge.md](forecasting-edge.md) | **Start here.** Why can't the graph forecast share prices: efficiency, data or technique? (2026-12-25) |
| [diagnostics.md](diagnostics.md) | Our own data: what perfect commodity foresight would buy, test power with clustering, look-ahead, factor controls (scripts in `tools/research/`) |
| [lit-links.md](lit-links.md) | Do supplier and customer links predict returns? Customer momentum and its decay |
| [lit-events.md](lit-events.md) | How fast are supply shocks priced? Drift, competitor effects, event-study power |
| [lit-commodities.md](lit-commodities.md) | Are commodity prices forecastable, do exposed stocks lag them, and does alternative data help? |
| [lit-limits.md](lit-limits.md) | What hit rate is realistic? Hit rate, information coefficient, Sharpe ratio and sample size |

Verification marks in the literature notes: a claim is marked as checked against the paper
(full text or abstract), partly checked (secondary source or snippet), or unchecked.
Treat unchecked numbers as placeholders.

How these were made: four literature reviews and one diagnostics run, done in parallel by
subagents and then checked and combined by hand. Papers are summarised, not copied; follow
the links for the originals.
