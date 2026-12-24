# M0-5 fix round 1: review findings

Your work is on your branch. Fix these and nothing else. The look will be redesigned separately, so do not restyle.

1. app/reset-password/page.tsx: a second request within a minute returns 429 only for emails that have an account, so the page reveals who has one. Show the same "Check your email" screen for a 429.
2. components/Sidebar.tsx sign-out: the button stays on "Signing out…" after signing in again, because the Sidebar never unmounts. A failed sign-out is also ignored, so someone can walk away still signed in. Reset the button in every case. If signing out with the server fails, still clear this browser's session with `signOut({ scope: "local" })`. If that also fails, show an error with role="alert" and stay on the page. Check in node_modules/@supabase/auth-js what signOut clears when the network fails.
3. proxy.ts: a path such as /ticker/AAPL.png skips the login check. Skip only the real files in public/ and Next's own assets.
4. lib/api.ts: on a 401 use `signOut({ scope: "local" })`, so one backend error does not sign the user out on every device.
5. components/TickerSearchInput.tsx: show the server's message on a 403 instead of "No matches."

Run lint and build. Reply with the files changed, real output, and what you found in auth-js for item 2.
