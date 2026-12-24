# Review M0-5: login pages

Branch frontend-engineer/M0-5 is checked out in your worktree. Run `git log v2..HEAD` and `git diff v2...HEAD`. Brief: docs/briefs/M0-5-frontend-engineer.md on v2 (`git show v2:docs/briefs/M0-5-frontend-engineer.md`). Design: docs/design/M0-1.md section 1.

This is login code, so look hardest at:
- proxy.ts: can a signed-out visitor see any page or data? Do the matcher's file-extension exceptions let a real page through, such as /ticker/X.png? Are refreshed cookies lost on any path?
- lib/authPaths.ts safeNext and app/auth/confirm/route.ts: open redirects, a wrong `type`, a link used twice
- Account enumeration through sign-up, login (including the "confirm your email" message) and reset
- lib/api.ts: a missing or expired session, 401 loops, where the token is sent
- Sign-out failing silently, for example with no network, and leaving the session in place
- Realtime channels: do they still work and use the user's token?
- TickerSearchInput: old results shown after a newer search

The orchestrator ran lint (0 errors, 1 old warning), the build and a type check: all pass. You cannot reach Supabase. The backend does not check tokens and the table policies are still open: those are M0-3 and M0-4, not faults here.

Reply with blocking and minor issues, each with file, line and a concrete way it goes wrong.
