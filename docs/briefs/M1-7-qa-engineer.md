# M1-7 Hand-worked backtest tests

The M1 acceptance check is "One simple strategy matches a hand calculation". Write `backend/tests/test_backtest_by_hand.py` from `docs/design/M1-2.md`, `docs/SPEC.md` sections 4 to 6 and the StrategySpec in `backend/strategy/spec.py`. The quant engineer is building `backend/backtest/` now. Do not look for that code: your numbers must come from the rules alone.

- Use tiny price tables written in the test, with short periods such as `sma` 2 and `highest` 3. Show the working in comments, step by step, so Hamza can follow it with a calculator: signal day, fill day, price with slippage, shares, cash, value.
- Never compute an expected number with a copy of the algorithm. Write the numbers out.
- Cases: one ticker with a winning trade then a losing one; stop loss; max holding days; the sizing % on several tickers with fewer places than signals, decided by rank and then by ticker order; a missing bar; a signal on the last day; a position still open at the end; a trade that crosses the split; no trades at all; and return, drawdown, win rate and Sharpe for both periods and SPY on one small case.
- The spec's traps: a price that would only be known tomorrow, and a sell and a buy on the same open where the buy needs the sell's cash.
- `pytest.importorskip("backtest")` until the backtester lands.

If two readings of the note give different numbers, say so. That is a finding. Run `python -m pytest backend`. Reply in 15 lines or fewer.
