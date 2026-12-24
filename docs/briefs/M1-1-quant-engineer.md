# M1-1 Strategy rules: schema, indicators and signals

The first piece of the testing engine. Read `docs/SPEC.md` sections 5 and 6, and `verify/Agentum/` to see how the Lean model decides. Create `backend/strategy/` and tests in `backend/tests/`. No database, no routes, no LLM, no network, no simulator yet (that is M1-2).

**1. `spec.py`:** Pydantic models for StrategySpec exactly as section 5 shows.
- Unknown keys are rejected at every level. Specs are immutable
- Tickers: 1 to 25, uppercase, no duplicates, a safe pattern. `"sp500"` is refused for now with a clear message
- At most 6 conditions, counted across entry and exit together. At least one entry and one exit condition. `all` or `any`, never both
- `max_holding_days`, `stop_loss_pct` only in exit. Sensible limits on every number: whole periods from 2 to 250, percentages above 0 and at most 100, no NaN or infinity, no true/false accepted as a number
- Sizing: at most 10% of equity per position, or up to 100% when the universe is one ticker (section 4)
- Errors must be short sentences the Strategist can act on. They must not repeat the user's text back at length

**2. `indicators.py`:** `sma`, `ema`, `rsi` (Wilder's smoothing), `highest`, `lowest` over daily bars.
- Each value uses data up to and including that day. Before there is enough history the value is None, never a guess
- State in one line how `ema` and `rsi` are seeded, and what `rsi` gives when prices never fall or never move
- Pick the number type once and say why. Money and share counts will be Decimal in M1-2. Results must be identical on every run

**3. `signals.py`:** for one ticker's bars, whether entry and exit conditions hold on each day.
- A condition with a None value is false. `crosses_above` and `crosses_below` need yesterday's value too: write down what happens on equality
- `max_holding_days` and `stop_loss_pct` depend on the open position, so take the entry day and price as inputs. Stop loss compares that day's close with the buy price
- Bars must be in date order with no duplicates, and prices positive and finite. Refuse bad data with a clear error. Never fill a gap
- Provide the function `rank_by` needs, with ticker order breaking ties

**Tests**
- Each indicator against a small example worked out by hand, with the working in a comment. Do not produce expected values by running your own code
- Changing any future bar never changes an earlier signal, over many seeded random price histories and strategies
- Every rejection rule above, the spec's own example accepted, and crossing at equality

Where the Lean model and section 5 disagree, follow the spec and list the difference. Where the spec leaves something open, choose the simplest reading and list it. Run `python -m pytest backend`. Reply in 20 lines or fewer: files, real output, choices made, what is unproven.
