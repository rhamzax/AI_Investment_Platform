"""Who works here: every role, its model and its address.

Roles and models come from .claude/team.json. Job descriptions come from
.claude/agents/<role>.md. The orchestrator is the one you talk to, so it calls
the others and does not run as a service.
"""

import json
import os
import re
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT / ".company"  # token and message log, never committed
LEAD = "orchestrator"
FIRST_PORT = 9101


@dataclass(frozen=True)
class Employee:
    role: str
    job: str
    port: int

    @property
    def title(self) -> str:
        return self.role.replace("-", " ").title().replace("Qa ", "QA ").replace("Devops", "DevOps")

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"


def _team() -> dict[str, str]:
    return json.loads((ROOT / ".claude" / "team.json").read_text(encoding="utf-8"))["team"]


def model_for(role: str) -> str:
    """Read on every task, so a change to team.json applies to the next one."""
    return _team()[role]


def _job(role: str) -> str:
    text = (ROOT / ".claude" / "agents" / f"{role}.md").read_text(encoding="utf-8")
    match = re.search(r"^description: (.+)$", text, re.MULTILINE)
    return match.group(1) if match else role


def employees() -> dict[str, Employee]:
    roles = [role for role in _team() if role != LEAD]
    return {
        role: Employee(role, _job(role), FIRST_PORT + i) for i, role in enumerate(roles)
    }


def stop(process) -> None:
    """Stop a process and everything it started, so nothing keeps editing files."""
    try:
        if hasattr(os, "killpg"):
            os.killpg(process.pid, signal.SIGTERM)
        else:  # Windows: terminate() would leave the children running
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    except ProcessLookupError:
        pass


def read_token() -> str:
    try:
        return (STATE_DIR / "token").read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        raise SystemExit("The company is not running. Start it with: python -m company.start") from None
