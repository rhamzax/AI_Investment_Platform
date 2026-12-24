# M1-6 The Strategist and the plain-English rules

Your branch holds `backend/strategy/` from M1-1. Read `docs/design/M1-4.md` section 4 and SPEC sections 3 and 5. No routes, tables, quotas or `main.py`: those wait for Hamza's approval of the access rules.

1. **`backend/strategy/describe.py`**: `describe(spec) -> str` turns a StrategySpec into plain English by code, never by an LLM. "Buy when RSI(14) is below 30 and the price is above its 200-day average." Cover every operator, field, indicator, exit rule, `all` and `any`, sizing, max positions and rank. Two different specs must never read the same, apart from their names. Test that with many generated specs.
2. **`backend/agents/strategist.py`**: a plain function, given the idea, earlier answers, or a change request with the current spec and the in-sample results, that returns exactly one of: questions (at most 2, and only once per run), a checked StrategySpec, unsupported (what is missing, and optionally the closest spec), or failed after 3 tries. Each retry gets its previous output and the short error sentences. It also returns the tokens used by each call and takes a callback to run before each call, so quotas can plug in later.
   - The model comes in as an argument, and the real one through `get_llm()`. No tools.
   - User text goes in its own user message inside tags, and never in the system prompt. Text that closes the tag early must not escape it.
   - Held-out results can never reach a prompt. Make that hard to get wrong: the function takes no argument that could carry them, and refuses results with unknown keys.
   - A model error or timeout is a clean failure that leaks nothing internal.
3. **Prompt** in `backend/agents/prompts.py`: short, lists only what the schema allows, says to ask only when the answer would change the rules, and to say "unsupported" instead of quietly building something else. It never says a strategy is good or will make money.

Tests use a fake LLM: valid at once, valid on try 3, three failures, two questions, a third question refused, asking twice refused, unsupported, injection text giving only a checked spec or a failure, held-out numbers never in any prompt, model error.

Run `python -m pytest backend`. Reply in 15 lines or fewer: files, real output, choices, what is unproven. No real model call has to be made.
