# M2-5: approved trading rules, and the open day-by-day view

Hamza approved these on 2026-12-24. `docs/SPEC.md` section 4 has the new text: read it.

1. **Latest-price fills.** While the US market is open, a market order a person places fills at once at the latest price with 0.05% slippage. Add `get_quote(ticker) -> (price, time)` to `PriceProvider`, kept for a few seconds. Know the market's holidays and early closes: today, 2026-12-24, closed at 13:00. A quote that is missing, from another day or more than 20 minutes old never fills an order: the order waits for the next open. Return the price's time to the screen.
2. **Limit orders** can also fill from the latest price when the account is read while the market is open.
3. **No 10% rule** on orders people place themselves. Cash is the only limit. Remove the check and its tests, and list them. This is approved for these orders only: strategy orders keep the rule.
4. **`GET /market/stocks/{ticker}`** shows the latest price and its time while the market is open. Add `range=1D` to the chart.
5. **Day-by-day routes** (`/details`, `/days`, `/tickers`) open to every signed-in user, for their own tests only. Another user's test still gives 404. Change the 403 tests to say this.
6. The splits and dividends gap stays for M2-4.

Every fill rule needs a test with a fixed clock. Update `docs/design/M2-1.md`. Run `python -m pytest backend`. Answer under 150 words with the real output, and any shape the frontend must follow.
