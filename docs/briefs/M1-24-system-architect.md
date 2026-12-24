# M1-24: the Core Position method in the app (design)

Hamza wants to follow a posted method, "Core Position Trading" by @EBvek1, directly in Agentum. The full rules are in `docs/briefs/M1-24-quant-engineer.md`. Today's StrategySpec cannot express it: it rebalances one position in small steps, with two limit orders a day, ATR, a cash reserve and income taken out.

Write `docs/design/M1-24.md`, under 110 lines. Design only. What a user should be able to do:
1. Type "Run Core Position Trading on SOXL with $10,000", or pick it from a short list on New test, and confirm the rules in plain English: ticker, B, M, and the buy and sell distances in ATR, using the author's numbers as defaults.
2. Test it on past prices like any strategy, with SPY for the same dates and the fund bought and held beside it, plus a ledger of every fill in the author's format: fill, value, shares, reserve, health, income, E and the next orders.
3. See the orders for the next trading day: buy how many at what limit, sell how many at what limit, and why. This is for a pretend account inside the app. There is never a broker connection.

Decide, with reasons:
- The smallest safe way into the StrategySpec: a second spec type with its own `kind` and fixed numeric settings, not a general language for limit orders. Give the exact JSON, limits for every number, and how `parse_spec`, `describe`, `possible`, saved versions and editing one number handle both kinds. Old specs must stay valid.
- The engine: where it lives, function names, and how it shares bars, slippage, results, warnings and the day-by-day record from `docs/design/M1-23.md`.
- Limit fills from daily bars: which order fills first when the day's range covers both. Pick the choice that is worse for the strategy, state how it is found, and what the user is told.
- Start money: the app tests with $100,000. Say how B and the reserve relate to it, and whether the return counts income taken out.
- SPEC rules it touches: the 0.05% cost, fills at the next open, 100% in one ticker, no borrowing. List the exact lines of `docs/SPEC.md` to change, without changing them.
- "Next day's orders" before paper trading (M2) exists: the smallest honest version. It must read as simulated, not as advice to trade.
- Never Verified, because Lean does not cover it.
- A prompt addition for the Strategist: the prompt is at its 3,500 character limit, so prefer matching the name in code or a picker.
Read the code before deciding. End with tasks that quant, backend and frontend can do at the same time, each with acceptance checks. The quant part is first and must stand alone.

Answer under 120 words: the main decisions and what Hamza must approve.
