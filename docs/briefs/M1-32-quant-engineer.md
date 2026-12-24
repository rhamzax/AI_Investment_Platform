# M1-32 (I1): scoring for agents that keep improving a strategy

Hamza wants agents that improve a strategy by themselves, over and over. Build task I1 of `docs/design/M1-28.md`: the three date parts, stretch scores, the keep rule and the neighbour check in `backend/backtest/stretches.py`. Code decides what is kept; agents only propose.

Because this will run again and again, add one thing the design leaves open: the more versions tried, the more likely a lucky one passes. Make the bar for keeping a change rise with the number already tried on that strategy, across all runs. Pick a simple, standard way to do it, explain it in two sentences a non-expert can follow, and prove it with a test: improve a strategy on pure random prices for 200 tries, over many seeds, and report how often anything is kept, with and without your rule.

No AI, no network, no database. Hand-worked tests. Run `python -m pytest backend`. Answer under 150 words with the real output and the false-improvement rates.

## Also in this task (added 2026-12-24)
- `backtest/explain.details` sends a daily `qqq` list (same length as `dates`) when the run had QQQ, and leaves the key out when it did not. Old saved records without it must still work.
- QA's second backtester (`backend/tests/reference/`) must still agree. Run `python -m pytest backend/tests/reference` and report the output.
