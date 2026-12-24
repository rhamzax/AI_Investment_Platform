# M1-4 Design: from an idea to a saved result

Write `docs/design/M1-4.md`, at most two pages, that a backend and a frontend engineer can build from without asking you. Read `docs/SPEC.md`, `docs/design/M0-1.md` (its access decisions are not approved yet: build on them and mark anything that would change), `docs/design/PAGES.md` and `docs/briefs/M1-1-quant-engineer.md`. Hamza's message for the app is testing first: describe an idea, test it, see what held up.

Cover:
1. **Tables:** `strategies`, `strategy_versions`, `backtests`, `usage`, `prices_daily`: columns, keys, indexes, and who can read each. Saved versions never change. What stops one user reading another's rows.
2. **Routes:** for each, the method, path, request, response, errors and limit. Starting a test, following its progress, reading a result, listing tests, changing one number in the rules (which makes a new version), and asking for a change in words.
3. **Running a test:** at most one at a time per user, 50 a day. What happens on a double click, a reload, a server restart mid-run and a crash. Pick the simplest thing that works on one server.
4. **The Strategist:** its input and output, the 3 tries, the user's text treated as untrusted, the 10 a day and $5 a day limits counted so that parallel requests cannot get past them, and how the held-out result is kept away from it.
5. **Build order:** split into tasks for one agent each. Show which can run at the same time because they touch different files.
6. **For Hamza to decide:** only what truly blocks building, each with your recommendation.

No code and no migrations. Change no other file. Reply with sections 5 and 6.
