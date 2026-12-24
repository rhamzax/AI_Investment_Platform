# M2-1: practice brokerage, screens

Hamza wants Explore, the stock page, and buying and selling to work like Wealthsimple's. Build them from `docs/design/M2-1.md`, using its routes and shapes exactly. The backend is being built now, so type the responses and check with lint and build. No made-up data anywhere, not even as a placeholder: use loading, empty and error states.

Copy the layout and flow, not its name, logo, artwork or wording. Keep our colour tokens, icon set, font and page scale (match Holdings: no huge headings or buttons). Phone first at 390 px, 44 px touch targets, dark and light.

1. **Explore** (`/explore`, replacing the ranked list): search box at the top with results as you type (keyboard and screen reader usable), biggest movers up and down, then the groups. Each row: round ticker badge, name and ticker, small line, price and day change. Every row opens the stock page. Put the old confidence list nowhere: it was owner research.
2. **Stock page** (`/ticker/[ticker]`): name and ticker, large price, change in colour with a + or − sign, drag-to-read line chart with 1W 1M 3M 1Y 5Y under it, "Your position" when they own it, key numbers, about. Desktop: order box stays in a right-hand column. Phone: Buy and Sell stay above the tab bar and open the order as a sheet. "As of <date> close" sits beside the price. Keep the research memo view at the bottom only if it is already restricted; otherwise leave it off and say so.
3. **Order:** Buy or Sell, Market or Limit, in dollars or shares, available cash or shares, "Sell all", estimated cost → Review → Place order → confirmation that says what happened ("Waiting: fills at the next market open"). One `client_id` per order, reused when retrying. Show the server's `detail` beside the field.
4. **Portfolio** (`/portfolio`, new): total value, day change, return beside SPY over the same dates with equal weight, value chart, cash, holdings, waiting orders with Cancel, past orders. A new account shows $50,000 and a link to Explore.
5. **Navigation:** Home, Portfolio, Explore, Strategies, Account as the phone tabs, with New test reachable from Home and Strategies. On desktop, Portfolio and Explore join the main group. Holdings stays under Research.

Say "practice money" once on Portfolio and once on the review step, plus the usual disclaimer. Not everywhere. Reuse the drag code in `BacktestChart.tsx` rather than writing a second one. Read the bundled Next.js docs first.

Run `npm run lint && npm run build`. Answer under 150 words: files, real output, what you want checked in the browser.
