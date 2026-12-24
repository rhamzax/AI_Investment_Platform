# Build log

One row per finished task. Record real numbers only. Write "unknown" rather than guessing.
Get each agent's time and cost from `.company/messages.jsonl`. Costs are Claude Code's estimates, and the orchestrator's own usage is not included: check `/usage` for that.

| Date | Task | Agents used | Fix rounds | Issues caught by QA or review | Hamza stepped in? (why) | Cost | Hamza's time |
|---|---|---|---|---|---|---|---|
| 2026-12-24 | M0-2 | backend-engineer, code-reviewer | 1 | 1 blocking (guard missed async connections on Windows) | No | $0.21 build. First review, shared with M0-8, was $0.63 | unknown |
| 2026-12-24 | M0-8 | frontend-engineer, code-reviewer | 0 | 0 | No | $0.11 build. Review was shared with M0-2 | unknown |

## Bugs found after a task was marked done

| Date | Bug | Introduced in | Why it was missed |
|---|---|---|---|
