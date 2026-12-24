# M1-11 Change the AI model in one setting

Hamza: "the LLM model should be interchangeable. While we develop use Opus, but when I release it I will use a much cheaper model." Read the `claude-api` skill first if you can open it. You are on your M1-6 branch, committed.

1. In `backend/agents/llm.py`, one place decides the model for every agent. `AGENT_MODEL` sets them all, and `STRATEGIST_MODEL` and `RESEARCH_MODEL` (bull, bear, judge) override it. The value is `provider:model`, such as `anthropic:claude-opus-5-6`. Changing model or provider must need no code change.
2. The default is `anthropic:claude-opus-5-6`. The research agents run on Gemini today: if no model is set and there is no `ANTHROPIC_API_KEY`, they stay on Gemini, so nothing that works now breaks. Log which model is used, never a key.
3. A wrong model name, an unknown provider or a missing key gives one clear message that names the setting, not a stack trace to the user.
4. Settings that one model accepts and another refuses (temperature, forced tool use, thinking) must not be sent blindly. Structured output has to work on Opus and on a cheaper model. Check what the installed LangChain packages really do, including whether they default to native JSON schema, and whether `spec: dict` survives that. If it might not, make the Strategist's reply robust to it.
5. Put prices per model in one small table for spend counting. A model without a price counts at the highest price in the table, so the $5 a day limit can never be passed because of an unknown model. Look prices up in the skill. Do not guess: if you cannot confirm one, leave it out and say so.
6. Add the names to `backend/.env.example`, with a line on how to switch for release. Never open a real `.env`.

Tests with fakes only: each override, the Gemini fallback, a bad name, a missing key, an unknown price. Run `python -m pytest backend`. Reply in 12 lines or fewer.
