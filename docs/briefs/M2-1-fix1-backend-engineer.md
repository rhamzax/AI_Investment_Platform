# Part 1: M2-1 fixes

1. `fetch_orders` reads one page, and Supabase returns at most 1,000 rows. Past that, cash and holdings are wrong in Python. Read every page, or work from totals. Do the same check for `/paper/account/history`.
2. ETF `yield` from Yahoo is a fraction while `dividendYield` is a percent, so a fund shows a yield 100 times too small. Return percent for both, and test both.
3. `YFinanceProvider.search`: a result that is not a dict crashes on `q.get`. Skip it.
4. A holding with no recent price is valued at cost with no sign of it. Keep the value, add `price_missing: true` on that holding, and leave its day change null.

# Part 2

# M1-26 and M1-23 task 3: comparison rows, and the day-by-day routes

1. `run_job` also loads QQQ and passes `benchmarks={"QQQ": bars}`. If QQQ's prices can't be loaded, the test still finishes without it. `results_row` stores `spy.comparison` as `[{name, start, end, return, cagr, max_drawdown}]`: dollars for start and end, fractions for the rest, `max_drawdown` zero or negative, `cagr` null when None. Curve points get `qqq` when it is there. Fix the `for d, s, y in r.curve` unpacking. Add plain text for the `benchmark_left_out` warning.
2. Store the daily record in `backtest_details` and add the three owner-only routes, as `docs/design/M1-23.md` describes. The table exists in the live database (migration 003). Keep the newest 20 per user. If saving the record fails, the result is still saved.
3. Agents must still never see held-out numbers: `_change_context` must not read `spy` or the details. Add a test.

Tests: a missing QQQ, an old row, a non-owner gets 403, another user's id gets 404, the 21st record removes only that user's oldest. Do not edit existing assertions unless a shape above changed; if so, list them. Run `python -m pytest backend`. Answer under 120 words with the real output.
