# M1-31: can people rely on our backtests?

Hamza: the whole point of the site is that people get reliable backtests for everything they put in. Try to prove ours wrong.

1. **A second backtester, written separately.** In `backend/tests/reference/`, write the simplest possible day-by-day simulator from `docs/SPEC.md` sections 4 to 6 and `docs/design/`. Do not read or import `backend/backtest/` or `backend/strategy/{signals,indicators}.py` while writing it: a copy proves nothing. Slow and plain is fine. If the documents leave a rule unclear, write the question down before looking at our code.
2. **Compare every trade, not only the total:** dates, shares, prices, reasons, cash each day, final value, biggest fall, SPY. Use all three schedules, every operator, indicator and exit rule, several tickers, ranking and position limits. Use hundreds of random valid specs with a fixed seed, and random price histories with gaps, missing days and equal prices.
3. **Real prices:** `.company/prices.json` in your worktree has real daily bars, `{ticker: [[date, open, high, low, close, volume], ...]}`. Never commit it. Skip that test when it is missing.
4. **Traps to test directly:** changing any price after day t never changes a decision on or before day t; a buy never uses that day's close unless the schedule says so; both a stop and a target passed on one day; a stock that starts trading mid-test; a first or last day trade; slippage on every fill; a stock split inside the test; money adding up each day; the same spec and data twice giving the same answer.
5. **What the user is told:** list each case where a number is right but could still mislead, such as stocks chosen because they already did well, few trades, dividends, taxes, one lucky period, and many versions tried. Say which ones the results page warns about today and which it doesn't.

Do not fix product code and do not adjust the reference to match ours. For each disagreement give the smallest example, which side follows the spec, and why. The normal run must take under 30 seconds: put the long random run behind a marker, and run it once yourself.

Run `python -m pytest backend/tests/reference`. Answer under 200 words: how many cases agreed, every disagreement, unclear rules, and the misleading cases with no warning.
