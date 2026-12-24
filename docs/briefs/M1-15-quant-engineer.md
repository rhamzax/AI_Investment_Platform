# M1-15: a result must show positions that were never sold

Seen with a real test: "AAPL and MSFT above their 50-day average, 10% stop loss" returned +116%, bought both and never sold. The stored result says 0 trades and an empty list, so the page says "The test made no trades".

1. `backend/backtest/`: return the positions still open on the last day: ticker, buy date, shares, buy price, the last close and the return to that close, worked out the same way as a closed trade except that nothing was sold. Do not change any existing number: trades, win rate and returns keep counting closed trades only.
2. `backend/routes/backtests.py`: append them to the stored `trades` list with the same keys as a closed trade. `exit_date` is null, `reason` is an empty string, `return` is a fraction. No database change.
3. The rules text says "Hold at most 1 positions". Make it "1 position" when the number is 1.
4. Tests worked out by hand: one position open at the end, one closed and one open, none open.

Run `python -m pytest backend`. Answer under 100 words with the real output.
