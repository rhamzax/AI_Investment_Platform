# M0-16 The new look and the new sign-in, in the real app

Hamza approved the look in `docs/design/new-look/`. Read its README, `base.css`, `index.html` and `nav.js`, then build it. You are on your sign-in branch, with v2 merged in. Change only `ai_investment_platform/`.

**1. Theme**
- `app/globals.css`: keep every existing token name, and take the values from `base.css`. Dark is the default. Light applies only when `<html data-theme="light">`. Remove the `prefers-color-scheme` block. Add tokens only where a job has none (secondary button, secondary button hover, warning, text on warning, chart line). Set `color-scheme` in both modes.
- A small inline script in `<head>` sets `data-theme` from localStorage before first paint, so nothing flashes. No other script runs before React. No hydration warning.
- Font: Schibsted Grotesk through `next/font/google`, in place of Geist. Keep a mono font only if something still uses it.
- `--accent` is now cobalt: check each place that uses `accent`, `ink` or `page` as a button colour. The main button is cobalt with white text, the second a darker cobalt. Never use the accent for a gain or loss.

**2. App shell**
- Replace the sidebar with the mock-up's top bar on desktop, and logo plus bottom tabs on phones. Link only to pages that exist: Holdings and Explore. Keep sign-out exactly as it works now, with a "Light mode"/"Dark mode" button beside it, reachable on a phone.
- Page content must never sit under the bottom tabs, and keyboard focus must never hide behind them. Add a "Skip to content" link.
- Do not add Home, New test or Tests yet. They need the backend. No fake pages.

**3. Sign-in page**
- Match `index.html`: artwork on the left on desktop, on top on a phone. Copy the four `assay-*.webp` files into `public/` and serve only the one that is needed. `proxy.ts` sends signed-out visitors to /login for every path its matcher does not skip, so check that a signed-out visitor can load the artwork, and skip those exact files only.
- "Log in with a passkey" calls `supabase.auth.signInWithPasskey()`. Read its types in `node_modules/@supabase/auth-js` first. Then go to `safeNext(next)`. Cancelling is not an error: say nothing alarming. Fixed messages only.
- "Email me a code" keeps the current code flow and all its protections.
- Supabase can only save a passkey for someone already signed in. So after a correct email code, show one step: "Log in faster next time", with "Save a passkey" (`registerPasskey()`) and "Not now". Both end at `next`. If saving fails, say so and let them carry on. They are already signed in, so nothing here may trap them or sign them out. `proxy.ts` sends signed-in users away from /login, so make sure a refresh cannot remove this step while the person is using it.
- Hide passkeys where they cannot work: no `window.PublicKeyCredential`, or `isInAppBrowser`.
- Google shows only when `NEXT_PUBLIC_GOOGLE_SIGN_IN=1`, as Apple does with its own flag. Both are off by default. Add both names to the env example if there is one. The in-app message must not mention Google or Apple while they are off.
- There is one flow for new and returning people. Use "New here? Enter your email and we'll set up your account." instead of a link to a page that does not exist.
- An empty or malformed email shows a message beside the field and sends nothing.

Do not touch `lib/authPaths.ts`: it has just passed a security review. Keep the existing pages working. They only take on the new colours and font.

Run lint and build. Reply in 15 lines or fewer: what changed, real output, and what is unproven. You cannot see the page, so say what I should look at.
