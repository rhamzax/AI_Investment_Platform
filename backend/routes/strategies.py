"""POST /strategies/{id}/versions (edit one number) and /strategies/{id}/change (ask the Strategist)."""
import copy
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from postgrest.exceptions import APIError
from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, StringConstraints

from auth import CurrentUser, get_current_user
from db.client import get_client
from limits import quota
from routes.strategist import start_run
from strategy.describe import describe
from strategy.possible import problems
from strategy.spec import SpecError, parse_spec

router = APIRouter()
STALE_MESSAGE = "Rules changed, reload"


class VersionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base_version: int = Field(ge=1)
    path: Annotated[str, StringConstraints(max_length=200)]
    value: StrictInt | StrictFloat = Field(allow_inf_nan=False)


class ChangeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base_version: int = Field(ge=1)
    request: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


def _latest(strategy_id: UUID, user_id: str) -> dict:
    """The newest version row, or 404 when the strategy is not this user's (or does not exist)."""
    rows = get_client().table("strategy_versions").select("id, version, spec") \
        .eq("strategy_id", str(strategy_id)).eq("user_id", user_id).order("version", desc=True).limit(1).execute().data
    if not rows:
        raise HTTPException(404, "Strategy not found")
    return rows[0]


def _walk(spec: dict, path: str):
    """The container and key of the number a JSON pointer names. 422 unless it names an existing number."""
    if not path.startswith("/") or len(path) < 2:
        raise HTTPException(422, "path must be a JSON pointer such as /sizing/value")
    node, key = spec, None
    parts = [p.replace("~1", "/").replace("~0", "~") for p in path[1:].split("/")]
    for i, part in enumerate(parts):
        if isinstance(node, dict) and part in node:
            key = part
        elif isinstance(node, list) and part.isdecimal() and part == str(int(part)) and int(part) < len(node):
            key = int(part)
        else:
            raise HTTPException(422, "That part of the rules does not exist")
        if i < len(parts) - 1:
            node = node[key]
    return node, key


@router.post("/strategies/{strategy_id}/versions", status_code=201)
def create_version(strategy_id: UUID, body: VersionIn, user: Annotated[CurrentUser, Depends(get_current_user)]):
    latest = _latest(strategy_id, user.id)
    if latest["version"] != body.base_version:
        raise HTTPException(409, STALE_MESSAGE)
    spec = copy.deepcopy(latest["spec"])
    node, key = _walk(spec, body.path)
    old = node[key]
    if isinstance(old, bool) or not isinstance(old, (int, float)):
        raise HTTPException(422, "Only numbers can be changed")
    if old == body.value:
        raise HTTPException(422, "That is already the value")
    node[key] = body.value
    try:
        new = parse_spec(spec)
    except SpecError as e:
        raise HTTPException(422, " ".join(e.problems)) from None
    if dead := problems(new):
        raise HTTPException(422, " ".join(dead))
    stored = new.model_dump(mode="json", exclude_none=True)
    rules_text = describe(new)
    try:
        get_client().table("strategy_versions").insert({
            "strategy_id": str(strategy_id), "user_id": user.id, "version": latest["version"] + 1,
            "spec": stored, "rules_text": rules_text, "source": "edit"}).execute()
    except APIError as e:
        if e.code == quota.UNIQUE_VIOLATION:  # someone saved the same number first
            raise HTTPException(409, STALE_MESSAGE) from None
        raise
    return {"version": latest["version"] + 1, "spec": stored, "rules_text": rules_text}


@router.post("/strategies/{strategy_id}/change", status_code=202)
def change_strategy(strategy_id: UUID, body: ChangeIn, tasks: BackgroundTasks,
                    user: Annotated[CurrentUser, Depends(get_current_user)]):
    if _latest(strategy_id, user.id)["version"] != body.base_version:
        raise HTTPException(409, STALE_MESSAGE)
    return start_run(user.id, "change", body.request, tasks, str(strategy_id), body.base_version)
