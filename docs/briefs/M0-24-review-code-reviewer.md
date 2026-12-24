# Review M0-24: browser error checks

Branch qa-engineer/M0-24 is checked out. Run `git log v2..HEAD` and `git diff v2...HEAD`. Briefs: `git show v2:docs/briefs/M0-24-qa-engineer.md` and `M0-24-fix1-qa-engineer.md`.

These tests run against Hamza's real database. Check: can any test touch data it did not create? Do the allowed console errors hide real ones? Was any assertion loosened, above all in the sign-out test? Can a check pass without testing anything?

The 16 signed-out page checks passed for real. The signed-in ones run after merge. Reply with blocking and minor issues only.
