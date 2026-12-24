# M1-29: the paper's measurements (A1, A2, A3 in `docs/design/M1-27.md`)

Follow part A of that design. No AI, no network, no `StrategySpec` or `docs/SPEC.md` change.

1. **Indicators** in `strategy/indicators.py` only: MACD with signal and histogram, Bollinger, ATR, ADX, Supertrend, CCI, VWMA, VR, KDJ, z-score. Say in a comment which definition each uses where versions differ. Reuse one ATR with `backtest/core_position.py` if the definitions agree; if they don't, say so and leave that method alone.
2. **Sharpe** takes an optional daily risk-free series. Without it, every result stays the same.
3. **Baselines** in a new `backtest/baselines.py`: equal-weight buy and hold, MACD, KDJ with RSI, zero mean reversion, SMA. Same engine, tickers, dates, money, slippage and next-open fills as the strategy. New result field `baselines` with the design's columns. It must be optional, so a caller chooses when to pay for it.
4. **Test speed:** the backend tests take over a minute and one file causes most of it. Find the slowest tests with `--durations=15` and make them quicker by sharing expensive setup. Remove no test and weaken no assertion or limit.

Hand-worked tests for each indicator and one baseline, no look-ahead for each, and existing assertions unedited. Run `python -m pytest backend`. Answer under 150 words: the real output, test time before and after, and the time for 25 tickers with baselines.
