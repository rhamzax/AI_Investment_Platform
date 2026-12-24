# Review M1-12 and two earlier fixes

Review only these, against `docs/design/M1-4.md`, `docs/design/M1-2.md` and `docs/design/M0-1.md` §2:
1. The commit "tables for strategies, tests, agent runs and daily limits": `backend/auth.py`, `backend/routes/`, `backend/limits/`, `backend/main.py`, `backend/db/migrations/002_m1_strategies.sql`, `scripts/run_migration.py`, `backend/tests/test_m1_routes.py`.
2. In `backend/backtest/engine.py`: the position limit, the sell reasons and `vs_spy_points`.
3. `backend/agents/{llm,strategist,prompts}.py`: Gemini as default, the spec sent as JSON text, the prompt.

Ignore frontend changes. Look hardest at: reading or changing another user's row, token checks, two requests at once, quota that can be passed or never refunded, a row stuck in `running`, user text reaching logs or errors, SQL that fails or is unsafe on a second run, and numbers that differ from what the backtester returned.

Already known: a missing Sharpe or win rate is saved as 0. It must be null.

Answer under 300 words. Blocking findings first, with file, line and how it goes wrong.
