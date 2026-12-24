# Agentum v1: every page

Mock-ups: `docs/design/mockups/more-pages.html` (this brief) and product-designer's file (Home, stock page, new strategy, results, paper trading, landing, sign-in). Addresses are proposals for the frontend engineer.

| Page | Address | Who sees it | One main action | Milestone |
|---|---|---|---|---|
| Landing | `/` signed out | Everyone | Sign up | M1 (M4 for preview images) |
| Sign up, sign in, reset, new password | `/signup` `/login` `/reset-password` `/update-password` | Signed out | Create account / Sign in | M0 (built) |
| Email confirm | `/auth/confirm` | Link from email | None (redirects) | M0 (built) |
| Home | `/` signed in | Signed in | Describe an idea | M1 |
| New strategy (with Strategist working, questions, failure, idea not supported) | `/new` | Signed in | Run backtest | M1, feature request M4 |
| My strategies | `/strategies` | Owner of the rows | Open a strategy | M1 |
| One strategy (rules, versions, edit) | `/strategies/[id]` | Owner of the row | Run backtest, or Start paper trading | M1 |
| Results | `/strategies/[id]/v/[n]` | Owner of the row | Start paper trading | M1 |
| Compare | `/strategies/compare?a=&b=` | Owner of both | Open the one you prefer | M1, or M2 if time is short |
| Paper trading | `/paper/[id]` | Owner of the row | Pause | M2 |
| What Verified means | `/verified` | Everyone | Back to your results | M3 |
| Account (with usage and delete) | `/account` | Signed in | Download my data | M0 sign out, M4 the rest |
| Terms, Privacy | `/terms` `/privacy` | Everyone | None | M4 |
| Company view | `/company` | Hamza only | None | M4 |
| Research: Explore, ticker | `/explore` `/ticker/[t]` | Hamza only (spec 3.3) | Generate thesis | Exists, hide in M0 |
| Not found, error, offline, loading | any address | Everyone | Go home / Retry | M1 |

**Signed-out visitors** who open a private address go to `/login?next=…` and come back after sign-in. A strategy that is not yours shows **Not found**, not "Forbidden", so nobody learns that it exists.

## Pages in this brief that are not pages

- **4 Strategist working** and **5 Idea not supported** are states of New strategy, not addresses. A reload must bring the user back to the same state, so the run id goes in the address (`/new?run=…`).
- **6 Limits** is not a page. Usage goes in Account. "Limit reached" and the spend pause are banners on New strategy and on the paper trading start sheet.
- **8 Loss stop and waiting order** are states of product-designer's Paper trading page. They must match it before build.
- **10 Loading, offline, error, not found** are shared parts used by every page, plus `not-found.tsx` and `error.tsx`.
- **9 Delete account** is a step inside Account (`/account/delete`, so the browser Back button cancels it), not its own page in the menu.
- **3 Compare** could be merged into One strategy as a "Compare with…" view. I kept its own address because people will want to compare two different strategies, not only two versions.
- **7 What Verified means** could be a sheet that opens from the badge. Keep the page too: a link to it can go in posts.

## For Hamza to decide

1. The spec's states miss one: **Tested** (backtested but not verified). Until M3 that is every strategy. Show "Tested", or show nothing?
2. Loss stop: do held positions stay as they are, or get sold? On resume, does the 20% count again from today's value?
3. When do daily limits reset: midnight UTC, or the user's own midnight? The mock-up shows the user's local time for midnight UTC.
4. Does a Strategist try that fails 3 times use up one of the 10 daily ideas? The mock-up says no.
5. If the checks disagree, do we still show the numbers with a warning (as drawn), or hide them?
6. How long does an order wait for a missing price before it is cancelled? The spec doesn't say.
7. After a feature request: just a thank-you (as drawn), or an email if it ships?
8. Delete account: how long backups are kept. That goes in the privacy text, so check it with whoever gives the legal advice (spec 10.4).
