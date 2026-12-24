# M1-28: agents that keep improving a strategy

Hamza wants agents that take a strategy and try to improve it again and again. Design it in `docs/design/M1-28.md`. No code, no `docs/SPEC.md` change. Reuse `run_strategist(current_spec, in_sample)`, `parse_spec`, `problems`, `run_backtest`, `backtest/jobs`, and the reviewing team from `docs/design/M1-27.md`.

**The loop:** an agent reads the rules and results, proposes one change with a reason, code checks it, the backtester tests it, code decides whether it is kept, repeat. Agents never pick the winner.

**The main danger is overfitting:** try enough versions and one looks good by luck. The design must:
- Split the dates into three: a part agents see, a part code uses to compare versions, and the last 30%, which no agent sees and which is scored once, for the final version only. SPEC line 194 already hides that last part. Handle a strategy whose last 30% the user has already looked at, and a user who runs the loop again.
- Keep a change only when it helps across several separate stretches of time, not on one total. Say which measure is used, and count falls as well as returns.
- Prefer fewer rules, and test small changes to each number, so a fragile best value is refused.
- Show how many versions were tried, and "no improvement found" as a normal result.
- Then run the winner forward on practice money (M2-3) beside the original and SPY. Only that is new evidence.

**Limits:** stop after a fixed number of rounds, after several with no improvement, at a time limit, at a cost limit, or when the user presses Stop. Work out cost per round from the code. "Over and over" may later mean a nightly run: say what it needs. The user's own strategy never changes: improvements are new versions they accept or reject. Ideas aimed at one stock stay on that stock.

**Screen:** each round as a line with what changed, why, before and after, SPY for the same dates, and kept or rejected.

Finish with parallel tasks of at most a day, with owners and checks, and at most four decisions for Hamza with your recommendation. Under 220 lines. Answer in under 120 words.
