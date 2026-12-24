# M0-1 Design accounts and data ownership

Read CLAUDE.md, docs/SPEC.md (sections 2, 3.3, 3.5, 7, 8) and the M0 part of docs/TASKS.md, then the existing code: backend/db/schema.sql, backend/db/client.py, backend/main.py, backend/ingestion/base.py, backend/agents/pipeline.py, ai_investment_platform/lib/*.ts, every page and component that uses `supabase` or `fetch`, and testing_scripts/conftest.py.

Write only `docs/design/M0-1.md`, under two pages. Do not implement anything. Cover:
1. Sign-up, sign-in, sign-out, password reset and email confirmation with Supabase Auth in Next.js 16. Both Server and Client Components read from Supabase today. Say how each gets the session, and whether a new package such as `@supabase/ssr` is needed.
2. How FastAPI checks the login token. `SUPABASE_JWKS_URL` is already a variable name in backend/.env.example. Choose the simplest secure way and give the exact dependency function signature, the 401 and 403 response shapes, and how tests can replace it without network calls.
3. The owner role: how one account is marked as owner so a user cannot grant it to themselves, and how both database policies and FastAPI check it.
4. A table-by-table list: which tables get `user_id`, which are shared, and who can read each one. Bull, bear and judge output (theses, memos) and the research desk are owner only (spec 3.3). Raw prices must not be downloadable by users (spec 7), but the owner's holdings page reads daily_prices today. The publishable key with no login must read nothing. Only the backend writes.
5. The exact SQL for the policies, and a migration for the existing database, including what happens to existing `positions` rows, which have no owner. It must be safe to run twice. Realtime on `memos` must still work for the owner.
6. CORS: the setting name, its default for local use, and the deployed frontend.
7. What the existing Selenium tests in testing_scripts/ and the Jenkins test stage will need in order to sign in. Do not change jenkins/.
8. A table of every backend route: who may call it, and the status codes for no token, a bad or expired token, a non-owner, and another user's row.
9. What can go wrong, and how to test each M0 acceptance check without touching the real database.

End the note with a section "Needs Hamza's approval" that lists every policy or access decision, one line each, with your recommendation. Never read .env files.

Reply with a short summary and those approval items.
