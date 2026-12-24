# M0-12 Selenium tests for the login screens

Another role is building the screens now, on another branch. You will not see their code. Work from docs/SPEC.md sections 3.1 and 3.2, sections 1 and 7 of docs/design/M0-1.md, and this interface. Read all of testing_scripts/ first and follow its style.

Change only testing_scripts/.

Interface you can rely on:
- Pages: /login, /signup, /reset-password, /update-password. The Sidebar has a sign-out button and is hidden on those pages
- Signed-out visitors to any other page end up on /login. Signed-in visitors to /login or /signup are sent away
- Fields have labels. Find them by input type and autocomplete value (email, current-password, new-password), and submit buttons by type="submit" inside the form. Do not guess button wording. Match sign-out without regard to case, spaces or hyphens
- Errors use role="alert". Sign-up shows a message telling the user to check their email

Build:
1. conftest.py: a session fixture that creates a test account through the Supabase admin API with the secret key, with a random password, email_confirm true and app_metadata {"is_owner": true}, using selenium-owner@agentum.test. Update it if it already exists. Delete it at the end, even when tests fail. Never sign in on the shared `db` client: it would lose the secret key. A `signed_in` fixture signs the driver in through /login. hold_position sends the login token as a Bearer header, from a separate client built with NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY or SUPABASE_PUBLISHABLE_KEY.
2. Make the four existing tests use `signed_in`. Keep every assertion they have.
3. test_auth.py: signed-out visits to /, /explore and /ticker/AAPL reach /login; correct login reaches the holdings page; a wrong password shows an error and stays on /login; the error for an unknown email is the same as for a wrong password; sign-out returns to /login and going back to / still asks for login; a session survives a page reload; /auth/confirm with next=//example.com never leaves the site; submitting empty forms sends nothing; sign-out and login work at phone width (390 px).
4. Do not submit the sign-up or reset forms with a valid address. Supabase would send real email and has a low hourly limit. Test only that the pages open, are labelled and reject bad input.

SAFETY: these tests run against Hamza's real database. test_1.py calls remove_positions(db, "GOOGL"), which deletes every GOOGL holding, his included. There is no user_id column yet, so make the setup skip the test with a clear message if the ticker is already held, and delete only rows by the id the test itself created. Check the other tests and fixtures for the same problem and fix them the same way. Never touch other users' accounts.

You cannot run Selenium here: there are no keys or servers in your worktree. Run `python -m pytest testing_scripts --collect-only` to prove the files import and collect. The orchestrator will run them for real.

Reply with the tests added, real output, anything in the spec that was unclear, and what is not covered.
