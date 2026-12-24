"""Give a role work over A2A, and collect the answer. The orchestrator uses this.

    python -m company.ask roles
    python -m company.ask send backend-engineer docs/briefs/M0-2.md
    python -m company.ask wait backend-engineer <task id>

`wait` returns after 9 minutes at most. Exit codes: 0 done, 1 failed, 2 still working.
"""

import asyncio
import os
import sys
import time
from pathlib import Path

import httpx
from a2a.client.client import ClientConfig
from a2a.client.client_factory import ClientFactory
from a2a.helpers import get_artifact_text, get_message_text, new_text_message
from a2a.types import (
    GetTaskRequest,
    Role,
    SendMessageConfiguration,
    SendMessageRequest,
    TaskState,
)

from company.roster import Employee, employees, model_for, read_token

WAIT_SECONDS = 540
WORKING = {TaskState.TASK_STATE_SUBMITTED, TaskState.TASK_STATE_WORKING}


def _http() -> httpx.AsyncClient:
    return httpx.AsyncClient(headers={"Authorization": f"Bearer {read_token()}"}, timeout=30)


async def send(employee: Employee, brief: str) -> str:
    """Start a task and return its id without waiting for the work."""
    async with _http() as http:
        factory = ClientFactory(ClientConfig(httpx_client=http, streaming=False))
        client = await factory.create_from_url(employee.url)
        request = SendMessageRequest(
            message=new_text_message(brief, role=Role.ROLE_USER),
            configuration=SendMessageConfiguration(return_immediately=True),
        )
        async for event in client.send_message(request):
            if event.HasField("task"):
                return event.task.id
    raise RuntimeError(f"{employee.title} did not accept the task")


async def wait(employee: Employee, task_id: str, seconds: float = WAIT_SECONDS) -> tuple[int, str]:
    """Return (exit code, text) once the task ends or time runs out."""
    deadline = time.monotonic() + seconds
    async with _http() as http:
        client = await ClientFactory(ClientConfig(httpx_client=http)).create_from_url(employee.url)
        while True:
            task = await client.get_task(GetTaskRequest(id=task_id))
            state = task.status.state
            if state == TaskState.TASK_STATE_COMPLETED:
                return 0, "\n".join(get_artifact_text(a) for a in task.artifacts)
            if state not in WORKING:
                reason = get_message_text(task.status.message) or TaskState.Name(state)
                return 1, f"{employee.title} did not finish: {reason}"
            if time.monotonic() > deadline:
                return 2, f"{employee.title} is still working. Run the same wait command again."
            await asyncio.sleep(1)


def main(args: list[str]) -> int:
    if os.environ.get("COMPANY_WORKER"):
        sys.exit("Only the orchestrator hands out work. Put follow-ups in your answer instead.")
    staff = employees()
    if args == ["roles"]:
        for person in staff.values():
            print(f"{person.role:20} {model_for(person.role):10} {person.url}  {person.job}")
        return 0
    if len(args) != 3 or args[0] not in ("send", "wait"):
        sys.exit(__doc__)
    command, role, value = args
    if role not in staff:
        sys.exit(f"No such role {role!r}. Choose from: {', '.join(staff)}")

    try:
        if command == "send":
            print(asyncio.run(send(staff[role], Path(value).read_text(encoding="utf-8"))))
            return 0
        code, text = asyncio.run(wait(staff[role], value))
        print(text)
        return code
    except OSError as exc:
        print(f"Cannot read the brief: {exc}", file=sys.stderr)
    except Exception as exc:
        print(f"Call to {role} failed: {exc}. If it cannot be reached, check that company.start is running.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
