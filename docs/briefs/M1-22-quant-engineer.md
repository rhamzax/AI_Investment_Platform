# M1-22: refuse rules that can never trigger

A user's idea became "close < lowest close of the last 2 days, including today", which can never be true. Nothing caught it.

1. New `backend/strategy/possible.py` with `problems(spec) -> list[str]`: short sentences that say which condition can never be true and how to fix it, such as "The buy condition 'close below lowest(2)' can never be true, because the lowest price includes today. Use days_ago 1." Empty when nothing is wrong. Only report what is certain from the way a bar is built (low <= open, close <= high) and from windows that include the same day, for every mix of `of`, `days_ago`, `times`, both ways round, and `crosses_*`. Also: rsi below 0 or above 100, and a field or indicator compared with itself. An `all` group is impossible when one condition is. An `any` group is a problem only when every condition is, but list a dead condition in an `any` exit too. Do not guess: "close > highest(high, 20) days_ago 1" is fine.
2. Do not put this in `parse_spec`: saved strategies must still load. Call it in `_judge` in `agents/strategist.py`, for kind "spec", so the model gets the sentences and tries again, and in `create_version` in `routes/strategies.py`, as a 422.
3. A random test: for specs it calls impossible, `entry_signals` is never True on thousands of random valid bars. Also test the exact case above and at least 6 valid rules that must not be reported.

Another engineer is editing `agents/prompts.py` and `_user_message` in `agents/strategist.py`: leave those alone. Do not edit existing tests.
Run `python -m pytest backend`. Answer under 100 words with the real output.
