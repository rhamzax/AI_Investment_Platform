# M1-12 Connect the real idea flow (backend)

Read `docs/design/M1-4.md` (the contract: tables, routes, running a test, Strategist limits) and `docs/design/M0-1.md` §2 (`backend/auth.py`). Hamza approved the M1-4 tables and policies on 2026-12-24. Stay on your current branch. Everything you call already exists here: `agents.strategist.run_strategist`, `backtest.run_backtest`, `market` providers, `strategy.describe`, `agents.llm.price_for`.

Build the smallest version that fully meets M1-4:
1. `backend/db/migrations/002_m1_strategies.sql`, in one transaction, safe to run twice, only adding things. All seven tables of M1-4 §1, RLS and revokes, the no-update trigger, `take_quota` and `refund_quota` (set `search_path`, revoke execute from public, anon and authenticated, grant it to service_role). Add nullable `agent_runs.step` (`reading`, `stocks`, `rules`, `checking`). Same end state in `schema.sql`. Do not touch existing tables or their policies.
2. `backend/auth.py`: `get_current_user` from M0-1 §2 with PyJWT and the JWKS. Check signature, issuer, audience and expiry. Allow only the asymmetric algorithms ES256 and RS256. Use it on the new routers only. Do not use `require_owner` yet.
3. Routes: POST `/strategist/runs`, `/strategist/runs/{id}/answers`, `/backtests`, `/strategies/{id}/versions`, `/strategies/{id}/change`, with exactly the status codes in M1-4 §2. The quota calls, stale-run rule, startup sweep and one-running-job rule are as in §3 and §4.
4. Test period: 10 years to the last completed close, with 420 extra days before it for the indicators. Use `CachedProvider(YFinanceProvider())` kept for the life of the process. Do not build the `prices_daily` read and write path now: leave a `shortcut:` comment. An unknown ticker or missing prices gives a `failed` row with a plain message naming the ticker.
5. Results JSON must match `ai_investment_platform/lib/m1Types.ts` `PeriodMetrics` and `BacktestRow`: `total_return` and similar fields are fractions (0.184), `vs_spy_points` is in points. Curve is weekly. Turn warning codes into plain sentences if the frontend type expects text.
6. `scripts/run_migration.py <file.sql>`: import `ask_secret` and `call` from `scripts/setup_email.py`, let the user pick the project the same way, show the file name, ask for a yes, and POST the SQL to `/projects/{ref}/database/query`. Never print or save the token.

Every query filters by `user_id`. Never store or return exception text to users: log it.

Tests, no network, fake LLM, sample prices: no, junk, expired and wrong-algorithm tokens give 401. Another user's id gives 404. Second running job gives 409 with the id. Over the limit gives 429, and the spend limit gives 503. A run reaches `done` with a saved strategy, `needs_answer` then `done`, and 3 bad replies give `failed`. A backtest reaches `done` with the right JSON shape, and an exception gives `failed`, never a stuck `running`.

You cannot reach the real database, so say plainly that the SQL has not been run. Final answer under 200 words: files, test counts, anything unfinished, any difference from M1-4.
