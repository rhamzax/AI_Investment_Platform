# M1-6 fix 1: review findings

You are on your M1-6 branch with your work committed. Another agent is fixing `strategy/spec.py`: do not touch it.

1. **Blocking: the plain-English rules mislead.** Indicators always use the closing price, but "the trading volume is above the 20-day average" hides that. Name the price every time: "the 20-day average closing price", and the same for ema, rsi, highest and lowest. `highest` and `lowest` include today, so say so.
2. **Prompt:** say that indicators use closing prices only, so "high volume" ideas that need an average of volume are unsupported. Say that `highest` and `lowest` include today, so "close above the highest" can never be true, and that a breakout is written with `high`, `low` or `crosses_above` only where that really expresses the idea. Otherwise answer unsupported.
3. **Tokens must never be lost.** If `before_call` refuses a retry, the caller must still learn the tokens already used. Count a call whose usage is missing as unknown, not as 0.
4. **Hard rule 9:** `questions` and `missing` are model text shown to users. Refuse, as a failed try, any that claim a strategy is verified, profitable, safe or recommended, or that hold a link. Keep it a short list, with tests.
5. **Retry message:** send back the parsed reply as JSON, or a fixed sentence when it could not be parsed. Never a Python repr.
6. **Names must match the backtester:** `InSample` takes `return_pct`, `max_drawdown_pct`, `trades`, `win_rate_pct` and `sharpe`. The last two can be None.

Run `python -m pytest backend`. Reply in 12 lines or fewer.
