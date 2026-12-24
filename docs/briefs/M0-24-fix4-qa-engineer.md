# M0-24 round 4: tests for the new sign-in page with passkeys

The frontend engineer is building the page now from `docs/briefs/M0-16-frontend-engineer.md` (`git show v2:docs/briefs/M0-16-frontend-engineer.md`). Work from that brief, not from the code. Change only `testing_scripts/`.

1. **Google and Apple are off by default.** Each test for them runs only when its flag (`NEXT_PUBLIC_GOOGLE_SIGN_IN`, `NEXT_PUBLIC_APPLE_SIGN_IN`) is 1, and skips with a clear reason otherwise. Add: with the flags off, neither button nor name appears anywhere on the page.
2. **Passkeys,** with Chrome's virtual authenticator (`driver.add_virtual_authenticator`):
   - after a correct email code, "Save a passkey" then sign out, then "Log in with a passkey" signs the same person in
   - "Not now" goes on to `next`, and saving a passkey also ends at `next`
   - a refresh on the save step leaves the person signed in and not stuck
   - "Log in with a passkey" with no saved passkey leaves the page usable, with the email form still working
   - no passkey button in the LinkedIn and X browsers
   Skip with a clear reason if passkeys are not switched on in Supabase. Remove any passkey the test saved. The test account is deleted as before.
3. `sign_in` must handle the new save step ("Not now").
4. **New look:** dark on first visit even when the system prefers light, the switch goes to light and survives a reload, and no hydration or console errors in either. Signed-out visitors can load the sign-in artwork. At 390 px nothing is wider than the screen, page content is not hidden under the bottom tabs, and keyboard focus is never hidden behind them.
5. An empty or malformed email shows a message and sends nothing.

Do not run browser tests: the page is not in the main folder yet. Never send a real email. Run `python -m pytest testing_scripts --collect-only -q`. Reply in 15 lines or fewer.
