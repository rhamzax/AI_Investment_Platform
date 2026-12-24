# M2-1: practice brokerage, backend

Build the tables, functions and routes in `docs/design/M2-1.md`. Follow the names and shapes exactly: the frontend is being built from the same page now.

- Put account and order logic in `backend/paper/`, routes in `backend/routes/paper.py` and `backend/routes/market.py`. Reuse `market/cached.py`, `auth.get_current_user`, and the slippage value from the backtester.
- Extend `PriceProvider` with one method for company details; no yfinance call in routes. Cache details for a day in memory. Move the existing ticker search behind the provider too.
- Explore must answer in under 2 seconds once cached. Load missing prices a few at a time, and leave out a stock that fails instead of failing the page.
- Write the migration, do not run it. No file may contain real holdings.
- Tests, with fixed prices and no network: fills on the right day, weekend, before and after 9:30 New York, missing price waits, limit better-of rule, dollar buy rounding, cash and share limits including waiting orders, the 10% rule, same `client_id` twice, settling twice, cancel after fill, average cost after partial sell, two users who cannot see or cancel each other's orders, no token gives 401. Say which SQL behaviour the fake database can't prove, so I can check it live.

Run `python -m pytest backend`. Answer under 150 words with the real output.
