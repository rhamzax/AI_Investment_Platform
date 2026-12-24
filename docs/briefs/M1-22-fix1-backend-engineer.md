# M1-22 fix 1: a sell rule that can never happen

Tried with the real model: "Buy apple whenever it drops more than 5%", with the answer "Sell after a 10% gain or a 5% loss". It built `exit: {"all": [gain_target_pct 10, stop_loss_pct 5]}`. A position cannot be up 10% and down 5% at once, so it bought in 2018, never sold, and showed +296%, a number that says nothing about the idea.

1. `backend/strategy/possible.py`: an `all` exit with both `stop_loss_pct` and `gain_target_pct` can never be true. Say so and tell the model to use `any`. An `any` exit with both is fine. Test both, through `_judge` with the fake LLM too: the first reply is refused and the corrected one is accepted.
2. `agents/prompts.py`: say that exits use `any` unless the user clearly wants several things true at once. The prompt must stay under 3,500 characters, so shorten something else. Print `len(STRATEGIST_SYSTEM_PROMPT)` and report the real number.
3. The prompt no longer says what to do when no stock is named: use SPY. Add it back if it fits.
4. Add the missing test for the 422 in `create_version` when an edit makes a rule impossible.

Do not edit existing tests, `backend/backtest/` or `strategy/signals.py`: another engineer is there. Run `python -m pytest backend`. Answer under 80 words with the real output.
