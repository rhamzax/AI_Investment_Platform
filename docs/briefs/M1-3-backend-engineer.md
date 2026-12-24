# M1-3 One place for prices: PriceProvider

Create `backend/market/` with tests in `backend/tests/`. Read `docs/SPEC.md` sections 6 and 7 (market data). Other agents are building `backend/strategy/` and the frontend right now: do not touch either, the database, the routes or existing price code.

- `PriceProvider`: a small Protocol with one method that returns daily bars (date, open, high, low, close, volume) for one ticker between two dates. Bars are immutable, in date order, without duplicates.
- `YFinanceProvider`: the only new code that may import yfinance. Say in one line whether prices are adjusted for splits and dividends, and make open, high, low and close consistent with each other. Never fill a missing day. An unknown ticker, no data, bad values and a network failure each raise a clear error of our own that names the ticker and nothing internal. Set a timeout. Leave out today's bar while the US market is open, since that day is not finished.
- `SampleProvider`: fixed, seeded, made-up prices for tests, with no network.
- `CachedProvider`: wraps any provider and keeps results in memory for the life of the process, with a size limit. The database cache comes later, so mark it with a `shortcut:` comment.
- Ticker pattern: the same safe shape everywhere: uppercase letters, digits, dot and dash, at most 10 characters.

Tests use fakes and make no network calls: order, duplicates, gaps left as gaps, bad values, each error, the unfinished day, and that the cache neither returns too few days nor mixes tickers.

Run `python -m pytest backend`. Reply in 15 lines or fewer: files, real output, choices, what is unproven.
