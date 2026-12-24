# M1-23: inspect a backtest day by day (mock-up)

Hamza: "I should be able to inspect the strategies a lot more, since currently I don't even know how we are calculating stuff. I should be able to inspect the graph on each date."

Make one self-contained HTML mock-up, `docs/design/inspect.html`, of the result page with this added. Copy how Robinhood and Wealthsimple let you drag along a chart. Use the app's own look: the colours in `ai_investment_platform/app/globals.css`, the Jost font, and the scale of the Holdings and Explore pages. Small headings, normal buttons. Read `components/ResultBody.tsx`, `BacktestChart.tsx` and `SpyPair.tsx` first.

Show, at 390 px and at 1440 px:
1. **Drag or hover the chart:** a line follows the pointer. The date, strategy value, SPY value and the gap show above the chart, with the strategy and SPY equally prominent. Arrow keys move one day. Buys and sells are marked on the line, and shapes tell them apart as well as colour.
2. **The chosen day:** what was held, the cash, what was bought or sold and at what price, and the reason with real numbers, such as "RSI(14) was 28.4, below 30". A quiet day says why nothing happened. Previous and next trade buttons.
3. **One stock's price** with the average or level the rule uses and the same markers.
4. **How this is worked out:** tapping any headline number opens the sum behind it in plain English with the real figures. For return: "$124,863 ÷ $100,000 − 1 = +24.9%".
5. The day panel for an overnight strategy: bought at the close, sold at the next open.

The chart must really respond to hover, drag and keys in the mock-up. Real tickers and plausible real prices only, and label the page as a mock-up. Do not use Hamza's holdings. Touch targets are at least 44 px, and dragging on a phone must not block scrolling the page. No images from elsewhere, no page titles over 24 px, no gradients.

Answer under 80 words: the file and the choices Hamza should make, if any.
