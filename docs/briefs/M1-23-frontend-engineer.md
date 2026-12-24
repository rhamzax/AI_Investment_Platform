# M1-23, part 1: drag along the backtest chart

Hamza: "I should be able to inspect the graph on each date." This part uses only what is already saved, which is one point a week plus the trades. Day-by-day detail comes later, so write it so more points just work.

`components/BacktestChart.tsx`, used on the result page and the strategy page:
1. Hover, drag or arrow keys pick the nearest saved point. A vertical line and a dot on each curve mark it. Home and End go to the first and last point. Leaving the chart or pressing Escape goes back to the end.
2. Above the chart, with SPY just as prominent as the strategy: the date, the strategy value and its return since the start, the SPY value and its return, and the gap in points. With nothing picked it shows the last date. The space never changes size, so nothing jumps.
3. Mark buys and sells on the strategy line from `trades`, different by shape as well as colour. When there are more than 60, leave the marks out and show only those of the picked week. Under the chart, list what was bought or sold in the picked week with the sell reason, and "No trades this week" otherwise. Say "Week ending" where a point covers a week.
4. Phone first: at 390 px a sideways drag moves the marker and an up or down drag still scrolls the page (`touch-action: pan-y`). Works with a mouse, touch and keyboard. A screen reader gets the picked date and both values through a slider role with `aria-valuetext`.
5. No chart library, no new colours, same size as today. Keep the shaded held-out part and say "held-out dates" when the picked point is inside it.
6. On the failed page in `app/new/page.tsx`, when the error contains "describing it more simply", show instead "We couldn't turn that into rules we can test. Try again, or say exactly when to buy and when to sell." Replace the "Try" tips with: "Say when to buy, with a number", "Say when to sell: a gain, a loss or a number of days", "Name the stock".

Run lint and the build. Answer under 100 words with the real output and what you could not check.
