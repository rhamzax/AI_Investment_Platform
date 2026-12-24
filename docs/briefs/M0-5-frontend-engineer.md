# M0-5 Sign-up, sign-in, sign-out and password reset (includes M0-11)

Follow section 1 of docs/design/M0-1.md, and read docs/SPEC.md sections 3.1 and 3.2. First read the bundled Next.js guides in ai_investment_platform/node_modules/next/dist/docs/ on proxy, cookies and route handlers. The architect could not open them: if they disagree with the design, follow the docs and say so.

`@supabase/ssr` is already installed and in package.json. Do not add other packages. Change only files in ai_investment_platform/.

Build:
1. A browser and a server Supabase client. Delete lib/supabase.ts. Update every caller, including the Realtime channels and lib/queries.ts.
2. proxy.ts: refresh the session. Send signed-out visitors to /login, except on the auth pages and /auth/*.
3. /signup, /login, /reset-password, /update-password and /auth/confirm. After sign-up, say to check your email. Send people who are already signed in away from /login and /signup. On /auth/confirm, `next` must only accept a path on this site: reject `//host`, backslashes and full URLs.
4. A sign-out button in the Sidebar. Hide the Sidebar on the auth pages.
5. lib/api.ts `apiFetch`: adds the login token to every backend call and replaces every raw fetch to NEXT_PUBLIC_TRIGGER_API_URL. On 401, send the user to /login. On 403, show the server's message.
6. M0-11: `npm run lint` fails today with "setState synchronously within an effect" in components/TickerSearchInput.tsx. Fix it properly, not with a disable comment.

Rules:
- Use the colour tokens in app/globals.css. Support light and dark mode, phone width and keyboard use. Labels on every field, errors announced to screen readers.
- Password fields use the right autocomplete values. Buttons are disabled while sending.
- Sign-up and password reset must not reveal whether an email already has an account.
- Keep button texts and the page structure the Selenium tests in testing_scripts/ look for.
- The backend does not check tokens yet, so existing features must keep working once signed in.
- .env.local holds placeholders. You cannot reach Supabase, so say what you could not test.

Acceptance checks: lint and build pass with no errors, no raw fetch to the backend is left, no import of the old lib/supabase is left.

Reply with the files changed, real lint and build output, what you could not test, and what Hamza should click.
