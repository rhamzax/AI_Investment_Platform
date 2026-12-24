# M0-3 fix 1

Change only these, each with a test that fails when the fix is removed:
1. `daily_prices`: any signed-in user may read it, not only the owner. Without this a user who is not the owner sees wrong values on Holdings. Change the policy in `001_m0_auth.sql` and `schema.sql`, name it "read - daily_prices", and drop both older names so it still runs twice. Theses and memos stay owner only. Note the change in `docs/design/M0-1.md` §4 and §5.
2. `backend/main.py`: `CORS_ORIGINS=` left empty, as in `.env.example`, must mean `http://localhost:3000`. Today it allows no site at all.
3. `test_m0_routes.py`: the test for `*` passes with the filter removed. Set the variable to `*,http://a.test` and check the result.

Run `python -m pytest backend`. Answer under 80 words with the real output.
