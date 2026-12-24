# M1-20: overnight, same-day and more trading words

Hamza's idea was refused: "Buy Micron every day at the close and sell it at the open every day." He also wants common trading words to work in ideas: support, resistance, breakout, gap, volume spike, consolidation, day trade, take profit. Daily bars hold enough for all of these. Work in `backend/strategy/` and `backend/backtest/` with tests. Do not edit `docs/SPEC.md`, `verify/`, `backend/agents/` or any existing test.

## 1. Two more schedules
`schedule` is `daily_after_close`, `overnight` or `open_to_close`.

For both new ones:
- Decide after the close of day t, with data up to that close only, for the next trading day t+1. Reuse the ranking, sizing and slot rules, but every position is closed before the next buy, so a ticker held now can be chosen again.
- `entry` may be left out, meaning every day. `exit` must be left out, because the schedule is the exit. `daily_after_close` still needs both.
- 0.05% slippage on both sides of every trade, whole shares, cash never below zero.

`overnight`: on day t+1 first sell everything held at the open, then buy at that day's close. Value the account at the close, after buying. A position bought on the last day stays open.
`open_to_close`: on day t+1 buy at the open and sell at the same day's close. Nothing is held overnight.

Missing bar: a sell waits for that ticker's next bar, at its open. A buy is dropped, because that night or day is gone. Never guess a price. A held ticker whose sell is waiting cannot be bought again until it sells.
Stored sell reason: `next_open` or `same_close`.

## 2. More to compare
Optional keys on operands:
- `days_ago` (whole number, 0 to 250) on a field or indicator: its value that many bars earlier. None when there is not enough history, so the condition is false. `crosses_*` shifts both of its days.
- `of` on an indicator: `open`, `high`, `low`, `close` or `volume`. Default `close`.
- `times` (over 0, up to 100) on a field or indicator: multiplies the value, exactly (`Fraction(str(x))`).

These must be buildable, each with a test:
- Breakout above resistance: close > highest of high, period 20, days_ago 1
- Break below support: close < lowest of low, period 20, days_ago 1
- Gap up 2%: open > close with days_ago 1 and times 1.02
- Volume spike: volume > sma of volume, period 20, times 2
- Consolidation: highest(20) < lowest(20) times 1.05

New exit rule `take_profit_pct` (over 0, up to 1000): the close is at or above the buy price plus that percent. Exit only, like `stop_loss_pct`.

## 3. Words
`describe()` words everything new, and two different specs never read the same. For example "Buy SPY at the close every day and sell it at the next open." State "once a day, after the market closes" only where true. The words must say that decisions for the new schedules use prices up to the day before.

## 4. Costs
Add the warning code `daily_trading_costs` for the two new schedules. Also return the total slippage paid in dollars as a new result field, for every schedule: the difference from filling the same shares at the raw prices.

## Must stay the same
- Every existing test passes unedited, and every old spec gives the same result, words and stored JSON. New keys left at their default do not appear in the stored JSON.
- No look-ahead: a random test for each schedule that changes all bars after day t and checks every decision up to t and every fill up to t is unchanged. The test must fail if a decision uses the day it fills on.
- Lean covers none of this yet. If any code decides who is eligible for the Verified badge, exclude all of it. If none exists, say so.
- A one-ticker backtest over 10 years with a trade every day finishes in under 10 seconds. Report the time.

Work out by hand at least: 4 days of overnight, 4 days of open_to_close, and one missing bar in each.

Run `python -m pytest backend`. Answer under 200 words: the real output, the exact JSON keys, the new result field's name, and anything the Strategist or the pages must change.
