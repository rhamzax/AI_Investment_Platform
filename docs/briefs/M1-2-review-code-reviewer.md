# Review M1-2 (backtester) and the M1-1 and M1-6 fixes

A branch with all of it merged is checked out. 217 backend tests pass, including 13 worked out by hand by QA without seeing the code. Report blocking or minor problems only, each with an input that shows it, or "no blocking issues". 18 lines or fewer.

1. **`backend/backtest/`** against `git show v2:docs/design/M1-2.md`, SPEC sections 4 and 6, and `verify/Agentum/Account.lean`. Look hard at: any way a decision or an in-sample number could depend on a later price, cash or position limits being broken, 25 tickers at 10% each, waiting orders, sells and buys on one open, what happens around the split, drawdown and Sharpe edge cases, and results that differ between runs.
2. **`backend/strategy/spec.py`**: is the finding about huge specs closed, and does any real strategy now get refused?
3. **`backend/agents/strategist.py`, `prompts.py`, `strategy/describe.py`**: are your six findings closed? Does the plain-English text now match what the code does for every indicator?
