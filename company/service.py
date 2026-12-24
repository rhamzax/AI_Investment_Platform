"""Run one role as its own A2A service. Normally started by company.start.

The agent card is public at /.well-known/agent-card.json. Everything else needs
the token in .company/token. Services listen on this computer only.
"""

import asyncio
import json
import logging
import secrets
import sys
import time
from datetime import datetime, timezone

import uvicorn
from a2a.helpers import new_task_from_user_message, new_text_message, new_text_part
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    HTTPAuthSecurityScheme,
    SecurityRequirement,
    SecurityScheme,
    StringList,
)
from a2a.utils.constants import AGENT_CARD_WELL_KNOWN_PATH
from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from company.roster import LEAD, STATE_DIR, Employee, employees, model_for, read_token
from company.worker import run_task

log = logging.getLogger("company")


class RoleExecutor(AgentExecutor):
    """Turns an A2A message into a task, and the role's answer into its artifact."""

    def __init__(self, employee: Employee) -> None:
        self.employee = employee
        self.one_at_a_time = asyncio.Lock()

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        task = context.current_task or new_task_from_user_message(context.message)
        if context.current_task is None:
            await event_queue.enqueue_event(task)
        updater = TaskUpdater(event_queue, task.id, task.context_id)
        brief = context.get_user_input()
        role = self.employee.role

        async with self.one_at_a_time:
            await updater.start_work()
            model, began = model_for(role), time.monotonic()
            now = STATE_DIR / "now" / f"{role}.json"  # read by company.status
            now.parent.mkdir(exist_ok=True)
            title = (brief.strip().splitlines() or [""])[0].lstrip("# ")
            now.write_text(json.dumps({"task": title, "since": time.time()}), encoding="utf-8")
            try:
                result = await run_task(role, brief)
            except Exception:
                log.exception("%s failed", role)
                await updater.failed(new_text_message(f"{role} crashed. See the company.start terminal."))
                return
            finally:
                now.unlink(missing_ok=True)
            record(
                task_id=task.id, sender=LEAD, to=role, model=model, ok=result.ok,
                seconds=round(time.monotonic() - began, 1), cost_usd=result.cost_usd,
                brief=brief, answer=result.text,
            )

        if result.ok:
            await updater.add_artifact([new_text_part(result.text)], name="answer")
            await updater.complete()
        else:
            await updater.failed(new_text_message(result.text))

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        await TaskUpdater(event_queue, context.task_id, context.context_id).cancel()


def record(**entry) -> None:
    """Append one line per finished task. This is the raw data for BUILD_LOG.md."""
    entry = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **entry}
    with open(STATE_DIR / "messages.jsonl", "a", encoding="utf-8") as file:
        file.write(json.dumps(entry) + "\n")


class RequireToken(BaseHTTPMiddleware):
    def __init__(self, app, token: str) -> None:
        super().__init__(app)
        self.expected = f"Bearer {token}".encode()

    async def dispatch(self, request, call_next):
        if request.url.path != AGENT_CARD_WELL_KNOWN_PATH:
            sent = request.headers.get("authorization", "").encode()
            if not secrets.compare_digest(sent, self.expected):
                return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)


def build_card(employee: Employee) -> AgentCard:
    return AgentCard(
        name=employee.title,
        description=employee.job,
        version="0.1.0",
        supported_interfaces=[
            AgentInterface(url=f"{employee.url}/", protocol_binding="JSONRPC", protocol_version="1.0")
        ],
        capabilities=AgentCapabilities(streaming=True),
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        skills=[
            AgentSkill(id=employee.role, name=employee.title, description=employee.job, tags=["software"])
        ],
        security_schemes={
            "company": SecurityScheme(http_auth_security_scheme=HTTPAuthSecurityScheme(scheme="bearer"))
        },
        security_requirements=[SecurityRequirement(schemes={"company": StringList()})],
    )


def build_app(employee: Employee) -> Starlette:
    card = build_card(employee)
    handler = DefaultRequestHandler(
        agent_executor=RoleExecutor(employee), task_store=InMemoryTaskStore(), agent_card=card
    )
    app = Starlette(routes=[*create_agent_card_routes(card), *create_jsonrpc_routes(handler, "/")])
    app.add_middleware(RequireToken, token=read_token())
    return app


if __name__ == "__main__":
    staff = employees()
    if len(sys.argv) != 2 or sys.argv[1] not in staff:
        sys.exit(f"Usage: python -m company.service <{'|'.join(staff)}>")
    me = staff[sys.argv[1]]
    uvicorn.run(build_app(me), host="127.0.0.1", port=me.port, log_level="warning")
