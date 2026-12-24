# M1-24: SOXL strategies from a posted method

Hamza saw a method called "Core Position Trading", posted by @EBvek1, and wants strategies for SOXL based on it. Real SOXL and SPY daily bars are in `.company/prices.json` in your worktree: `{ticker: [[date, open, high, low, close, volume], ...]}`, adjusted for splits and dividends. Never commit that file or copy prices into the report. Do not change `backend/`.

## Part 1: the posted method, exactly
Write `testing_scripts/research/core_position.py`. The rules:
- Inputs: B (dollar value the shares should have), M = 0.5, starting cash reserve (OCR) = B. Start by buying B / price shares. N = shares held. E = B / N.
- Each morning, from data up to the day before: 14-day ATR in dollars, ATR% = ATR / price, H = min(1, OCR / B).
- Buy limit = E - 2 x ATR. Sell limit = E + 0.5 x ATR. T = B x ATR% x M.
- Buy budget = T x min(1, H / 0.35), never above the cash. Buy shares = floor(budget / buy limit). Sell shares = floor(T / sell limit), never above the shares held, and always keep at least 1.
- Both are day orders. A price that opens past the limit fills at the open.
- Income taken from a sale = proceeds x 50% x H, using H before the sale, and 0 when H is below 50%. The rest goes back to the reserve. B never changes.

First prove the code matches the author's own numbers, with B = $10,000, 200 shares, $10,000 cash, and ATR fixed at $4 (8%):
- Fills: buy 9 at 42.00, sell 8 at 49.85, buy 9 at 41.75, sell 8 at 49.62, sell 7 at 51.50. This ends with 195 shares, OCR $9,848.85, income $553.66, E $51.28.
- 30 buys in a row take the price from $50 to $15.12. The account ends at $9,469, $773 of cash is left, buys shrink from $378 to $91, and H drops below 50% at buy 14 and below 35% at buy 17.
If a number does not match, say which one and why. Do not adjust the code to hide it.

Then run it on real SOXL, $20,000 split half and half:
- Daily bars do not show whether the high or the low came first. When both orders could fill on one day, run it both ways and report both.
- 0.05% slippage as the app uses, and also none. Whole shares, no guessed prices.
- Total value = shares + reserve + income taken. Show the income separately too.

## Part 2: strategies the app can test today
Before looking at any result, write down 6 SOXL strategies in the StrategySpec language that follow the method's idea: buy real dips, sell on small bounces, and limit the damage in a long slide. Vary the idea, not only the numbers. Include at least one with a stop or a trend filter and one overnight. ATR, limit orders and buying in steps do not exist in the language, so say what each one leaves out. Run them with `run_backtest` in the same script. For each, give the plain-English sentence a user would type into the app.

## Report: `docs/research/soxl.md`, under 100 lines, plain English
- Same dates and same 70/30 split as the app: the last 10 years to 2026-12-24.
- One table with every strategy, none left out: return on both periods, SPY for the same dates beside each one, SOXL bought and held, biggest fall, trades, and total trading costs. For Part 1 also the income taken.
- How each did in the 2022 fall.
- State the limits: SOXL is 3x leveraged and rose a lot in this period, it was picked with hindsight, and testing 7 strategies makes a lucky winner more likely. No claim that any will make money, and no "best strategy to use". Credit the method to @EBvek1.
- What the app would need so a user could test the posted method itself: the smallest addition to the language, and the hard parts. Do not build it.

Finish the script in under a minute. Answer under 150 words: whether the author's numbers matched, the table's main lines, and anything surprising.
