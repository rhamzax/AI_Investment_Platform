# M0-20 Design: sign in with Google and Apple, no passwords

Hamza wants Google and Apple sign-in in place of our own email and password accounts. Supabase Auth stays. Read docs/SPEC.md (3.1 and "Phone first" in 3.2), docs/design/M0-1.md, and the login code on branch frontend-engineer/M0-5 (`git show frontend-engineer/M0-5:<path>`): proxy.ts, lib/supabase/, lib/authPaths.ts, app/auth/confirm/route.ts, app/login/page.tsx.

Write docs/design/M0-20.md, at most a page and a half:
1. The flow with Supabase signInWithOAuth and PKCE: the callback route, where the user returns, errors, a cancelled sign-in, and which files on the M0-5 branch are kept, changed or deleted. Reuse `safeNext`.
2. In-app browsers. Most visitors tap a link inside LinkedIn or X. Google refuses OAuth in embedded web views (error disallowed_useragent). Say how to detect this, what the user sees, and a fallback that works there. Compare "open in Safari or Chrome" with a 6-digit code sent by email through Supabase. A code can be typed into the same browser, while a link opens in another one. Recommend one.
3. Apple: what it needs on the web (paid developer account, Services ID, domain and return URL, a client secret that expires and must be renewed), whether localhost works, and private relay email addresses. Say whether it should come now or later.
4. The same person using Google one day and Apple or email the next: how Supabase links identities, and when it must not.
5. The owner account: is_owner in app_metadata has to work for Hamza's Google account. Say how, and what happens if the owner has not signed in yet when the migration runs. The migration requires exactly one owner, but the Selenium account is also marked as owner: fix that conflict.
6. Automated tests cannot sign in through Google. Say how testing_scripts/ signs in without a password, for example an admin-generated link through /auth/confirm, and how the Google button itself is checked.
7. Exact dashboard steps for Hamza, Google first, for localhost now and a real domain later. Never ask him to paste a secret into the chat or the repo.
8. Email sending limits on Supabase's built-in sender, and what launch needs.

Mark anything from memory that should be checked. End with "Needs Hamza's approval", one line each, with your recommendation. Do not implement anything.

Reply with a short summary and the approval list.
