# M1-2 fix 1: limits on a strategy spec

You are on your M1-2 branch, with your backtester committed. Review of M1-1 found one blocking problem in `backend/strategy/spec.py`:
- The limit of 6 conditions is only checked after every condition is validated, so 100,000 conditions give 100,000 problems. Unknown keys are cut to 30 characters each, but not limited in number, so a long text of the user's choosing can be sent back.
- Cap the conditions in `all` and `any` before they are validated, and report at most 5 problems. Check every other list, dict and string in the spec for the same hole. Tests: 100,000 conditions, 5,000 unknown keys, a very long key, a huge universe. Each must fail fast with a short message.

Also: the timing tests must not fail on a slow CI machine. Keep a check that catches a real slowdown, such as counting how often each indicator is computed, and make the 25-ticker case small, so the backend tests finish in well under 20 seconds.

Run `python -m pytest backend`. Reply in 10 lines or fewer.
