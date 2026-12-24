# M1-24: the Core Position method as a strategy in the app

Hamza wants to follow a posted method, "Core Position Trading" by @EBvek1, directly in Agentum: test it on SOXL or another fund, and later paper trade it. Follow `docs/design/M1-24.md` for the file layout, spec and function names. Real SOXL and SPY daily bars for your own checks are in `.company/prices.json` in your worktree: `{ticker: [[date, open, high, low, close, volume], ...]}`. Never commit that file.

## The rules
- Inputs: B (dollar value the shares should have), M = 0.5, starting cash reserve (OCR) = B. Start by buying B / price shares. N = shares held. E = B / N.
- Each morning, from data up to the day before: 14-day ATR in dollars, ATR% = ATR / price, H = min(1, OCR / B).
- Buy limit = E - 2 x ATR. Sell limit = E + 0.5 x ATR. T = B x ATR% x M.
- Buy budget = T x min(1, H / 0.35), never above the cash. Buy shares = floor(budget / buy limit). Sell shares = floor(T / sell limit), never above the shares held, and always keep at least 1.
- Both are day orders. A price that opens past the limit fills at the open.
- Income taken from a sale = proceeds x 50% x H, using H before the sale, and 0 when H is below 50%. The rest goes back to the reserve. B never changes.

## Tests that must pass
The code matches the author's own numbers, with B = $10,000, 200 shares, $10,000 cash, and ATR fixed at $4 (8%):
- Fills: buy 9 at 42.00, sell 8 at 49.85, buy 9 at 41.75, sell 8 at 49.62, sell 7 at 51.50. This ends with 195 shares, OCR $9,848.85, income $553.66, E $51.28.
- 30 buys in a row take the price from $50 to $15.12. The account ends at $9,469, $773 of cash is left, buys shrink from $378 to $91, and H drops below 50% at buy 14 and below 35% at buy 17.
If a number does not match, say which one and why. Do not adjust the code to hide it.

Also: no look-ahead (changing any bar from day t on never changes the orders for day t), cash never below zero, always at least 1 share kept, money adds up every day, and a gap past either limit fills at the open. `daily_after_close`, `overnight` and `open_to_close` results do not change.

## Real run, for the report
$20,000, half and half, last 10 years to 2026-12-24 with the same 70/30 split as the app. Give the return for both periods with SPY for the same dates beside it, SOXL bought and held, biggest fall, buys, sells, income taken, slippage paid, the lowest reserve, and the 2022 fall. Daily bars do not show whether the high or the low came first: when both orders could fill on one day, run it both ways and report both.

Run `python -m pytest backend`. Answer under 200 words with the real output, whether the author's numbers matched, and the real run.
