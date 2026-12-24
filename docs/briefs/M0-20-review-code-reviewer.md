# Review M0-20: Google, Apple and email code sign-in

Branch frontend-engineer/M0-20 is checked out. Run `git log v2..HEAD` and `git diff v2...HEAD`. Design: docs/design/M0-20.md. Brief: `git show v2:docs/briefs/M0-20-frontend-engineer.md`.

This is login code. Look hardest at:
- app/auth/confirm/route.ts: can someone be signed in to an attacker's account by opening a link (login CSRF), with `code` or `token_hash`? Can a failed exchange send an already signed-in user somewhere as if it had worked? Open redirects through next
- proxy.ts: loops, next pointing at /login or /auth/confirm, and query strings holding tokens copied into next
- The email code: guessing codes, account enumeration, double sends, a code for one address used after changing the address
- The Google and Apple buttons staying disabled when someone presses Back from Google (back/forward cache)
- lib/inAppBrowser.ts: normal Safari, Chrome on iPhone and an installed home screen app must not be treated as in-app browsers
- The Android intent link: can `next` inject anything into it?

Lint, types and build pass. No sign-in has run yet, because Google is not set up. Reply with blocking and minor issues only, each with file, line and a concrete way it goes wrong.
