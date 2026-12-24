# M1-23 fix 1 and M1-26: faster records, and QQQ beside SPY

## 1. Speed
Checked on a busy computer: 25 tickers with `daily_after_close` took 11.47 s and failed your own 10 second test. Do the fix you proposed: work out the entry conditions once and use the result for both the decision and the record. Also look for the biggest cost with a profiler before changing anything else. Aim for under 6 s on a quiet computer. Do not raise the limit in the test. Numbers and the record stay exactly the same.

## 2. Comparison table
Hamza wants the result to open with a table and chart like this: Investment, Ending, Return, CAGR, Max DD, for the strategy, QQQ and SPY over the whole test, on the same dates and with the same start money.
- `run_backtest` takes an optional `benchmarks` mapping of ticker to bars, by default empty. Each is bought on the first day exactly as SPY is, with the same slippage, and held.
- New result field `comparison`: one row each for the strategy, SPY and every benchmark: name, start, ending value, return, CAGR and biggest fall over the whole run. CAGR = (end / start) ^ (365.25 / calendar days) - 1. None when the run is shorter than a year.
- Every point in `curve` and in the daily record can carry the benchmark values, without changing what is there now.
- A benchmark with no price on the first day is left out, never guessed. A missing bar later keeps the last known close, as `mark` does.
- With no benchmarks, every existing result is unchanged.

Tests worked out by hand for CAGR and one benchmark, and existing tests unedited. Run `python -m pytest backend`. Answer under 120 words: the real output, the new times, and the exact names for the routes.
