# Review M1-14 to M1-16

You are on the commit to review. Review only what changed since 6247722 (`git diff 6247722 HEAD`), without `docs/`.

Look hardest at:
1. Money and limits: `_settle`, `reserve_cents` and `_refused` in the Strategist. Can spending pass the daily limit unseen, or one user or an outage lock everyone out?
2. `market/cached.py`: two downloads mixed in one test, two requests refreshing the same ticker at once, a wrong or short history used without saying so.
3. Open positions: the return, and that closed-trade numbers did not change.
4. `/new?edit=<id>` and `RetryIdea`: another user's idea shown, or a double send.
5. `sentences`, `sellReason`, `changeList`: text shown that differs in meaning from what is stored.
6. Tests that pass with the change removed.

Answer under 250 words, blocking findings first, each with file, line and how it goes wrong.
