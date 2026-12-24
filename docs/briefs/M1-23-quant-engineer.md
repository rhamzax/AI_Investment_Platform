# M1-23, task 2: record every day of a backtest

`docs/design/M1-23.md` is approved, and the table exists. Do task 2 in it: the engine records its working during the same run as the headline numbers. Read the whole design first.

M1-20 landed after it was written, so also cover:
- `overnight` and `open_to_close`: fills at the open and at the close on the same day, sell reasons `next_open` and `same_close`, dropped buys, and no `entry` meaning every day.
- `days_ago`, `of` and `times` in operand keys, and `gain_target_pct`.
- `slippage_paid`: include it in the workings.

Hard rules:
- Every existing number stays the same, and existing tests pass unedited.
- Values come from the engine as it runs, never from a second calculation. A test checks that the daily record adds up: cash plus holdings equals the account value every day, the last day gives the headline return, and the fills give the listed trades.
- Do not write routes or database code. Export plain functions the routes can call: the record to store, and one day, one stock and the workings cut from a stored record. Say their exact names.
- Save one small real-shaped example of each response as JSON in `backend/tests/fixtures/`, for the frontend to build against.
- Measure and report the real JSON size and the run time for 1 and 25 tickers over 10 years, for `daily_after_close` and `overnight`. If 25 tickers passes 10 MB or 10 seconds, say so and propose the smallest cut.

Run `python -m pytest backend`. Answer under 150 words with the real output, sizes and times.
