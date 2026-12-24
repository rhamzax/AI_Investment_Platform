# M2-5 (frontend): latest price, 1D chart and new order wording

Read `docs/design/M2-1.md` first: the backend now fills orders at the latest price while the market is open.

1. `lib/brokerTypes.ts`: `GET /market/stocks/{ticker}` also returns `price_time` (UTC, or null) and `market_open` (bool). `POST /paper/orders` returns `price_time` when it filled at once. `range=1D` returns `date` as a UTC time, one point a minute.
2. Stock page: with a `price_time`, say when the price is from, in the reader's own time zone ("As of 10:42 AM"), and that it can be delayed. Without one keep "As of <date> close". The line "Prices are the last closing prices, not live quotes." must be true in both cases.
3. Add 1D to the range control, first. It must fit at 390 px with 44 px targets. The readout while dragging shows a time for 1D and a date for the others. If 1D has no data, say so plainly and keep the other ranges working.
4. Order wording, in the form, review, done step and Portfolio: market open: "fills now at the latest price"; closed: "fills at the next market open". Use `market_open` from the route, never the browser's clock. "Estimated from" must name the price really used.
5. The 10% limit on orders people place themselves is gone. Remove any text about it for those orders. Do not touch strategy text.
6. The done step for an order that filled shows shares, price and time.

Rules: no sample data, existing colour tokens, no change to `backend/` or tests, leave changes uncommitted.
Accept: lint 0 errors, build passes, real output reported, and say what you could not check.
