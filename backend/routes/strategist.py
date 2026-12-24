"""POST /strategist/runs and /strategist/runs/{id}/answers, and the background job that runs the Strategist.

The model only proposes: run_strategist checks its output against StrategySpec, and rules_text is written
by code from the spec. Nothing an exception says is stored or returned: it goes to the log.
"""
import logging
import os
from datetime import datetime, timezone
from decimal import Decimal
from time import monotonic
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import JSONResponse
from postgrest.exceptions import APIError
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from agents.llm import _setting, fallback_model, price_for  # _setting: the same model name get_strategist_llm uses
from agents.strategist import (WORST_CALL_SECONDS, Answer, Built, Failed, Questions, Unsupported,
                               get_strategist_fallback_llm, get_strategist_llm, run_strategist)
from auth import CurrentUser, get_current_user
from db.client import get_client
from limits import quota
from strategy.spec import parse_spec

log = logging.getLogger(__name__)
router = APIRouter()

IDEAS_PER_DAY = 10
MAX_SAVED_STRATEGIES = 25
PAUSED_MESSAGE = "New ideas are paused until tomorrow"
CRASH_MESSAGE = "Something went wrong, try again"
STALE_RULES_MESSAGE = "The rules changed while we worked. Try the change again."
FULL_MESSAGE = f"You have {MAX_SAVED_STRATEGIES} saved strategies. Delete one to add another."
SLOW_MESSAGE = "That took too long, try again"
# The whole job must end before the 5-minute stale rule (limits/quota.py), so it stops starting model calls
# once one more call, at its slowest, could pass this. 3 tries x 60 s = 180 s, so the deadline is a second guard.
RUN_SECONDS = 240


class IdeaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    idea: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class AnswersIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answers: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]] = \
        Field(min_length=1, max_length=2)


class _Paused(Exception):
    """A quota or the deadline said no. The text is what the user sees (empty means the daily pause)."""


class _Full(Exception):
    pass


def reserve_cents() -> Decimal:
    """Worst case for one model call, held before the call and partly given back after it.
    The setting is for the main model. With a dearer fallback on, it is scaled by the price ratio, so a call
    on either model fits in the reservation."""
    value = Decimal(5)
    try:
        v = Decimal(os.environ.get("STRATEGIST_MAX_CALL_CENTS", "5"))
        if v.is_finite() and 0 < v <= 100:
            value = v
    except ArithmeticError:
        pass
    if (name := fallback_model()):
        main, other = price_for(_setting("strategist")[1]), price_for(name)
        value *= max(Decimal(1), other.input_per_mtok / main.input_per_mtok, other.output_per_mtok / main.output_per_mtok)
    return value


def _update(run_id: str, user_id: str, fields: dict) -> bool:
    """Writes only while the row is `running`: a row the stale rule or the restart sweep closed stays closed.
    False means nothing was written."""
    return bool(get_client().table("agent_runs").update(fields).eq("id", run_id).eq("user_id", user_id)
                .eq("status", "running").execute().data)


def start_run(user_id: str, kind: str, idea: str, tasks: BackgroundTasks,
              strategy_id: str | None = None, base_version: int | None = None) -> JSONResponse:
    """Shared by POST /strategist/runs and POST /strategies/{id}/change."""
    row = {"user_id": user_id, "kind": kind, "status": "running", "idea": idea, "step": "reading"}
    if strategy_id:
        row |= {"strategy_id": strategy_id, "base_version": base_version}
    try:
        run_id = quota.insert_running("agent_runs", row, user_id, {})
    except quota.JobRunning as e:
        return JSONResponse({"detail": "An idea is already being built", "run_id": e.job_id}, status_code=409)
    try:
        taken = quota.take(user_id, "strategist", IDEAS_PER_DAY, reserve_cents())
    except Exception:
        get_client().table("agent_runs").delete().eq("id", run_id).eq("user_id", user_id).execute()
        raise
    if taken != "ok":
        get_client().table("agent_runs").delete().eq("id", run_id).eq("user_id", user_id).execute()
        if taken == "user_limit":
            raise HTTPException(429, "Daily idea limit reached")
        raise HTTPException(503, PAUSED_MESSAGE)
    tasks.add_task(run_job, run_id, user_id)
    return JSONResponse({"run_id": run_id}, status_code=202)


@router.post("/strategist/runs", status_code=202)
def create_run(body: IdeaIn, tasks: BackgroundTasks, user: Annotated[CurrentUser, Depends(get_current_user)]):
    saved = get_client().table("strategies").select("id").eq("user_id", user.id).execute().data
    if len(saved) >= MAX_SAVED_STRATEGIES:
        return JSONResponse({"detail": f"You have {MAX_SAVED_STRATEGIES} saved strategies. Delete one to add another."},
                            status_code=409)
    return start_run(user.id, "idea", body.idea, tasks)


@router.post("/strategist/runs/{run_id}/answers", status_code=202)
def submit_answers(run_id: UUID, body: AnswersIn, tasks: BackgroundTasks,
                   user: Annotated[CurrentUser, Depends(get_current_user)]):
    db = get_client()
    rows = db.table("agent_runs").select("id, status, questions").eq("id", str(run_id)).eq("user_id", user.id).execute().data
    if not rows:
        raise HTTPException(404, "Run not found")
    if rows[0]["status"] != "needs_answer":
        raise HTTPException(409, "This idea is not waiting for answers")
    if len(body.answers) != len(rows[0]["questions"] or []):
        raise HTTPException(422, "Give one answer for each question")
    try:  # the status in the filter makes a double submit start one job, not two
        moved = db.table("agent_runs").update({"status": "running", "answers": body.answers, "step": "reading",
                     "created_at": datetime.now(timezone.utc).isoformat()}) \
            .eq("id", str(run_id)).eq("user_id", user.id).eq("status", "needs_answer").execute().data
    except APIError as e:
        if e.code != quota.UNIQUE_VIOLATION:
            raise
        other = db.table("agent_runs").select("id").eq("user_id", user.id).eq("status", "running").execute().data
        return JSONResponse({"detail": "An idea is already being built", "run_id": other[0]["id"] if other else None},
                            status_code=409)
    if not moved:
        raise HTTPException(409, "This idea is not waiting for answers")
    tasks.add_task(run_job, str(run_id), user.id)
    return JSONResponse({"run_id": str(run_id)}, status_code=202)


# ---- The job ----

def _in_sample(m: dict) -> dict:
    """Stored fractions (0.184) back to the percent numbers the Strategist takes."""
    pct = lambda x: None if x is None else Decimal(str(x)) * 100
    # Drawdown is stored negative, the Strategist takes it positive like the backtester returns it.
    return {"return_pct": pct(m["total_return"]), "max_drawdown_pct": abs(pct(m["max_drawdown"])),
            "trades": m["trades"], "win_rate_pct": pct(m["win_rate"]), "sharpe": m["sharpe"]}


def _change_context(user_id: str, strategy_id: str, base_version: int):
    db = get_client()
    version = db.table("strategy_versions").select("id, spec").eq("strategy_id", strategy_id) \
        .eq("version", base_version).eq("user_id", user_id).execute().data[0]
    # Only in_sample and warnings are read, so held-out numbers cannot reach a prompt.
    test = db.table("backtests").select("in_sample, warnings").eq("strategy_version_id", version["id"]) \
        .eq("user_id", user_id).eq("status", "done").order("created_at", desc=True).limit(1).execute().data
    return parse_spec(version["spec"]), (_in_sample(test[0]["in_sample"]) if test and test[0]["in_sample"] else None)


def _settle(user_id: str, usage) -> Decimal:
    """One reservation was held per model call. Give back what each call did not use; return the real cost."""
    reserve, main = reserve_cents(), price_for(_setting("strategist")[1])
    other = price_for(fallback_model() or _setting("strategist")[1])
    cost = back = over = Decimal(0)
    for u in usage:
        price = other if getattr(u, "fallback", False) else main  # a call is priced as the model that answered
        if getattr(u, "refused", False):
            actual = Decimal(0)  # the provider did no work, so the whole reservation goes back
        elif u.input_tokens is None or u.output_tokens is None:
            actual = reserve  # unknown tokens: keep the whole reservation
        else:
            actual = (u.input_tokens * price.input_per_mtok + u.output_tokens * price.output_per_mtok) / 10_000
        cost += actual
        back += max(reserve - actual, Decimal(0))
        over += max(actual - reserve, Decimal(0))
    if back > 0:
        quota.refund(user_id, None, back)
    if over > 0:
        quota.charge(over)  # the money is already spent, so it counts even past the daily cap
    return cost


def _save(run: dict, user_id: str, built: Built) -> str | None:
    """Strategy first, then the version. None means the rules changed under us."""
    db = get_client()
    spec = built.spec.model_dump(mode="json", exclude_none=True)
    strategy_id, number, source, created = run["strategy_id"], 1, "strategist", None
    if strategy_id:
        rows = db.table("strategy_versions").select("version").eq("strategy_id", strategy_id) \
            .eq("user_id", user_id).order("version", desc=True).limit(1).execute().data
        if not rows or rows[0]["version"] != run["base_version"]:
            return None
        number, source = rows[0]["version"] + 1, "change"
    else:
        # The cap is checked again here: the check at the start was minutes ago.
        if len(db.table("strategies").select("id").eq("user_id", user_id).execute().data) >= MAX_SAVED_STRATEGIES:
            raise _Full()
        strategy_id = created = db.table("strategies").insert({"user_id": user_id, "name": built.spec.name}) \
            .execute().data[0]["id"]
    try:
        return db.table("strategy_versions").insert({
            "strategy_id": strategy_id, "user_id": user_id, "version": number, "spec": spec,
            "rules_text": built.rules_text, "source": source}).execute().data[0]["id"]
    except APIError as e:
        if created:
            db.table("strategies").delete().eq("id", created).eq("user_id", user_id).execute()
        if e.code == quota.UNIQUE_VIOLATION and not created:
            return None
        raise
    except Exception:
        if created:
            db.table("strategies").delete().eq("id", created).eq("user_id", user_id).execute()
        raise


def _unsave(run: dict, user_id: str, version_id: str) -> None:
    db = get_client()
    rows = db.table("strategy_versions").select("strategy_id").eq("id", version_id).eq("user_id", user_id).execute().data
    db.table("strategy_versions").delete().eq("id", version_id).eq("user_id", user_id).execute()
    if rows and not run["strategy_id"]:  # this run made the strategy, so it goes too
        db.table("strategies").delete().eq("id", rows[0]["strategy_id"]).eq("user_id", user_id).execute()


def _run(run_id: str, user_id: str) -> None:
    run = get_client().table("agent_runs").select("*").eq("id", run_id).eq("user_id", user_id).execute().data[0]
    answers = None
    if run["answers"]:
        answers = [Answer(question=q, answer=a) for q, a in zip(run["questions"], run["answers"])]
    current = in_sample = None
    if run["strategy_id"]:
        current, in_sample = _change_context(user_id, run["strategy_id"], run["base_version"])

    held = [answers is None]  # the first call of a new run was reserved by the POST
    deadline = monotonic() + RUN_SECONDS

    def before_call():
        if monotonic() + WORST_CALL_SECONDS > deadline:
            raise _Paused(SLOW_MESSAGE)
        if held[0]:
            held[0] = False
        elif quota.take(user_id, None, 0, reserve_cents()) != "ok":
            raise _Paused()

    try:
        result = run_strategist(get_strategist_llm(), run["idea"], answers=answers, current_spec=current,
                                in_sample=in_sample, before_call=before_call,
                                fallback_llm=get_strategist_fallback_llm())
        usage, tries, outcome = result.usage, result.tries, result.outcome
    except _Paused as e:
        usage, tries, outcome = getattr(e, "usage", ()), len(getattr(e, "usage", ())), \
            Failed("model_error", str(e) or PAUSED_MESSAGE)
    cost = Decimal(str(run["cost_cents"])) + _settle(user_id, usage)
    fields = {"tries": run["tries"] + tries, "cost_cents": str(cost), "step": None}
    if isinstance(outcome, Questions):
        fields |= {"status": "needs_answer", "questions": list(outcome.questions)}
    elif isinstance(outcome, Built):
        if not _update(run_id, user_id, {"step": "checking"}):
            return  # the row was closed meanwhile (stale rule, restart): save nothing, write nothing
        error = STALE_RULES_MESSAGE
        try:
            version_id = _save(run, user_id, outcome)
        except _Full:
            version_id, error = None, FULL_MESSAGE
        if version_id:
            fields |= {"status": "done", "strategy_version_id": version_id}
            if not _update(run_id, user_id, fields):  # closed between the check and now: take the strategy back
                _unsave(run, user_id, version_id)
            return
        quota.refund(user_id, "strategist")
        fields |= {"status": "failed", "error": error}
    elif isinstance(outcome, Unsupported):
        fields |= {"status": "failed", "error": f"We can't test that yet: {outcome.missing}"}
    else:
        quota.refund(user_id, "strategist")  # the run failed, so it does not count toward the day's ideas
        fields |= {"status": "failed", "error": outcome.message}
    _update(run_id, user_id, fields)


def run_job(run_id: str, user_id: str) -> None:
    try:
        _run(run_id, user_id)
    except Exception:
        # A crash keeps its reservation, which errs on the safe side. The user sees a fixed message.
        log.exception("Strategist run %s crashed", run_id)
        try:
            _update(run_id, user_id, {"status": "failed", "error": CRASH_MESSAGE, "step": None})
        except Exception:
            log.exception("Could not mark run %s failed", run_id)
