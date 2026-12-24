# M1-22 fix 2: never make up a sell rule

The prompt says to ask when the idea has no sell rule. The real model still built "sell after 5 days" for "Buy apple whenever it drops more than 5%" without asking. Make the code enforce it, in `backend/agents/strategist.py`.

For a new idea (not a change, no `<answers>` yet) with schedule `daily_after_close`, refuse the reply and tell the model to ask when the user's text has no words about selling. Words that count: sell, exit, close out, take profit, profit, gain, stop, loss, hold for, after N days or weeks, until, recover, swing, and similar. Match whole words, any case, with common forms such as "selling" and "sold". Also refuse when an exit rule uses a number for `stop_loss_pct`, `gain_target_pct` or `max_holding_days` that is not in the text as a figure or a word ("ten"), allowing a week as 5 days, a month as 21, and the default for "swing".
- The message to the model names the rule it made up and says to reply with kind "questions".
- If it still does not ask on the next try, return our own question instead of failing: "When should it sell?" with the examples "after a 10% gain", "after a 5% loss" and "after 20 days".
- After `<answers>`, no check: the user has had their say.
- A wrong refusal only costs one extra question, never a failed idea.

Tests with the fake LLM: the Apple idea, "Buying KORU anytime it drops 30% and selling it whenver we have a profit of 50%" (accepted), an overnight idea (accepted), "sell when it recovers" (accepted), "ten percent gain" (accepted), a made-up stop beside a real target (refused), and the fallback question. Do not edit existing tests. If one fails because its idea has no sell rule, stop and say which.
Run `python -m pytest backend`. Answer under 100 words with the real output.
