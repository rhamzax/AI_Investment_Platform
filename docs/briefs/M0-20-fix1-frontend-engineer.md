# M0-20 fix round 1: sign-in review

Your work is committed on frontend-engineer/M0-20. Change only ai_investment_platform/. Fix all six:

1. app/auth/confirm/route.ts: delete the token_hash branch and its imports. A stranger can send someone a link holding their own token, and opening it signs that person in to the stranger's account. Mail scanners also use the link up before the person can. The email will hold only the 6-digit code. Requests with neither code nor error still go to /login?error=link. Correct the comment above GET and any page text that mentions an emailed link.
2. app/login/page.tsx: pressing Back from Google restores the page with oauthBusy still true, so every button is dead. Reset it on `pageshow` when `event.persisted` is true, and remove the listener on unmount.
3. In-app detection: an app added to the iPhone home screen is not an in-app browser. Treat it as normal when `navigator.standalone` is true or `(display-mode: standalone)` matches. Keep isInAppBrowser(ua) a pure function. The comment that calls a wrong match harmless is not true until we have our own email sender: correct it.
4. app/login/page.tsx: `?error=__proto__` and `?error=constructor` crash the page. Use Object.hasOwn.
5. proxy.ts and the login page: a `next` that points at an auth page or a removed page becomes "/". Put this in safeNext or beside it so every caller gets it, and handle query strings, `/login/` and encoded forms such as `/%6cogin`.
6. proxy.ts: leave code, token_hash, error, error_code and error_description out of the query copied into `next`. Keep the other parameters.

Run lint, build and tsc. For 4, 5 and 6 also run the real functions or the built app against the bad inputs and show the output. Reply with what changed for each number, real output, and what is unproven.
