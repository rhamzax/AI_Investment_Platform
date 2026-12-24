# M1-31 questions the documents leave open

Written BEFORE reading `backend/backtest/` or `strategy/{signals,indicators}.py`.
`reference/sim.py` picks the reading in the "Reference reads it as" column. Nothing was changed
after comparing. A disagreement caused by one of these is "unclear rule", not a proven bug.

| # | Question | Reference reads it as |
|---|---|---|
| Q1 | How is `ema` seeded? | SMA of the first n values, alpha = 2/(n+1), first value at bar n |
| Q2 | How is `rsi` seeded, and what is it when nothing falls / nothing moves? | Wilder: mean of first n changes, then (prev*(n-1)+x)/n. Loss 0 and gain > 0 = 100. No move at all = 50 |
| Q3 | `crosses_above` at equality? | yesterday left <= right and today left > right (below mirrored with >= and <) |
| Q4 | Is the stop/target base the raw open or the filled price with slippage? | The filled price (slippage included). Stop: close <= base*(1-p/100). Target: close >= base*(1+p/100) |
| Q5 | `max_holding_days` counts what? | Trading days of the test (SPY dates) since the buy fill day. Exit when count >= N |
| Q6 | Which exit condition is "the condition that caused the sell" when several hold? | The first listed one that holds (`any`); every one (`all`). Only the count and rule-or-comparison are compared, because the text format is not written anywhere |
| Q7 | `days_ago` counts the stock's own bars or the test's trading days? | The stock's own bars (M1-20 says "bars earlier") |
| Q8 | Waiting buys: in what order are they filled over several days? | Oldest decision day first, then rank |
| Q9 | Zero shares at fill: does the order wait or vanish? | Vanishes |
| Q10 | Rank when the `rank_by` indicator is None for a qualifying stock? | Last, ticker order among them |
| Q11 | Overnight: does a position whose sell is waiting (no bar) take a slot at the next decision? | It does not block the decision, but the ticker cannot be bought, and slots are re-checked at fill |
| Q12 | Sharpe: is the first daily return of a period measured from the period's start value? | Yes |
| Q13 | `inspect.html` says RSI is "rounded to one decimal before the rule compares it". SPEC 6 says exact | Exact (SPEC) |
| Q14 | Prices are adjusted. A split not in the data is a real crash to every engine. Does any doc say what to do? | Nothing; treated as data |
| Q16 | "Without `rank_by`, ticker order decides" (SPEC 5): alphabetical, or the order the user listed them? | Alphabetical |
| Q15 | Does the held-out period's `trades` count by sell date? | Yes (M1-2) |
