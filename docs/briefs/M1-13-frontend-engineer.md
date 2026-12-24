# M1-13 Real data only

Hamza, 2026-12-24: "I never want to be using sample data ever again it should alway be real stocks and historical prices". Contract: `docs/design/M1-4.md` §2 and §3. Migration: `backend/db/migrations/002_m1_strategies.sql`. The routes are built.

1. Delete all sample data and every switch for it: `lib/sampleRows.ts`, `SampleLabel`, `SAMPLES_ON`, `?run=sample-…`, `?sample=…`, `sample` props, "Play it again", and any made-up strategy, ticker or number on any page, Verified and Paper included. Keep `Disclaimer`.
2. `lib/queries.ts` reads the signed-in user's rows from Supabase (`strategies`, `strategy_versions`, `backtests`, `agent_runs`, `usage`). Forms call the real routes through `postJson`. If a table does not exist yet (PostgREST `PGRST205` or Postgres `42P01`), show one plain message, "Saving strategies isn't set up yet", never a crash and never fake rows.
3. The whole path must work: type an idea on Home or `/new` → `/new?run=<id>` with the building animation → questions if asked → the rules in plain English → "Run backtest" → the running state → results. `agent_runs.step` is `reading`, `stocks`, `rules` or `checking`: the animation follows it and never runs ahead.
4. Update `lib/m1Types.ts`: `win_rate`, `sharpe` and the backtest dates can be null. Show "–", never 0.
5. A page with nothing real behind it shows an honest empty state. Verified: "No strategy has been verified yet", with what the check covers. Paper trading: say it isn't built yet, with no numbers and no dead buttons. Remove links to pages that lead nowhere.
6. Home: with no strategies, show the idea box and, beside it, three short steps of what happens next. Change the second example to "Buy SPY when RSI drops below 30, sell when it rises above 55". `/` shows Home in production too.
7. Wide windows: Hamza's is 2540 px. On `/strategies/[id]`, close the empty middle by giving the rules and the result real width. `/new` and `/account` use the space too. Keep 390 px working.
8. `lib/format.ts` and every shown number stay as the backtester wrote them.

Checks: `npx tsc --noEmit`, `npm run lint`, `npm run build`, and a search showing no `sample` left in `app/`, `components/` and `lib/`. You have no real database here, so say what you could not check. Answer under 200 words.
