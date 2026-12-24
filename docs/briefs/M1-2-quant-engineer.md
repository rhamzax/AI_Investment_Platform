# M1-2 The backtester

Your branch holds your M1-1 work and `backend/market/` from M1-3. Build `backend/backtest/` exactly as `docs/design/M1-2.md` says, with tests in `backend/tests/`. If the note is wrong or unclear somewhere, follow SPEC and `verify/Agentum/Account.lean`, and tell me. QA is writing hand-worked tests from the same note without seeing your code, so keep to its names.

- **One Bar type.** Remove `strategy.signals.Bar` and use `market.Bar`. Check numbers in one place only.
- **Speed.** `exit_signals` recomputes every indicator for each trade. Compute each indicator once per ticker per run and share it, without a second copy of the signal rules. One ticker over 10 years must finish in under 10 seconds, including `rsi` and `ema` at period 250. Report the time for 1 and for 25 tickers. The indicators stay exact.
- Paper trading (M2) will use the same decide and fill steps one day at a time. Keep those as plain functions that take the account and the day. Do not build paper trading.
- `BacktestResult` keeps `in_sample` and `held_out` as separate objects. Nothing that describes the held-out period may appear in `in_sample`.
- Tests: fills on the next open and never the same day, slippage on both sides, whole shares, cash never negative over many seeded random runs, changing any future price never changes an earlier trade, a missing bar, several tickers competing by rank, the split, every metric on a small case, and the same input giving the same result twice.

Run `python -m pytest backend`. Reply in 15 lines or fewer: files, real output, times, choices, what is unproven.
