# Choosing models

## The company

Each role's model is set in `.claude/team.json`. After editing it, run:

```
python scripts/set_models.py apply
```

Other commands:

```
python scripts/set_models.py show              # current model for each role
python scripts/set_models.py preset cheap      # switch every role at once
python scripts/set_models.py set qa-engineer opus
```

The 10 A2A roles use the new model from their next task. Restart Claude Code to change the orchestrator.

Allowed values: `haiku`, `sonnet`, `opus`, `fable`, `inherit`, or a full model ID.

**Rule of thumb:** use cheap models where a test or a person catches mistakes quickly. Keep strong models for design, review and anything touching money or access.

## Using non-Claude models

Each role is a separate A2A service, so one role can use another vendor's coding agent while the rest stay on Claude. No gateway is needed.

Add a function to `company/worker.py` that passes the brief to that vendor's command-line agent and returns its answer. Task M0-9 does this for one role. Check three things first:
- It can run without a person approving each step
- It can be stopped from committing, pushing and reading `.env` files. The rules in `.claude/settings.json` only apply to Claude
- It has a cost or time limit

Start with `docs-writer`, where mistakes are cheap.

## Trading desk (inside the app)

This is separate and simpler. The backend already uses LangChain's `init_chat_model`, which supports many providers. The Strategist needs an API key, not a Claude subscription, because other people will use it. Compare a mid-priced and a cheaper model on the same 20 ideas before choosing.
