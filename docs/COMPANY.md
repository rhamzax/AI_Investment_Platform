# Running the company

Fourteen agents: the orchestrator you talk to, plus thirteen roles that each run as their own A2A service.

Works on Windows, macOS and Linux. On Windows the venv is activated with `.venv\Scripts\activate`. You need Python 3.11+, and Claude Code 2.1.259 or newer, signed in. Check with `claude --version`.

## Set up once

```
python -m venv .venv
source .venv/bin/activate
pip install -r company/requirements.txt -r backend/requirements.txt pytest
```

## Watch them work

```
python -m company.status
```

Shows who is working, on what, for how long, and the files each one has changed. Finished work, with time and cost, is in `.company/messages.jsonl`.

Each role has its own copy of the repo in `.company/worktrees/<role>`, on its own branch named `<role>/<task-id>`, so two roles cannot overwrite each other. The orchestrator commits each role's work there, has it reviewed, then merges it into `v2`. To see who did what:

```
git log --graph --oneline --all
git diff v2...backend-engineer/M0-2
```

## Test the messaging for free

Terminal 1:
```
python -m company.start --dry-run
```
Terminal 2, with the same venv active:
```
echo "Say hello" > /tmp/brief.md
python -m company.ask roles
python -m company.ask send docs-writer /tmp/brief.md
python -m company.ask wait docs-writer <the ID it printed>
```

## Work for real

Terminal 1: `python -m company.start`

Terminal 2: `claude --agent orchestrator`, then "Start M0. Do M0-8 first."

Press Ctrl+C in terminal 1 to stop everyone, including work in progress.

## What the roles can do without asking you

- Read and edit files in this repo, and run tests, lint and builds
- Not commit or push (set in `company/worker.py`), or read the listed key files (set in `.claude/settings.json`)
- Each task stops at about $5. Change it with `COMPANY_MAX_USD=2 python -m company.start`

These are guardrails, not a sandbox: tests and builds run code the agents wrote. Commit before each task so you can undo it, and do not keep real secrets in this folder.

All roles use your Claude plan or API key. Ten Claude Code sessions do not start at once, only the ones given work.

## Checking the proofs

Install Lean with `elan` (see https://lean-lang.org/install), then:

```
lake -d verify build
```

It passes if the build succeeds and the list of axioms does not include `sorryAx`. To see it catch a cheat, change `t - back` to `t + 1 - back` in `verify/Agentum/Strategy.lean`, build again, then undo it.
