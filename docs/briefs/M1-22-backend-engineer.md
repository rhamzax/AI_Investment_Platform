# M1-22: a test that never bought anything must say so

Seen by a user: "Buy apple whenever it drops more than 5%" became "close below the lowest close of the last 2 days, including today". That can never be true, so the test returned 0.0% and said "Fewer than 30 trades, so this result could be down to luck". That is misleading: nothing was ever bought.

In `backend/routes/backtests.py`:
1. When a result has no closed trades and no open positions, store one warning in place of the "too few trades" one: "These rules never triggered on these dates, so nothing was bought. This tells you nothing about the idea. Check the buy rule." Other warnings stay as they are.
2. Add the text for a new code, `daily_trading_costs`: "This trades every day. A cost of 0.05% on each buy and each sell adds up to about 22% a year." The quant engineer adds the code itself.

Test both. Also test that a result with one open position and no closed trades does not get the new text. Do not edit an existing test, `backend/strategy/`, `backend/backtest/` or `backend/agents/`: another engineer is working there.
Run `python -m pytest backend`. Answer under 80 words with the real output.
