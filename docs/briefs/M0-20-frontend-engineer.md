# M0-20 Build: sign in with Google and Apple, no passwords

Hamza has asked for this to be built now. Follow docs/design/M0-20.md sections 1, 2 and 4, with one change: build Apple too, ready to switch on. The final look comes later from the designers, so keep the styling simple with AuthCard and the current tokens. Phone first: 390 px, 44 px touch targets, 16 px inputs.

Change only ai_investment_platform/. Build:
1. /login is the one screen for sign-up and sign-in: "Continue with Google", "Continue with Apple", then email with a 6-digit code typed on the same screen. Show the Apple button only when NEXT_PUBLIC_APPLE_SIGN_IN is "1", because an unconfigured provider sends people to a raw error page. Never print or create .env files: name the variable in your answer.
2. /auth/confirm: add the `code` and `error` branches exactly as designed. Keep the token_hash branch. Never show text taken from the URL.
3. Inside LinkedIn's and X's own browsers: email code first, no Google button, and the "open in your browser" hint. Apple has the same limits unless its docs say otherwise.
4. Send signed-out visitors to /login?next=<where they were going> and take them back there after sign-in, through safeNext.
5. Delete /signup, /reset-password and /update-password. Old links to them must reach /login.
6. Code entry: autocomplete="one-time-code", inputmode="numeric", paste works, resend waits 60 seconds, clear messages for wrong or expired codes and too many attempts, and never reveal whether an email already has an account.
7. "Simulated trading only. No real money." on the page.

Use Google's and Apple's published wording and equal-size buttons. Draw the logos as inline SVG only if you are sure of the official shape: otherwise text only, and say so.

Check the behaviour you rely on in node_modules/@supabase/auth-js and @supabase/ssr, above all the PKCE cookie and which `type` values verifyOtp accepts for a magic link hash. The design marks those as unchecked.

Run lint and build. Reply with the files changed, real output, what you confirmed in the library source, what could not be tested, and exactly what Hamza must set in Google, Apple and Supabase.
