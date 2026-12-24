# M1-26: results open with one big chart and a table

Hamza wants a result to open like a portfolio tool: ending value and return first, then a big chart of the strategy, QQQ and SPY, then a table. Rework the top of `ResultBody.tsx` and `BacktestChart.tsx`.

**Data** (backend adds this; it needs no new column)
- `backtests.spy.comparison`: `[{name, start, end, return, cagr, max_drawdown}]`. Names are "Strategy", "SPY" and "QQQ". `start` and `end` are dollars; the rest are fractions (0.184 is 18.4%), `max_drawdown` is zero or negative, and `cagr` is null under a year.
- Each `curve` point gets `qqq` (a number, or missing).
- Older tests have neither. They must still open well: hide the table and the QQQ line, and show one line that says to run the test again to compare with QQQ.

**Page, in this order**
1. Ending value and return over the whole test, with SPY's and QQQ's beside it in the same size and weight, and the dates.
2. The chart: full width, at least 420 px tall on desktop and 300 px on a phone. Three lines, dollar values on the right, years below, each line labelled with its name at its end (labels never overlap), plus a legend. Lines must differ by more than colour. Shade or mark where the held-out dates start. Keep the drag, keyboard reading and buy and sell marks.
3. The table: Investment, Ending, Return, CAGR, Max DD. Explain CAGR and Max DD in a few words each. On a phone it must fit 390 px without sideways scrolling.
4. Then built-on against held-out, as now, with the sentence that held-out is the fairer look. This must stay clearly visible: the whole-test figure includes the dates the rules were shaped on, so say that beside it.
5. The rest as it is now.

Use colour tokens, not hard-coded colours. Never compute a return in the browser: read it from the row.

Also remove the old confidence list from Home, and its query if nothing else uses it.

The `*_pct` fields in the brokerage routes are percent numbers, as you assumed (1.25 means 1.25%).

Your M2-1 work is committed and this branch includes it. Run `npm run lint && npm run build`. Answer under 120 words with the real output and what to check in the browser.
