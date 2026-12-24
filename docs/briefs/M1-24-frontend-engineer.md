# M1-24 task 3: Core Position screens

Build task 3 of `docs/design/M1-24.md` against `backend/tests/fixtures/core_result.json`. The backend routes come after, so use the shapes in the design and say where the fixture differs.

- New test page: a way to pick "Core Position", a stock or fund, and the dollar amount.
- Result: the fund bought and held sits beside the strategy and SPY, all the same size, since this method can trail simply holding the fund. Reuse the new `Overview`, chart and `Comparison`, which read `spy.comparison`.
- Daily log of orders, reserve, income taken and balance price, and the next day's practice orders.
- Edit page: the method's numbers in plain sentences, in the style of `lib/ruleSentences.ts`.
- Plain words: "balance price", never "average cost". Say that the return counts income taken, and give the lowest cash reserve plainly: it can run close to zero.

Phone first at 390 px. Also fix two things on the stock page: the About text is cut off mid-word, so end it at a sentence with "Show more", and the "past 1M" line sits apart from the "today" line, so put them together.

Run `npm run lint && npm run build`. Answer under 120 words with the real output and what to check in the browser.
