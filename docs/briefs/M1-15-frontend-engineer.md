# M1-15: show positions that were never sold

The backend will add positions still open at the end of a test to `trades`, with `exit_date` null and `reason` an empty string. `return` is up to the last day's close.

1. `TradeRow`: `exit_date` may be null.
2. `TradeList`: list open positions first under "Still held when the test ended", with the buy date and the return so far. Sold ones go under "Sold". Leave out a heading with nothing under it.
3. The numbers table: "Trades" becomes "Trades closed", here and on Compare, because it counts sold positions only.
4. "The test made no trades" shows only when the list is empty and there is no warning about open positions. Results saved before this change have the warning but no rows: for those say "Nothing was sold. The positions were still held when the test ended."

Run `npm run lint` and the build. Answer under 80 words with the real output.
