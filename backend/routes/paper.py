"""Practice brokerage routes (docs/design/M2-1.md). Every one needs a signed-in user; the service filters by user_id."""
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from auth import CurrentUser, get_current_user
from paper import service
from paper.models import OrderIn

router = APIRouter(prefix="/paper")
User = Annotated[CurrentUser, Depends(get_current_user)]


def _run(fn, *args):
    try:
        return fn(*args)
    except service.PaperError as e:
        raise HTTPException(e.status, e.message) from None


@router.get("/account")
def get_account(user: User):
    return _run(service.account_view, user.id)


@router.get("/account/history")
def get_history(user: User):
    return _run(service.history, user.id)


@router.get("/orders")
def get_orders(user: User):
    return _run(service.list_orders, user.id)


@router.post("/orders", status_code=201)
def post_order(user: User, body: Annotated[dict[str, Any], Body()]):
    try:
        order = OrderIn.model_validate(body)
    except ValidationError as e:  # one plain sentence, not pydantic's list
        first = e.errors()[0]
        field = ".".join(str(p) for p in first["loc"])
        raise HTTPException(422, f"{field}: {first['msg'].removeprefix('Value error, ')}" if field
                            else first["msg"].removeprefix("Value error, ")) from None
    return JSONResponse(_run(service.place_order, user.id, order), status_code=201)


@router.delete("/orders/{order_id}")
def delete_order(order_id: UUID, user: User):
    return _run(service.cancel_order, user.id, str(order_id))
