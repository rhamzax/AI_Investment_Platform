# Handoff, 2026-12-24

For the next Claude session (Claude desktop app). Read this, then `CLAUDE.md`. Everything was stopped on purpose: no app, no agent services, no scheduled jobs.

**To start:** open `C:\Repos\AI_Investment_Platform` on branch `check/M0-sign-in` and say "Read docs/HANDOFF.md".

## Where things stand

- The work is on `check/M0-sign-in`, not `v2`. Nothing from it is merged to `v2` or `main`. `main` deploys, so only Hamza touches it.
- The branch is ahead of GitHub: the two M1-33 merges (improving agent, backend and screens) and this file are committed but **not pushed**. `backend-engineer/M1-33` exists only on this computer.
- Backend tests on the merged code: 805 passed, 1 skipped. TypeScript, lint and browser checks have **not** been run since the merge.
- Working in the app: sign-in, describe an idea, backtest with SPY beside it, day-by-day view, $50,000 practice account with buy and sell orders.
- Live Supabase project `hdxqiittjdxineakunrm`: migrations 001 to 004 are applied. **005 is not.**
- Hosting (Amazon, Terraform) is written and passes `validate`. Nothing has been planned, applied or paid for. Steps: `docs/HOSTING.md`.

## In progress

### 1. Improving agent (M1-33)
Lets a user run an agent that changes one rule at a time and keeps only real gains. Design: `docs/design/M1-28.md`. Code: `backend/improve/`, `backend/routes/improve.py`, `ai_investment_platform/lib/improve.ts`, `components/Improve*.tsx`, `app/strategies/[id]/improve/[runId]/page.tsx`.

Left to do:
- **SPY is blank on the final result.** `heldOutReturn(held, "spy")` looks for a `spy` block, but the backend puts SPY inside each block: `held_out.winner.spy_return`. `total_return` is the right key for the other two.
- **"Keep improving" runs have no button to score the last dates.** The route exists: `POST /improve/{run_id}/held-out`. The page wrongly says "Stopped before the last dates were scored" and "Nothing was saved" for them.
- Run `tsc`, lint and a browser check at 390 px and desktop. Without the tables, the screens should show the not-set-up notice.
- After migration 005 is approved and applied: check that one account cannot see another's runs (in a rolled-back transaction), then do one real run in the browser.
- Known behaviour: a price outage switches "Keep improving" off, even a short one.

### 2. Compute audit (asked for last, stopped partway)
Hamza asked for: an audit of past agent sessions for CPU, RAM and compute bottlenecks; a PR for each win; each ranked by size of win and by risk (high, medium, low); "COMPUTE WINS" at the top of every PR description.

No branches or PRs exist yet. Found so far, from 121 transcripts:
- The machine has 8 cores, 16 threads and 32 GB of RAM, with 16 GB free when checked. No command failed from lack of memory or disk.
- Backend tests took the most time: about 100 minutes over 210 commands. Browser tests took 41 minutes over 75. Commands sent to the background are undercounted, and some commands did several things.
- Engineers' full test runs grew to 183 to 193 seconds. In 4 parallel groups plus the reference tests, the slowest group took 121 seconds. `tests/test_m1_32_scoring.py` is most of that (about 110 seconds when timed earlier).
- `python -m company.status` never exits. Two forgotten copies had used 234 and 70 CPU seconds.
- The agent services run 13 roles as 26 Python processes, even when idle.
- The devops worktree is 1.6 GB and the frontend one 836 MB. The cause was not checked.

Ideas, none tested: run tests in parallel by default, speed up the scoring test without loosening it, add a one-shot mode to `company.status`, have engineers run only the tests they touched, start services only when needed.

The next step was a full run with `--durations=30`, then profiling the backtester. `gh` is not installed, so opening PRs needs it installed and signed in, or a GitHub connector. PRs must not target `main`.

## Waiting on Hamza

1. Apply `backend/db/migrations/005_m1_28_improve.sql` to the live database? It adds `improve_keep`, `improve_runs` and `improve_rounds`, allows the type "improve" in two checks, and redefines `take_quota`. Limits: 50 cents a run, 2 self-started runs a day, inside the $5 daily total.
2. Raise everyone's idea limit to 50 a day, and stop counting ideas we can't test yet?
3. Add a `team_reviews` table (M1-30)?
4. Change the wrong-code sign-in test? It blocks the merge to `v2`.
5. Three unclear backtest rules, in `backend/tests/reference/QUESTIONS.md`: how holding days count when a day is missing, whether a position waiting to sell keeps its slot, and the order of ties.
6. For hosting: the Amazon account steps in `docs/HOSTING.md`. `terraform apply` needs his clear go-ahead.

## Later

- Check that an order fills while the market is open. It has never been seen. The market is closed on December 25.
- Practice orders: tests with two users and double taps (M2-2), strategies placing orders (M2-3), splits and dividends (M2-4).
- The compare and strategy pages show a split date a few days off from the day-by-day view.
- Security review (M0-7), light mode check, full Selenium suite, missing `BUILD_LOG.md` rows.
- The SOXL / Core Position work is parked at Hamza's request, and its picker is hidden.
- After the merge to `v2`, delete merged branches. Leave `origin/maitra-steps-1-to-4` alone.
- `colour-designer` has 1 uncommitted file in its worktree and `product-designer` has 3. All are design documents or mock-ups.

## How Hamza wants it done

`CLAUDE.md` has the hard rules. He has also said:
- Reliable backtests are the point of the product. Correctness beats features.
- Show SPY beside every return, same dates, same prominence. Only real stocks and prices, never sample data.
- Hand work to the engineer agents, at least 2 at once and 5 at most. Keep chat replies short.
- Test and look at a screen before showing it. Copy Wealthsimple and Robinhood, phone first, dark by default, artwork on login only.
- Commit each time an agent finishes. Subject is only `feat` or `fix`, the body is `+` and `-` bullets, with no Claude attribution.
- Pushing is fine on `v2`, role and check branches. Running what is needed on Supabase is fine, but database policy changes still need his yes.
- His account is like every other, except that it has no usage limits (`app_metadata.no_limits`).
- Follow the TradingAgents paper closely.

The same preferences are in Claude Code's memory at `C:\Users\rhamz\.claude\projects\c--Repos-AI-Investment-Platform\memory\`. A session that does not load that folder has only this list.

## Commands that work here (Git Bash, from the repo root)

```bash
R=C:/Repos/AI_Investment_Platform; cd $R
export PYTHONPATH=$R PYTHONIOENCODING=utf-8 PYTHONUTF8=1

.venv/Scripts/python scripts/app.py            # app on localhost:3000. Restart it after backend changes
.venv/Scripts/python -m company.start          # agent services, needed before sending work

# Give a role a task. Commit the brief first, so the new branch has it
git -C .company/worktrees/<role> checkout -b <role>/<task> check/M0-sign-in
.venv/Scripts/python -P -m company.ask send <role> docs/briefs/<task>.md
.venv/Scripts/python -P -m company.ask wait <role> <id>      # 0 done, 1 failed, 2 still working
.venv/Scripts/python -m company.worktree commit <role> <message file>
git merge --no-edit <role>/<task>
```

- Run company commands from the repo root. From inside a worktree they fail.
- Do not run `company.status` from an agent session: it never exits.
- `company.worktree start` and `merge` expect the main folder to be on `v2`, so use the plain git commands above.
- Backend tests: `cd backend && ../.venv/Scripts/python -m pytest -q`.
- Browser check scripts are `.company/e2e_*.py`. Copy one to `testing_scripts/test_tmp_e2e.py`, run it with `HEADLESS=1`, then delete the copy. A full-page screenshot in the middle of a form rebuilds the form.
- `.company/` is not in git. It holds the scripts, screenshots, real price file, agent log and worktrees, so it is only on this computer.
