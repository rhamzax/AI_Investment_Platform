# M0 UX review

Reviewed: 10 screenshots (holdings, explore, ticker, login, signup; desktop and phone). Spec 3.1, 3.2, 3.4.

## 1. Verdict
The dark palette, type and rounded cards are a decent base, and the sign-in and sign-up cards are clean. The app is a different product from the spec: it is a stock-research notebook built around a hand-typed portfolio, it has no mobile layout, and nothing on any screen lets you describe a strategy.

## 2. Ten changes, most important first

| # | Screen / element | What is wrong | Do instead | Size |
|---|---|---|---|---|
| 1 | **Phone, every signed-in screen.** The sidebar takes about half the width and the content is cut off on the right. Stat tiles collapse to slivers, the Explore rows are unreadable, and the Add Position button is off-screen. | The app is unusable on a phone. Robinhood and Wealthsimple are phone-first. | Under about 768px, replace the sidebar with a bottom tab bar (3–4 items). Content is full width with 16px padding. Check each screen at 390px wide. | Medium |
| 2 | **Holdings, whole page.** It opens on "Holdings" with a hand-typed portfolio. | The user's real job is to describe and test a strategy. Hand-typed positions suggest real money and give a different message from "pretend money". | Replace it with the home screen in section 4. Move holdings to the owner-only area or remove them. | Large |
| 3 | **Holdings, position rows.** The gain figure is absurd, from a bad cost entry, with no sanity check. | A huge green gain looks like a bug and undermines trust in every other number. | Validate the cost entry in Add Position. If strategies replace holdings, this goes away. | Small |
| 4 | **Holdings, top-right.** "Refresh Prices" and "+ Add Position" are small outline pills. "Prices as of" sits under them. | Nothing says what the main action is. The date wraps under the buttons. | One filled primary button per screen. Put the as-of date in muted text beside the page title. | Small |
| 5 | **Holdings, portfolio chart.** Large chart with no hover value, no 1D/1W/1M/All range switch, and axis labels with only the start and end dates. | It looks static. People expect to scrub the line and see the value and date. The same chart will be needed for results against SPY. | Add a hover readout and a range switch. Make it a shared component that takes two lines. | Medium |
| 6 | **Explore and Ticker.** Bull, Bear and Judge verdicts ("Bearish 75%") are shown as a public ranking. Every row looks alike, and most say 50% neutral. | Spec 3.3 says the verdicts are owner-only because they look like buy or sell advice. Identical "Neutral 50%" rows carry no information. | Hide Explore and Ticker from normal users. Behind an owner flag, sort by something useful. | Small |
| 7 | **Ticker page.** The text is in a wall of 15-line paragraphs, with a duplicated summary above two columns. On a phone the text is squeezed into a one-word-wide column. | Nobody reads this. The Regenerate button sits next to the verdict. | Collapse each case to 3 bullets with "Show more". Stack the columns on a phone. Move Regenerate into a menu. | Medium |
| 8 | **Sidebar.** The footer text "Bull vs. Bear research" is the old product name and the dev badge overlaps it. The navigation has 2 items that don't match the spec screens. | It tells new users this is a different product. | Navigation becomes Home, New strategy, My strategies, Account (spec 3.2). Remove the footer text. | Small |
| 9 | **Login and signup.** Empty inputs have no placeholder, no visible focus state and no show-password. The card floats in a large empty screen with no product message. The sign-up text is the only mention of what the app does. | It works but feels like a template. Wealthsimple sells the idea before the form. | Add a landing page (spec 3.2) with one headline, one example result, and the form beside it. Add a focus ring, show-password, and inline errors. | Medium |
| 10 | **Stat tiles (Holdings).** "Theses generated" and "Total cost basis" are internal and jargon. Cards are all the same size and weight. | Tiles make everything equally important. | One large number, with a small change figure beneath. Use plain words such as "Pretend money" and "Beat SPY by". | Small |

## 3. What to remove
- Hand-typed holdings: Add Position, Refresh Prices and cost basis. If Hamza still wants them, make them owner-only.
- The "Theses generated" and "Positions" tiles.
- Letter avatars on rows. They add noise and show the first two letters twice for similar tickers.
- The "Bull vs. Bear" tagline and footer.
- The Explore ranking for normal users.

## 4. What home should be once strategies exist
A signed-in user lands on **Home**:
1. A large idea box at the top: "Describe a trading idea" with 3 clickable examples. This is the main action.
2. Under it, **Your strategies** as cards: name, a small line chart against SPY, return and the state (Draft, Verified, Paper trading, Paused). Tap a card to open its results.
3. If paper trading, show one summary line at the top: total pretend value today and change since start, with "Pretend money" always visible.
4. Empty state (no strategies): only the idea box and examples, with a one-line explanation of verification. No empty charts.
5. Loading shows card skeletons. Errors say what failed and offer Retry.

## 5. Order, and what can wait
1. Phone layout and bottom tab bar (#1, #8). This unblocks all later screens.
2. Hide Explore, Ticker and the verdicts from normal users (#6). This is also a spec-compliance fix.
3. Make the chart component shared (#5).
4. Home with idea box and empty state (#2, section 4), as part of M1 New strategy.
5. Small clean-ups (#3, #4, #10, #7), only on screens that survive.

**Can wait until M1:** the landing page (#9) beyond a focus ring and show-password, the chart range switch, and ticker page tidy-ups, if the page is owner-only.

## Questions for Hamza
1. Do you want holdings and ticker research kept as an owner-only area, or deleted?
2. Is a dark theme the final choice? Robinhood and Wealthsimple both ship light and dark.
3. Is phone a launch requirement for M1, or is a desktop-only first release acceptable?
