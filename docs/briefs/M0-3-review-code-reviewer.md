# Review M0-3 and M0-4

You are on `backend-engineer/M0-3`. Review only its last commit: `backend/main.py`, `backend/db/migrations/001_m0_auth.sql`, `backend/db/schema.sql`, `backend/tests/test_m0_routes.py`, `backend/.env.example`. The rules are in `docs/design/M0-1.md` §2 to §6 and the brief `docs/briefs/M0-3-M0-4-backend-engineer.md`.

The migration will run on the live database, on existing rows. Look hardest at:
1. Anyone who can still read or change another user's row, signed out or signed in, through the API or straight through the public key.
2. The migration: losing or hiding the owner's existing rows, failing half way, running twice, and any function or default privilege left open.
3. What breaks in the frontend afterwards. Search `ai_investment_platform` for every direct read of the six tables, including realtime and signed-in users who are not the owner. A user who is not the owner must be able to use Holdings with prices: say plainly if they cannot.
4. Tests that would still pass with the check removed.

Answer under 250 words, blocking findings first, each with file, line and how it goes wrong.
