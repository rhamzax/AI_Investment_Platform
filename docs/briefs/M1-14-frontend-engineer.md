# M1-14: fix the review findings and the screens seen with real data

Keep the sizes used on Holdings and Explore: 24 px page title, 14 px text, bordered cards, buttons as wide as their label. No new dependency.

From the code review:
1. `buildPortfolioSeries` and `PortfolioChart`: the line multiplies today's shares by past closes, so it is not the history of the account. Keep the line and say what it is: label it "Your current holdings over time". Start it on the first date every priced holding has a price, so a ticker joining late never looks like a gain. A ticker with no price at all is left out.
2. `app/holdings/page.tsx`: "Market value" must not use the cost for a ticker with no price. Leave it out and say how many holdings have no price. If none has a price, show "–".
3. `app/page.tsx`: when the tables are missing show `<NotSetUp />`, not "No strategies yet".
4. `fetchResult`: a `?test=` value that is wrong or belongs to another version gives not found, never another test's numbers.
5. `app/compare/page.tsx`: the dates above the table must match its rows (built-on dates, and held-out dates for that row), and B's dates show when they differ from A's. Load the strategies in parallel.
6. Remove the out-of-date comment at the top of `HoldingsPage`.

Seen with a real strategy:
7. The rules show as one long paragraph, because `rules_text` is one line. In `components/Rules.tsx` split it into sentences and show each on its own row in a list, never cutting a decimal number such as 0.5 or a ticker such as BRK.B. Show the text exactly as stored. `changeList` and `lineDiff` in `lib/strategyRows.ts` must split the same way, so "what changed" names the changed sentence only. Share one function.
8. Strategy page on desktop: "Edit rules" sits far below the rules. Put it right under them, and on phones keep the order result, rules, edit, what changed, versions.
9. The progress screen says "try 0 of 3". Show the try line only from the second try on.
10. Sell reasons read "rsi(14) > 55". Show them in words, such as "RSI(14) above 55", for every operator and for stop loss and holding days (see `backend/strategy/spec.py`). An unknown reason is shown as stored.
11. In the results, "Held-out period" repeats a number already in the table. Put the two returns side by side at the top (built on, held out), each with SPY under it, and drop the separate section. Keep the sentence that says held out is the fairer look.

Run `npx tsc --noEmit` and `npm run lint`. Check items 1, 7 and 10 with a small assert script you run but do not keep. Answer under 150 words, with the real output and anything you could not do.
