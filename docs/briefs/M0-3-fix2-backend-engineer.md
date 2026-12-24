# M0-3 fix 2: the lockdown without an owner account

Hamza decided his account is the same as every other user's: nobody is marked as owner. Your branch already contains M0-3 merged with the latest work. Finish it on that basis. It must be merged before the app goes online.

1. **`001_m0_auth.sql`:** no owner check, and no `is_owner()` function. Rows in `positions` that have no user go to one account, whose id is passed in when the migration is run (a `psql`-style variable does not work through our tool: use a clearly marked placeholder that makes the script fail if it is not replaced). Never write an email, id or ticker in the file. `theses` and `memos` get no read policy: only the backend can reach them. Update `schema.sql` to the same end state.
2. **`/generate/{ticker}`:** nobody can be an owner, so take the route out of the app, and say what in the frontend still calls it. Keep the agent code: M1-30 reuses it.
3. **CORS and errors:** keep M0-3's allowed addresses from `CORS_ORIGINS` and its plain 500 answer with the right headers. We saw the bug live: a crash in `/paper/account` reached the browser as a CORS error.
4. **Every route:** a test that walks `app.routes` and fails if any route except `/health` (and FastAPI's docs pages, which should be off unless a setting turns them on) answers without a token. New routes must be caught by it automatically.
5. `/paper/*`, `/market/*` and the older routes keep working. Two-user tests for positions.
6. `requirements.txt`: give each line an upper limit at the next major version, using what `.venv` has installed.

Do not run anything against the live database. Existing assertions stay, except those that expect an owner: list each one. Run `python -m pytest backend`. Answer under 150 words with the real output.
