import logging
import os
import uuid
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Annotated

import yfinance as yf
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from agents.pipeline import generate_thesis
from auth import CurrentUser, get_current_user, require_owner
from db.client import get_client
from ingestion.base import ensure_ticker
from ingestion.daily_price import sync_daily_prices
from ingestion.validate import resolve_ticker
from limits.quota import sweep_running
from routes import backtests, strategies, strategist

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        sweep_running()  # nothing can still be running after a restart
    except Exception:
        logging.exception("Startup sweep failed")
    yield


app = FastAPI(title="Agentum", lifespan=lifespan)
app.include_router(backtests.router)
app.include_router(strategies.router)
app.include_router(strategist.router)


@app.middleware("http")
async def plain_server_error(request: Request, call_next):
    # Added before CORSMiddleware, so it sits inside it: the 500 still gets the CORS headers.
    try:
        return await call_next(request)
    except Exception:
        logging.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse({"detail": "Something went wrong on our side. Please try again."}, status_code=500)


def parse_cors_origins(raw: str) -> list[str]:
    """Never "*": a star entry is dropped. Empty or unset means the local frontend."""
    origins = [o.strip() for o in raw.split(",") if o.strip() and o.strip() != "*"]
    return origins or ["http://localhost:3000"]


CORS_ORIGINS = parse_cors_origins(os.environ.get("CORS_ORIGINS", ""))
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    allow_credentials=False,  # the token is a Bearer header, not a cookie
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/generate/{ticker}", status_code=202)
def trigger_generate(
    ticker: str, background_tasks: BackgroundTasks, _owner: Annotated[CurrentUser, Depends(require_owner)]
):
    """Kick off the Bull/Bear/Judge pipeline for a ticker.

    Runs in the background (ingestion + 3 LLM calls take a while) — the
    dashboard picks up the result via the Supabase Realtime subscription on
    `memos` rather than waiting on this request.
    """
    ticker = ticker.upper()
    background_tasks.add_task(generate_thesis, ticker)
    return {"status": "accepted", "ticker": ticker}


@app.get("/tickers/search")
def search_tickers(
    q: Annotated[str, Query(max_length=50)], _user: Annotated[CurrentUser, Depends(get_current_user)]
):
    """Autocomplete for the Add Position ticker field, backed by Yahoo
    Finance's search — so users pick from real matches instead of typing an
    arbitrary symbol.
    """
    q = q.strip()
    if len(q) < 1:
        return {"results": []}

    try:
        quotes = yf.Search(q, max_results=8).quotes
    except Exception:
        logging.exception("Ticker search failed for query %r", q)
        return {"results": []}

    results = [
        {
            "ticker": quote["symbol"],
            "company_name": quote.get("longname") or quote.get("shortname") or quote["symbol"],
            "exchange": quote.get("exchDisp"),
        }
        for quote in quotes
        if quote.get("quoteType") == "EQUITY" and quote.get("symbol")
    ]
    return {"results": results}


class CreatePosition(BaseModel):
    ticker: str = Field(min_length=1, max_length=15)
    shares: Decimal = Field(gt=0, max_digits=20, decimal_places=8)
    cost_basis: Decimal = Field(gt=0, max_digits=20, decimal_places=8)


@app.post("/positions", status_code=201)
def create_position(body: CreatePosition, user: Annotated[CurrentUser, Depends(get_current_user)]):
    """Add a new position. Ticker is validated live via yfinance rather than
    a maintained exchange symbol list — works for any ticker yfinance covers
    (NASDAQ, NYSE, etc.), not NASDAQ-only.
    """
    ticker = body.ticker.strip().upper()
    is_valid, company_name = resolve_ticker(ticker)
    if not is_valid:
        raise HTTPException(status_code=400, detail=f"Unknown ticker: {ticker!r}")

    ensure_ticker(ticker, company_name=company_name)
    row = (
        get_client()
        .table("positions")
        .insert({"user_id": user.id, "ticker": ticker, "shares": str(body.shares), "cost_basis": str(body.cost_basis)})
        .execute()
    )

    # Fetch prices now so the new row shows a value immediately instead of
    # waiting for the next "Refresh Prices". A failed fetch doesn't undo the
    # add — the next refresh will pick the ticker up.
    try:
        sync_daily_prices(ticker)
    except Exception:
        logging.exception("Initial price sync failed for %s", ticker)

    return row.data[0]


@app.delete("/positions/{position_id}", status_code=204)
def delete_position(position_id: uuid.UUID, user: Annotated[CurrentUser, Depends(get_current_user)]):
    """Remove the signed-in user's position (another user's id gives 404). Its ticker, prices,
    theses and memos are kept — they're shared research history, not owned by the position."""
    deleted = (
        get_client().table("positions").delete().eq("id", str(position_id)).eq("user_id", user.id).execute().data
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Position not found")


@app.post("/prices/sync")
def sync_prices(user: Annotated[CurrentUser, Depends(get_current_user)]):
    """Sync daily closes for every ticker the signed-in user holds."""
    tickers = {
        row["ticker"]
        for row in get_client().table("positions").select("ticker").eq("user_id", user.id).execute().data
    }

    synced: dict[str, int] = {}
    for ticker in tickers:
        try:
            synced[ticker] = sync_daily_prices(ticker)
        except Exception:
            logging.exception("Price sync failed for %s", ticker)
            synced[ticker] = 0

    return {"synced": synced}
