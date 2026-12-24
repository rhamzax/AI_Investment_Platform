# M1-23: let users inspect a backtest day by day (data design)

Hamza: "I should be able to inspect the strategies a lot more, since currently I don't even know how we are calculating stuff. I should be able to inspect the graph on each date."

Write `docs/design/M1-23.md`, under 120 lines. Design only, no code. It must let the result page answer, for any trading day in the test:
1. Strategy value and SPY value on that date, cash, and what was held (shares, close, value).
2. What happened that day: buys and sells with shares, raw price, price after the 0.05% cost, and money in or out.
3. Why: each buy and sell condition with the real numbers on both sides and whether it held, such as "RSI(14) was 28.4, below 30: yes". Also why nothing happened on a quiet day.
4. For one stock: its daily price with the averages or levels the rules use, and buy and sell markers.
5. How each headline number is worked out from these: return, SPY return, biggest fall, win rate, Sharpe.

Read `backend/backtest/`, `backend/strategy/`, `backend/routes/backtests.py`, `backend/db/migrations/`, `docs/SPEC.md` sections 5 and 6, and `docs/briefs/M1-20-quant-engineer.md` (overnight and same-day schedules, being built now).

Decide and give reasons:
- Store a daily record with the result, or work it out again when asked. Today the stored curve is weekly, saved prices are refreshed, and adjusted prices can change later. What the user inspects must match the saved result exactly, or say plainly that it does not. Give real sizes for 1 and 25 tickers over 10 years.
- The exact JSON for a day, a trade and a stock series. Load on demand, not all with the page.
- Values come from the same engine and signal code as the test, never from a second calculation.
- Every read is limited to the signed-in user's own backtests.
- What old results show, since they have no daily record.
- Whether the database needs a change. If so, write the SQL in the document, do not apply it.
End with the tasks in order, split so quant, backend and frontend can work at the same time, with acceptance checks. Put scrubbing the existing chart first if it can ship alone.

Answer under 120 words: the decision, the database change if any, and what needs Hamza's approval.
