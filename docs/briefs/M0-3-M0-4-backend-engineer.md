# M0-3 and M0-4: lock down the older tables and routes

The live database still has "allow all" policies on `positions`, `memos`, `theses`, `tickers`, `raw_data_cache` and `daily_prices`, and the older routes in `backend/main.py` need no login. Follow `docs/design/M0-1.md` §2, §3, §5 and §6.

1. Write `backend/db/migrations/001_m0_auth.sql` from §5 and give `schema.sql` the same end state. Leave out `begin;` and `commit;`: the orchestrator applies it in one transaction. It must be safe to run twice. You cannot reach the database, so do not try.
2. In `backend/main.py`, require a valid login (`auth.get_current_user`, already used by the M1 routes) on every route except `/health`. `/generate/{ticker}` is owner only, as the design says.
3. Every query on `positions` filters by the signed-in user, and new rows get their `user_id` from the token, never from the request body. Deleting another user's position gives 404.
4. `/prices/sync`: only a signed-in user, and it reads only what it needs.
5. CORS: allowed origins come from a setting named in `.env.example`, default `http://localhost:3000`. Never `*`.
6. An unhandled server error must still carry the CORS headers and a plain message, so the page can show it.
7. Tests with two users for each route: signed out, wrong user, right user. No network. Do not loosen any existing test.

Do not touch the frontend, `docs/SPEC.md` or the M1 routes. Run `python -m pytest backend`. Answer under 150 words: what changed, the real test output, and the exact order in which the code and the migration must go live so nothing breaks.
