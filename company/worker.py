"""How a role does its work: one headless Claude Code run per task.

To put a role on another vendor's coding agent, add a function here that takes
the brief and returns a Result, and choose it in `run_task`. Nothing else in the
company changes, because the other agents only see A2A.
"""

import asyncio
import json
import os
import shutil
import sys
from dataclasses import dataclass

from company.roster import model_for, stop
from company.worktree import path_for

# Shell commands a role may run without asking. Anything else is refused, since
# nobody is there to approve it. Deny rules in .claude/settings.json still win.
ALLOWED_COMMANDS = [
    "Bash(pytest *)",
    "Bash(python -m pytest *)",
    "Bash(npm --prefix ai_investment_platform run lint)",
    "Bash(npm --prefix ai_investment_platform run build)",
    "Bash(npm run lint *)",
    "Bash(npm run build *)",
    "Bash(npm test *)",
    "Bash(lake -d verify build *)",
]
SHELL_RULE = """

---
Shell rule: run one plain command per Bash call from the repo root, with no cd, pipes, chaining or redirects.
Examples: `python -m pytest backend`, `npm --prefix ai_investment_platform run lint`, `git diff`.
Anything else is refused. After a refusal, run the plain form. Use Read, Grep and Glob to look at files."""
MAX_USD_PER_TASK = os.environ.get("COMPANY_MAX_USD", "5")


@dataclass(frozen=True)
class Result:
    text: str
    ok: bool = True
    cost_usd: float | None = None


async def run_task(role: str, brief: str) -> Result:
    if os.environ.get("COMPANY_DRY_RUN") == "1":
        await asyncio.sleep(0.3)
        return Result(f"[dry run] {role} received a {len(brief)}-character brief on {model_for(role)}.")
    return await run_claude(role, brief)


async def run_claude(role: str, brief: str) -> Result:
    claude = shutil.which("claude")
    if claude is None:
        return Result("Claude Code is not installed or not on PATH.", ok=False)
    tree = path_for(role)
    if not tree.exists():  # never fall back to the main folder
        return Result(f"No worktree. Run: python -m company.worktree sync {role}", ok=False)

    process = await asyncio.create_subprocess_exec(
        claude, "--print",
        "--agent", role,
        "--model", model_for(role),
        "--output-format", "json",
        "--permission-mode", "acceptEdits",
        "--permission-prompts", "none",
        "--max-budget-usd", MAX_USD_PER_TASK,
        "--allowedTools", ",".join(ALLOWED_COMMANDS),
        "--disallowedTools", "Bash(git commit:*),Bash(git push:*)",  # only the orchestrator commits
        cwd=tree,
        env={
            **os.environ,
            "COMPANY_WORKER": "1",  # stops workers delegating to each other
            "PATH": os.path.dirname(sys.executable) + os.pathsep + os.environ["PATH"],  # this venv's pytest
        },
        start_new_session=True,  # its own process group, so stop() reaches only this run
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        out, err = await process.communicate((brief + SHELL_RULE).encode())
    finally:
        if process.returncode is None:  # cancelled part-way
            stop(process)
            await process.wait()

    try:
        reply = json.loads(out)
    except json.JSONDecodeError:
        detail = (err or out).decode(errors="replace").strip()[-1000:]
        return Result(f"Claude Code stopped with code {process.returncode}: {detail}", ok=False)

    text = "\n\n".join([*reply.get("earlier_results", []), reply.get("result") or ""]).strip()
    ok = process.returncode == 0 and not reply.get("is_error") and bool(text)
    return Result(
        text or f"No answer ({reply.get('subtype', 'unknown reason')}).",
        ok=ok,
        cost_usd=reply.get("total_cost_usd"),
    )
