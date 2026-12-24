# M1-21: trading words on the New test page, and an honest "can't test yet" page

The quant engineer is adding overnight and same-day trading, breakouts, gaps, volume spikes and take profit (`docs/briefs/M1-20-quant-engineer.md`, sections 1 to 3). Your change is merged after theirs, so write as if those work. Work only in `ai_investment_platform/`. Keep the Holdings and Explore scale: small headings, normal buttons.

## 1. An idea we can't test
The backend stores these as `failed` with an error that starts "We can't test that yet: ". Today that shows "We couldn't build this one" with tips that are wrong for a clear idea ("describe it more simply").
- Treat that prefix as its own case, using the existing `run.unsupported` page in `app/new/page.tsx`. Show the reason without the prefix, starting with a capital.
- Show the user's idea, then "Edit my idea", then the "What you can use" list beside or below it. No advice to simplify.
- The `failed` page stays for real failures.

## 2. What you can use (`NextSteps`)
Group common trading words so people know what they can type. Write your own short plain-English meaning for each, one line. Do not copy definitions from anywhere.
- Trends: uptrend, moving average, EMA, momentum
- Levels: support, resistance, breakout, consolidation
- Signals: RSI, oversold, gap up or down, volume spike
- Timing: overnight (buy at the close, sell at the next open), day trade (buy at the open, sell at the close), swing trade
- Exits: stop loss, take profit, a set number of days
Not yet: minute-by-minute trading and scalping; pre-market and after-hours prices; shorting, leverage, options and futures; company reports, P/E and news; weekly or monthly schedules.
State that gaps are seen at the close and bought at the next open.
Phone first: at 390 px the idea box and the button stay on the first screen, and the list may be collapsed under "What you can use". Touch targets are at least 44 px.
Replace one of the three examples in `IdeaForm` with an overnight one, using SPY.

## 3. Sell reasons (`lib/rulesText.ts`)
`next_open` is "Sold at the next open", `same_close` is "Sold at the close", `take_profit_pct 10` is "Take profit hit at 10%". Unknown text still shows as stored. Compared values can now also look like `highest(20) of high, 1 day ago, times 1.02`; do not parse those, they show as stored.

Run `npm run lint`, `npx tsc --noEmit` and `npm run build`. Answer under 120 words with the real output and anything you could not check.
