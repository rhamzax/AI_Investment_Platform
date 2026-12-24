# Review M0-16 (new look, passkey sign-in) and the M1-3 fixes

Branch frontend-engineer/M0-20 is checked out. Report blocking or minor problems only, each with how to reproduce it, or "no blocking issues". 20 lines or fewer.

**1. M0-16:** `git show HEAD`. The brief is `docs/briefs/M0-16-frontend-engineer.md` (`git show v2:docs/briefs/M0-16-frontend-engineer.md` if it is not there). tsc, lint, build and 3 unit tests pass, and the sign-in page has been looked at in a browser at 320, 390 and 1440 px.
Look hard at: `/login/passkey` (who can reach it, where `next` can send someone, a refresh, a failed save, whether anyone can get stuck or signed out), passkey sign-in errors, what `proxy.ts` now lets signed-out visitors load, the inline theme script, sign-out behaving as before, and keyboard and screen reader use of the new navigation.

**2. M1-3 fixes for your four findings:** `git show backend-engineer/M1-3`. 53 tests pass, and real prices for SPY, AAPL, KO and T since 2014 load without a refusal. Say whether each finding is closed and whether the fix adds a new problem.
