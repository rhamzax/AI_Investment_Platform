# Review M1-1: strategy rules, indicators and signals

Branch quant-engineer/M1-1 is checked out: `git show HEAD`. The brief is `docs/briefs/M1-1-quant-engineer.md`, the rules are SPEC sections 5 and 6, and the Lean model is `verify/Agentum/Strategy.lean`.

93 backend tests pass. Exact fractions take 0.2 s for rsi(14) over 10 years of real SPY prices. Already being changed in M1-2, so skip: the second `Bar` type, and `exit_signals` recomputing indicators for each trade.

Look hard at: anything that lets day t see a later day, the formulas for ema and rsi, the crossing rules against Lean, anything a hostile or confused LLM could get through the schema (huge input, odd types, unicode, error text that echoes input), limits the spec sets that are missing, and choices the author made where the spec is silent that Hamza should decide. Report blocking or minor problems only, each with an input that shows it, or "no blocking issues". 15 lines or fewer.
