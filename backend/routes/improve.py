"""Routes for the improving loop (docs/design/M1-28.md sections 6 and 7A). Every query filters by the signed-in user.

The frontend reads improve_runs and improve_rounds through Supabase. Only POST /improve/{id}/decision can save a version.
"""
import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import JSONResponse
from postgrest.exceptions import APIError
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from auth import CurrentUser, get_current_user
from db.client import get_client
from improve import loop, start
from limits import quota
from routes import backtests as bt
from strategy.describe import describe
from strategy.possible import problems
from strategy.spec import CorePositionSpec, SpecError, parse_spec

log = logging.getLogger(__name__)
router = APIRouter()

User = Annotated[CurrentUser, Depends(get_current_user)]


class ImproveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    max_rounds: int = Field(6, ge=1, le=8)


class KeepIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)


class DecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    accept: StrictBool


def _version(user_id: str, strategy_id: UUID, number: int) -> dict:
    """This user's version, tested and improvable, or 404 / 409."""
    db = get_client()
    rows = db.table("strategy_versions").select("id, spec").eq("strategy_id", str(strategy_id)) \
        .eq("version", number).eq("user_id", user_id).execute().data
    if not rows:
        raise HTTPException(404, "Strategy version not found")
    try:
        if isinstance(parse_spec(rows[0]["spec"]), CorePositionSpec):
            raise HTTPException(409, "Improving is not available for this kind of strategy")
    except SpecError:
        raise HTTPException(409, "This version can't be improved") from None
    done = db.table("backtests").select("id").eq("strategy_version_id", rows[0]["id"]).eq("user_id", user_id) \
        .eq("status", "done").limit(1).execute().data
    if not done:
        raise HTTPException(409, "Test this version first")
    return rows[0]


def _own(table: str, row_id: UUID, user_id: str) -> dict:
    rows = get_client().table(table).select("*").eq("id", str(row_id)).eq("user_id", user_id).execute().data
    if not rows:
        raise HTTPException(404, "Not found")
    return rows[0]


@router.post("/strategies/{strategy_id}/improve", status_code=202)
def start_improve(strategy_id: UUID, body: ImproveIn, tasks: BackgroundTasks, user: User):
    version = _version(user.id, strategy_id, body.version)
    try:
        run_id = start.create_run(user.id, str(strategy_id), version["id"], body.max_rounds)
    except quota.JobRunning as e:
        return JSONResponse({"detail": "A loop is already running", "improve_run_id": e.job_id}, status_code=409)
    tasks.add_task(loop.run_job, run_id, user.id)
    return JSONResponse({"improve_run_id": run_id}, status_code=202)


@router.post("/improve/{run_id}/stop", status_code=202)
def stop(run_id: UUID, user: User):
    run = _own("improve_runs", run_id, user.id)
    if run["status"] == "running":  # idempotent: setting it twice is the same as once
        get_client().table("improve_runs").update({"stop_requested": True}).eq("id", str(run_id)) \
            .eq("user_id", user.id).eq("status", "running").execute()
    return JSONResponse({"status": run["status"]}, status_code=202)


@router.post("/improve/{run_id}/decision")
def decide(run_id: UUID, body: DecisionIn, user: User):
    db = get_client()
    run = _own("improve_runs", run_id, user.id)
    if run["status"] != "done" or run["best_round"] is None or run["keep_id"] or run["decision"]:
        raise HTTPException(409, "There is nothing to decide, or it is already decided")
    word = "accepted" if body.accept else "rejected"
    # decision is null in the filter: of two requests, only the one that changes the row goes on
    claimed = db.table("improve_runs").update({"decision": word}).eq("id", str(run_id)).eq("user_id", user.id) \
        .eq("status", "done").is_("decision", "null").execute().data
    if not claimed:
        raise HTTPException(409, "There is nothing to decide, or it is already decided")
    if not body.accept:
        return {"decision": "rejected"}
    try:
        version_id = _save_version(run, user.id)
    except Exception as e:
        db.table("improve_runs").update({"decision": None}).eq("id", str(run_id)).eq("user_id", user.id).execute()
        if isinstance(e, HTTPException):
            raise
        log.exception("Could not save the improved version for run %s", run_id)
        raise HTTPException(500, "Could not save the new version, try again") from None
    return JSONResponse({"strategy_version_id": version_id}, status_code=201)


def _save_version(run: dict, user_id: str) -> str:
    """The winning round's spec as version latest+1. It is checked again: it came from a model."""
    db = get_client()
    rounds = db.table("improve_rounds").select("spec").eq("run_id", run["id"]).eq("user_id", user_id) \
        .eq("n", run["best_round"]).eq("status", "kept").execute().data
    if not rounds:
        raise HTTPException(409, "The winning round is missing")
    try:
        spec = parse_spec(rounds[0]["spec"])
        if isinstance(spec, CorePositionSpec) or problems(spec):
            raise SpecError(["not a testable strategy"])
    except SpecError:
        raise HTTPException(409, "The winning rules no longer pass the checks") from None
    latest = db.table("strategy_versions").select("version").eq("strategy_id", run["strategy_id"]).eq("user_id", user_id) \
        .order("version", desc=True).limit(1).execute().data
    try:
        version_id = db.table("strategy_versions").insert({
            "strategy_id": run["strategy_id"], "user_id": user_id, "version": (latest[0]["version"] if latest else 0) + 1,
            "spec": spec.model_dump(mode="json", exclude_none=True), "rules_text": describe(spec),
            "source": "improve"}).execute().data[0]["id"]
    except APIError as e:
        if e.code == quota.UNIQUE_VIOLATION:  # the user saved another version at the same moment
            raise HTTPException(409, "The strategy changed while we worked. Try again.") from None
        raise
    db.table("improve_runs").update({"new_version_id": version_id}).eq("id", run["id"]).eq("user_id", user_id).execute()
    return version_id


@router.post("/improve/{run_id}/held-out")
def score_held_out(run_id: UUID, user: User):
    """Part C for a finished run, on request. It is scored once; the use is counted once."""
    run = _own("improve_runs", run_id, user.id)
    if run["status"] != "done" or run["best_round"] is None:
        raise HTTPException(409, "There is no winner to score")
    if run["held_out"] is not None:
        return {"held_out": run["held_out"], "held_out_uses": run["held_out_uses"]}
    db = get_client()
    try:
        base = loop.spec_of(run["base_version_id"], user.id)
        win = db.table("improve_rounds").select("spec").eq("run_id", run["id"]).eq("user_id", user.id) \
            .eq("n", run["best_round"]).execute().data
        held = loop.score_c(run, base, parse_spec(win[0]["spec"]), loop.load(run, base))
    except bt._Failed as e:
        raise HTTPException(503, str(e)) from None
    except Exception:
        log.exception("Could not score part C for run %s", run_id)
        raise HTTPException(500, "Could not score the last dates, try again") from None
    uses = (run["held_out_uses"] or 0) + 1
    won = db.table("improve_runs").update({"held_out": held, "held_out_uses": uses}).eq("id", str(run_id)) \
        .eq("user_id", user.id).is_("held_out", "null").execute().data
    if not won:  # another request scored it first, and counted it
        run = _own("improve_runs", run_id, user.id)
        return {"held_out": run["held_out"], "held_out_uses": run["held_out_uses"]}
    return {"held_out": held, "held_out_uses": uses}


# ---- "Keep improving" ----

@router.post("/strategies/{strategy_id}/improve/keep", status_code=202)
def start_keep(strategy_id: UUID, body: KeepIn, tasks: BackgroundTasks, user: User):
    version = _version(user.id, strategy_id, body.version)
    db = get_client()
    try:
        keep_id = db.table("improve_keep").insert({"user_id": user.id, "strategy_id": str(strategy_id),
                                                   "base_version_id": version["id"]}).execute().data[0]["id"]
    except APIError as e:
        if e.code != quota.UNIQUE_VIOLATION:
            raise
        on = db.table("improve_keep").select("id").eq("user_id", user.id).eq("enabled", True).execute().data
        return JSONResponse({"detail": "Keep improving is already on", "keep_id": on[0]["id"] if on else None}, status_code=409)
    run_id = None
    try:  # the first run starts now. If it can't (a run is going, or today's limit), the daily starter picks it up
        run_id = start.create_run(user.id, str(strategy_id), version["id"], start.KEEP_ROUNDS, keep_id)
        tasks.add_task(loop.run_job, run_id, user.id)
    except (quota.JobRunning, HTTPException):
        pass
    return JSONResponse({"keep_id": keep_id, "improve_run_id": run_id}, status_code=202)


@router.post("/improve/keep/{keep_id}/stop", status_code=202)
def stop_keep(keep_id: UUID, user: User):
    _own("improve_keep", keep_id, user.id)
    db = get_client()
    db.table("improve_keep").update({"enabled": False, "stop_reason": "user", "updated_at": quota.now_utc().isoformat()}) \
        .eq("id", str(keep_id)).eq("user_id", user.id).eq("enabled", True).execute()
    db.table("improve_runs").update({"stop_requested": True}).eq("keep_id", str(keep_id)).eq("user_id", user.id) \
        .eq("status", "running").execute()
    return JSONResponse({"status": "off"}, status_code=202)
