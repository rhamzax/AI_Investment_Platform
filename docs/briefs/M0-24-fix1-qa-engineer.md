# M0-24 fix round 1

Your work is on your branch, uncommitted. The orchestrator ran the 16 signed-out checks in test_pages.py: all pass.

test_sign_out_returns_to_login_and_back_asks_for_login fails for real, and the test is wrong. The app replaces the history entry on sign-in and sign-out, so after one page there is nothing to go back to: the browser goes to its blank start page. Nothing private is shown.

Fix it so it proves more, not less: after signing in, open /explore and then /, so there is app history. Sign out, then press Back until the browser leaves the app. At every step, no private page may be visible: only /login or the blank start page. Then opening / must reach /login.

Change only testing_scripts/. Run `python -m pytest testing_scripts --collect-only -q`. Reply with what changed and the real output.
