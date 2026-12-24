# M0-15 Style guide and mock-ups

Hamza says the app looks bad. He wants it to feel like Robinhood or Wealthsimple, with our own main colours. He will judge the look from your mock-ups before anything is built.

Open every image in .company/screens/ in your worktree with the Read tool to see today's app. Read ai_investment_platform/app/globals.css, its components, and docs/SPEC.md sections 3.1, 3.2, 4 and 6.

Make:
1. docs/design/mockups/index.html: ONE self-contained page he can open by double-clicking. No network requests, no libraries, no external fonts or images. A small bar at the top switches between screens, between light and dark, and between desktop and phone width. Screens:
   - Home: account value, chart with 1D/1W/1M/3M/1Y/All, list of holdings with small trend lines
   - Stock page, with the bull, bear and judge research
   - New strategy: the idea box, example ideas, then the rules in plain English
   - Results: growth against SPY, key numbers, held-out period, warnings
   - Paper trading: value against SPY, positions, orders with the rule that caused each one, pause and stop
   - Login
   Charts respond to hover and touch, like the real apps: the big number follows the pointer.
2. In the same page, a switch between TWO colour directions that differ clearly, so he can pick. Neither may use Robinhood's green with black or Wealthsimple's cream-and-dark look as its identity. Agentum comes from argentum, silver: one direction should use that. Gain and loss colours must stay clear of the accent colour.
3. docs/design/STYLE.md, at most a page: colour tokens for light and dark using the names already in globals.css, type scale, spacing, corner radius, and when to use each component. Short enough for the frontend engineer to follow.

Use invented holdings and numbers and label them as sample data. The images show Hamza's real holdings: never copy his tickers, share counts or amounts into any file. Put "Simulated results, not investment advice" on results and paper trading.

Keep the button texts that testing_scripts/ look for, such as "Generate Thesis", "Refresh Prices" and "+ Add Position", or list the ones you want changed.

You have no browser. Check your HTML and scripts by reading them through once more. Reply with the files, the two directions in a sentence each, which you recommend, and what Hamza should decide.
