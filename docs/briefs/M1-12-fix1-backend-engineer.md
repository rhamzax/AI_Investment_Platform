# M1-12 fix 1

The review found no blocking issue. Fix these, each with a test, and change nothing else:
1. `routes/strategist.py` `_update`: only write while the row is still `running`. If the row was marked failed in the meantime, do not save a strategy. Keep the whole run under 4 minutes, so the 5-minute stale rule can never hit a live run (give the job a deadline checked before each try, and lower the timeout or retries).
2. When a call costs more than its reservation, add the difference to `spend_daily`, even past the cap. Do this in SQL inside `refund_quota` or a small sibling function, with the same revokes and grants, in both the migration and `schema.sql`.
3. `max_drawdown_pct` given to the Strategist must be positive, as the backtester returns it.
4. Every stored number comes from the backtester: SPY over the whole run, and each trade's return. If `BacktestResult` lacks one, add the field in `backend/backtest/` without changing any existing number, and use it.
5. Check the 25-strategy cap again at the moment of saving, on the answers route too.
6. A missing Sharpe or win rate is stored as null, never 0.

Run `python -m pytest backend`. Answer under 120 words.
