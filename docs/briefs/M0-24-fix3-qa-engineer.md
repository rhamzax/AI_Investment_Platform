# M0-24 fix round 3: the emailed link is gone

The security review found that opening /auth/confirm?token_hash=... could sign someone in to a stranger's account, so the app no longer accepts token_hash. Emails hold only the 6-digit code. This replaces what the last brief and design section 6 said about signing in through a link. Change only testing_scripts/.

1. signed_in now goes through the real code form: get `properties.email_otp` from `auth.admin.generate_link` (sends no email), open /login, enter the test address, press "Email me a code", type the code. That button would send a real email, so before the page loads, replace window.fetch with CDP Page.addScriptToEvaluateOnNewDocument so that only a POST to `/auth/v1/otp` gets an empty 200 JSON answer. Every other request, above all `/auth/v1/verify`, must reach Supabase. Fail the test if the stub was not used. Never print a code or token.
2. access_token may keep verifying the hash on its own separate client: that never touches the app.
3. Add a test: with a real, unused token_hash for the test user, /auth/confirm?token_hash=...&type=email ends on /login, shows the fixed message and creates no session.
4. Replace the "used or made-up link" test with a wrong code: the form shows its error and stays signed out.
5. Add: /login?error=__proto__ and ?error=constructor still show the form. A signed-in user opening /login with next pointing at /login, /auth/confirm or a nested /login lands on /. /?code=junk while signed out does not carry the code into next.
6. Add: after leaving through the Google button and pressing Back, the email button works. Skip with a clear reason if Google is not switched on.

Do not run the browser tests: the new sign-in is not in the main folder yet. Run `python -m pytest testing_scripts --collect-only -q`. Reply with what changed, real output and what is unproven.
