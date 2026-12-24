# M1-21: the Strategist understands common trading words

The rule language now has more in it. Read `backend/strategy/spec.py` and `docs/briefs/M1-20-quant-engineer.md`. The Strategist prompt offers none of it yet. `take_profit_pct` was renamed `gain_target_pct`.

Three failures from a real user:
- "Buy apple whenever it drops more than 5%" became a different rule that can never trigger, and a 5% stop loss was made up. It should be close < close with days_ago 1 and times 0.95.
- "Buy Micron everyday at close and sell it at the open everyday" was refused. It should be `overnight` with no entry and no exit.
- "Buying KORU anytime it drops 30% and selling it whenver we have a profit of 50%" failed three times with "Try describing it more simply", though it is simple. The exit is `gain_target_pct` 50. "Drops 30%" has no time span and 30% in one day is rare, so ask: in one day, below its highest close of the last month, or of the last year? The answers map to days_ago 1, highest 21 and highest 250, with times 0.7.

1. Rewrite `STRATEGIST_SYSTEM_PROMPT` in `agents/prompts.py` to teach: the schedules and when entry and exit are left out; `days_ago`, `of`, `times`; `gain_target_pct`; and how these words map to rules: drops or rises X% (in a day), breakout, support, resistance, gap, volume spike, consolidation, momentum, uptrend, day trade, overnight, swing trade. A gap is seen at the close and bought at the next open.
2. **No made-up rules.** When the idea does not say when to sell and the schedule does not decide it, ask one question, with examples such as a gain target, a stop loss or a number of days. After `<answers>` without a clear exit, build the closest thing the answer says. Never put a different rule in place of the one asked for: use "unsupported" and name what is missing.
3. Not supported: minute-by-minute prices, pre-market and after-hours, shorting, leverage, options, futures, company reports, P/E, news, weekly or monthly schedules.
4. The prompt must stay under 3,500 characters, because an existing test says so. It is 3,310 now, so shorten the old text. The model already knows what trading words mean: give only the mapping. Do not edit any existing test. If something does not fit, say exactly what you left out.
5. `_user_message` sends `current_spec` with null keys. Leave them out.
6. Tests with the fake LLM for the three ideas above, and that every JSON piece in the prompt is accepted by `parse_spec`.

7. When every try gave invalid rules, the user is told to describe it more simply, which is wrong for a clear idea. Say: "We couldn't turn that into rules we can test. Your idea was not used up. Try again, or say exactly when to buy and when to sell." Only say it was not used up if that is what the code does. If an existing test fixes the old text, leave the text and say so.

Another engineer is adding a check to `_judge`: leave that function alone. Run `python -m pytest backend`. Answer under 120 words: the real output, the prompt length, and what was left out.
