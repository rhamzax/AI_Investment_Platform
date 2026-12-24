# M1-7 fix 1: the backtester has landed

Your branch now holds `backend/backtest/`. 9 of 12 tests pass. No expected number may change unless you find a mistake in your own working and say where.
- The field naming the condition that caused a sell is `condition`, a string such as `"max_holding_days 2"`. Use it.
- A test period needs at least 4 trading days, which is accepted. Lengthen the "signal on the last day" case by hand and keep what it proves. Add a test that a shorter period is refused.
- Your readings of the design note agree with the backtester's: Sharpe starts from the period's start value, the fill day is day 0, and the stop is measured from the buy price with slippage.

If a number now disagrees, do not change either side. Report both, with the working. Run `python -m pytest backend/tests/test_backtest_by_hand.py`. Reply in 8 lines or fewer.
