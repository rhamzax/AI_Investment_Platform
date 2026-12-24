# M0-24 fix round 2, and tests for the new sign-in (M0-20)

Your work is committed on your branch. Change only testing_scripts/.

Part 1, review findings:
1. test_auth.py sign-out test: the first Back lands on /login through a redirect, the URL looks unchanged, and the loop stops after one press. Use Chrome's Page.getNavigationHistory: press Back until currentIndex is 0, fail if it does not go down, and check for private content at every step.
2. test_pages.py missing page, signed out: the app sends visitors to /login by design. Expect that. Test the not-found page itself when signed in.
3. Ask for the ticker fixture only in the ticker case, so an empty table does not skip every page.
4. Never put a real ticker in a failure message: use the path template.
5. The extension test cannot fail on a production build. Skip it there with a clear reason.
6. Take a screenshot when the console check fails too.

Part 2, the new sign-in. Passwords are gone. Work from docs/design/M0-20.md sections 1, 2 and 6 and this interface, not from the code:
- /login is the only sign-in page. Buttons: "Continue with Google"; "Continue with Apple" only when NEXT_PUBLIC_APPLE_SIGN_IN is 1; email field and "Email me a code"; then a code field with autocomplete="one-time-code"
- Signed-out visitors go to /login?next=<path>, and back to it after sign-in. /signup, /reset-password and /update-password go to /login
- /auth/confirm accepts code, token_hash with type, or error. Fixed messages only
a. test_user has no password. signed_in uses auth.admin.generate_link (sends no email) and opens /auth/confirm with its hashed token. If type=email is refused, use magiclink and say so. access_token uses a fresh link on a separate client, never `db`.
b. Remove the password, sign-up and reset tests. List each one you remove and what covers it now.
c. Add: next is honoured after sign-in, and a hostile next stays on the site; a cancelled and a failed return show fixed messages, and text in error_description never appears; a used or made-up link shows an error; LinkedIn and X user agents at 390 px show the email form and hint but no Google or Apple button; Apple hidden by default; the Google button leaves for accounts.google.com, skipped with a clear reason if Google is not switched on in Supabase.
d. Never submit a real address to "Email me a code": it sends real email.

Run `python -m pytest testing_scripts --collect-only -q`. Reply with what changed, the removed tests, real output and what is unproven.
