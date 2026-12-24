# M0-22 The pages nobody has drawn yet

Phone first: 390 px, then desktop. ONE self-contained HTML file that opens by double-clicking: no network requests, libraries, external fonts or images. Invented holdings and numbers only, labelled as sample data. "Simulated results, not investment advice" next to every result. You have no browser, so read your HTML and scripts through once more before you finish. Read docs/SPEC.md sections 3.1 to 3.5, 4 and 6, docs/product/M0-ux-review.md and ai_investment_platform/app/globals.css first.

product-designer is drawing Home, stock page, new strategy, results, paper trading, landing and sign-in on another branch. Do not draw those. Use a neutral grey scheme with one accent, all through CSS variables named as in globals.css, because the colours are being chosen separately.

Write docs/design/mockups/more-pages.html, with a menu to jump between pages:
1. My strategies: list with small charts and states (Draft, Verified, Paper trading, Paused), sorting, and the empty state
2. One strategy: its rules in plain English, versions, what changed between versions, edit, and start paper trading
3. Compare two versions or strategies on a phone, without a sideways-scrolling table
4. The Strategist working: progress, at most 2 questions, then the result. Also failure after 3 tries
5. An idea the app cannot build yet: which part is missing, the closest version, and "ask for this feature" (spec 3.4)
6. Limits: usage left today, limit reached, and the daily spend pause (spec 3.5)
7. What Verified means, and a result that is not verified (spec 6)
8. A paper trading strategy paused by the 20% loss stop, and an order waiting for a missing price (spec 4)
9. Account: usage, download my data, delete my account with a safe confirm step, sign out
10. Loading, offline, error and page-not-found
11. Terms and privacy layout, with headings only: do not write legal text

First list, at the top of docs/design/PAGES.md, every page the app needs for v1 with its address, who can see it, its one main action and which milestone needs it. Say which pages in this brief are not needed or could be merged. Keep PAGES.md to a page.

Reply with the files, the page list in short, and what Hamza should decide.
