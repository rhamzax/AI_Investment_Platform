# M1-23 task 4: inspect any date in a backtest

Hamza: "currently i dont even know how we are calculating stuff? i should be able to inspect the graph on each date." Build task 4 of `docs/design/M1-23.md`: the day panel, each stock's price chart with its trades, and how each headline number is worked out. `docs/design/inspect.html` shows the layout, but its text is wrong in two places: trades fill at the next open unless the schedule says otherwise, and costs are 0.05% each way.

The three routes exist now in `backend/routes/backtests.py`, with exact shapes in `backend/tests/fixtures/m1_23_{details,day,ticker}.json`. They answer 403 today. Hamza is being asked to open them to every signed-in user, so do not build anything that depends on an owner: show the panel when the route answers, and one plain line when it doesn't. A test with no saved record gets "Run this test again to see each day."

- Pick a day by dragging on the main chart, with Previous and Next day buttons, or by date. The panel shows the account value beside SPY, cash, what was held, what was bought or sold with the price before and after cost, and every rule with its real numbers and whether it was true.
- "How is this worked out?" for return, biggest fall, win rate and Sharpe: the formula in words with this test's real numbers.
- Every number comes from the route. Compute none in the browser.
- Loading a day must feel instant after the first: load the details once.

Phone first at 390 px, dark and light, keyboard usable, 44 px targets. Two small fixes as well: the chart's right-hand labels cover the lines on a phone, so give them room, and QQQ's line needs a stronger colour in dark mode.

Run `npm run lint && npm run build`. Answer under 120 words with the real output and what to check in the browser.
