# Review M1-3: one place for prices

Branch backend-engineer/M1-3 is checked out. Run `git show HEAD`. The brief is `docs/briefs/M1-3-backend-engineer.md`; SPEC sections 6 and 7 cover market data.

Already checked: 49 backend tests pass. Against the real yfinance 1.9.0, SPY returns bars, a made-up ticker gives UnknownTickerError, a weekend gives NoDataError, and no network gives ProviderUnavailableError.

Look hard at: wrong or stale prices reaching a backtest, today's unfinished bar, dates and time zones, adjusted prices and Decimal conversion, bad Yahoo data being hidden instead of refused (see how high and low are widened), thread safety of the cache, and internals leaking in errors. Report blocking or minor problems only, each with an input that shows it, or "no blocking issues". 15 lines or fewer.
