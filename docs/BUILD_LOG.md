# Build log

One row per finished task. Record real numbers only. Write "unknown" rather than guessing.
Get each agent's time and cost from `.company/messages.jsonl`. Costs are Claude Code's estimates, and the orchestrator's own usage is not included: check `/usage` for that.

| Date | Task | Agents used | Fix rounds | Issues caught by QA or review | Hamza stepped in? (why) | Cost | Hamza's time |
|---|---|---|---|---|---|---|---|
| 2026-12-24 | M0-5, M0-11 | frontend-engineer, code-reviewer | 1 | 2 blocking (reset page revealed accounts, sign-out could get stuck) and 5 minor | No | $1.03 build. First review $0.76 | unknown |
| 2026-12-24 | M0-10, M0-13 | devops-engineer, code-reviewer | 1 | 1 blocking (merge order) and 5 minor | Yes, chose to drop EC2 and Kubernetes | see .company/messages.jsonl | unknown |
| 2026-12-24 | M0-2 | backend-engineer, code-reviewer | 1 | 1 blocking (guard missed async connections on Windows) | No | $0.21 build. First review, shared with M0-8, was $0.63 | unknown |
| 2026-12-24 | M0-8 | frontend-engineer, code-reviewer | 0 | 0 | No | $0.11 build. Review was shared with M0-2 | unknown |
| 2026-12-24 | M1-1, M1-2, M1-6, M1-7, M1-11 | quant-engineer, backend-engineer, qa-engineer, code-reviewer | 2 | 1 blocking (position limit) and several minor. A real Gemini run found that specs came back broken | Yes, chose Gemini | see .company/messages.jsonl | unknown |
| 2026-12-24 | M1-12 (in review: tables not created yet) | backend-engineer, code-reviewer | 1 | 0 blocking, 5 minor, all fixed. The orchestrator found missing numbers saved as 0 | Yes, approved the database change | see .company/messages.jsonl | unknown |
| 2026-12-24 | M1-12 to M1-17 | frontend-engineer, quant-engineer, backend-engineer, qa-engineer, code-reviewer, orchestrator | 2 | 2 blocking (portfolio chart and market value), 4 minor. The orchestrator found: "no trades" beside +116%, outages using up the daily AI limit, saved prices one day short, a fallback model that was always busy | Yes, rejected the large design and connected Supabase | see .company/messages.jsonl | unknown |

## Bugs found after a task was marked done

| Date | Bug | Introduced in | Why it was missed |
|---|---|---|---|
| 2026-12-24 | The front page did not say what the app does and left most of a wide window empty | M1-9 | Pages were checked for loading and overflow, at 1440 px at most. Nobody looked at them at 2540 px |
| 2026-12-24 | "Test this idea" did nothing: the tables did not exist and the page hid it | M1-13 | Known to the team, but the button still looked usable |
