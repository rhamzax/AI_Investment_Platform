"""POST /backtests and the background job that runs one test.

Prices come through PriceProvider, the numbers come from backtest.run_backtest, and the row is written
as the shapes in ai_investment_platform/lib/m1Types.ts. A row never stays `running`: every failure
writes `failed` with a fixed sentence, and the exception goes to the log.
"""
import logging
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from auth import CurrentUser, get_current_user
from backtest import BacktestResult, ComparisonRow, PeriodResult, explain, run_backtest
from db.client import get_client
from limits import quota
from market import MarketDataError, ProviderUnavailableError
from market.shared import provider as shared_provider
from strategy.spec import parse_spec

log = logging.getLogger(__name__)
router = APIRouter()

TESTS_PER_DAY = 50
KEEP_DETAILS = 20  # daily records kept per user (docs/design/M1-23.md)
YEARS = 10
WARMUP_DAYS = 420  # bars before the start, so the indicators are ready on day one
FAILED_MESSAGE = "Test failed, try again"
NEW_YORK = ZoneInfo("America/New_York")

provider = shared_provider  # a name here so tests can swap it

WARNING_TEXT = {
    "too_few_trades": "Fewer than 30 trades, so this result could be down to luck.",
    "open_positions": "Some positions were still open when the test ended.",
    "daily_trading_costs": "This trades every day. A cost of 0.05% on each buy and each sell adds up to about 22% a year.",
    "benchmark_left_out": "A comparison fund had no price on the first day, so it is left out of the comparison.",
}
NEVER_TRIGGERED = ("These rules never triggered on these dates, so nothing was bought. "
                   "This tells you nothing about the idea. Check the buy rule.")


class BacktestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    strategy_version_id: UUID


class _Failed(Exception):
    """A failure whose message is safe to show: built here, never copied from an exception."""


def last_close_day() -> date:
    """The last day whose market close has passed (New York time, 16:00)."""
    local = datetime.now(NEW_YORK)
    return local.date() if local.time() >= time(16, 0) else local.date() - timedelta(days=1)


@router.post("/backtests", status_code=202)
def create_backtest(body: BacktestIn, tasks: BackgroundTasks,
                    user: Annotated[CurrentUser, Depends(get_current_user)]):
    db = get_client()
    version = db.table("strategy_versions").select("id").eq("id", str(body.strategy_version_id)) \
        .eq("user_id", user.id).execute().data
    if not version:
        raise HTTPException(404, "Strategy version not found")
    row = {"user_id": user.id, "strategy_version_id": str(body.strategy_version_id), "status": "running"}
    try:
        backtest_id = quota.insert_running("backtests", row, user.id, {"finished_at": quota.now_utc().isoformat()})
    except quota.JobRunning as e:
        return JSONResponse({"detail": "A test is already running", "backtest_id": e.job_id}, status_code=409)
    try:
        taken = quota.take(user.id, "backtest", TESTS_PER_DAY)
    except Exception:
        db.table("backtests").delete().eq("id", backtest_id).eq("user_id", user.id).execute()
        raise
    if taken != "ok":
        db.table("backtests").delete().eq("id", backtest_id).eq("user_id", user.id).execute()
        raise HTTPException(429, f"{TESTS_PER_DAY} tests a day")
    tasks.add_task(run_job, backtest_id, user.id)
    return JSONResponse({"backtest_id": backtest_id}, status_code=202)


# ---- Day by day (every signed-in user, their own tests only, docs/design/M1-23.md and M2-5) ----

def _record(backtest_id: UUID, user: CurrentUser):
    """(record, spec) for this user's finished test. Someone else's test, a missing one and a running one all give 404."""
    db, bid = get_client(), str(backtest_id)
    test = db.table("backtests").select("strategy_version_id").eq("id", bid).eq("user_id", user.id) \
        .eq("status", "done").execute().data
    if not test:
        raise HTTPException(404, "Test not found")
    row = db.table("backtest_details").select("*").eq("backtest_id", bid).eq("user_id", user.id).execute().data
    if not row or row[0]["format"] != 1:
        return JSONResponse({"detail": "No daily record", "code": "no_details"}, status_code=404)
    version = db.table("strategy_versions").select("spec").eq("id", test[0]["strategy_version_id"]) \
        .eq("user_id", user.id).execute().data
    if not version:
        raise HTTPException(404, "Test not found")
    r = row[0]
    return {"format": r["format"], "days": r["days"], "tickers": r["tickers"], "workings": r["workings"]}, \
        parse_spec(version[0]["spec"])


def _cut(backtest_id: UUID, user: CurrentUser, cut, *args):
    found = _record(backtest_id, user)
    if isinstance(found, JSONResponse):
        return found
    out = cut(*found, *args)
    return out


@router.get("/backtests/{backtest_id}/details")
def get_details(backtest_id: UUID, user: Annotated[CurrentUser, Depends(get_current_user)]):
    return _cut(backtest_id, user, explain.details)


@router.get("/backtests/{backtest_id}/days/{day}")
def get_day(backtest_id: UUID, day: date, user: Annotated[CurrentUser, Depends(get_current_user)]):
    out = _cut(backtest_id, user, explain.day, day.isoformat())
    if out is None:
        raise HTTPException(404, "Not a trading day in this test")
    return out


@router.get("/backtests/{backtest_id}/tickers/{ticker}")
def get_ticker(backtest_id: UUID, ticker: str, user: Annotated[CurrentUser, Depends(get_current_user)]):
    out = _cut(backtest_id, user, explain.ticker, ticker)
    if out is None:
        raise HTTPException(404, "Not in this test")
    return out


# ---- The job ----

def _years_back(end: date, years: int) -> date:
    try:
        return end.replace(year=end.year - years)
    except ValueError:  # 29 February
        return end.replace(year=end.year - years, day=28)


def _get_bars(ticker: str, start: date, end: date):
    try:
        bars = provider.get_bars(ticker, start, end)
    except ProviderUnavailableError:
        raise _Failed("Price data is unavailable right now, try again") from None
    except MarketDataError:
        log.warning("No usable prices for %s", ticker, exc_info=True)
        bars = ()
    if not bars:
        raise _Failed(f"We couldn't get prices for {ticker}, so we can't test this strategy.")
    return bars


def _frac(pct: Decimal) -> float:
    return float(pct / 100)


def _metrics(p: PeriodResult) -> dict:
    # Fractions (0.184 = 18.4%), vs_spy_points in points. No trades or a flat curve gives None, stored as null, never 0.
    return {"total_return": _frac(p.return_pct), "spy_return": _frac(p.spy.return_pct),
            "vs_spy_points": float(p.vs_spy_points), "max_drawdown": -abs(_frac(p.max_drawdown_pct)),
            "trades": p.trades, "win_rate": None if p.win_rate_pct is None else _frac(p.win_rate_pct),
            "sharpe": None if p.sharpe is None else float(p.sharpe)}


def _warning_texts(r: BacktestResult) -> list[str]:
    never_bought = not r.trades and not r.open_positions  # "too few trades" would blame luck for nothing
    return [NEVER_TRIGGERED if never_bought and w == "too_few_trades"
            else WARNING_TEXT.get(w, "Check this result carefully.") for w in r.warnings]


def _comparison(c: ComparisonRow) -> dict:
    # Dollars for start and end, fractions for the rest. cagr is null under a year, never 0.
    return {"name": c.name, "start": float(c.start_value), "end": float(c.end_value), "return": _frac(c.return_pct),
            "cagr": None if c.cagr_pct is None else _frac(c.cagr_pct), "max_drawdown": -abs(_frac(c.max_drawdown_pct))}


def results_row(r: BacktestResult) -> dict:
    extra = [c.name for c in r.comparison[2:]]  # benchmarks kept: their values follow SPY's in each curve point
    return {
        "status": "done", "error": None,
        "start_date": r.in_sample.start.isoformat(), "split_date": r.split_date.isoformat(),
        "end_date": r.held_out.end.isoformat(),
        "in_sample": _metrics(r.in_sample), "held_out": _metrics(r.held_out),
        "spy": {"total_return": _frac(r.spy_return_pct), "comparison": [_comparison(c) for c in r.comparison]},
        "curve": [{"date": d.isoformat(), "strategy": float(s), "spy": float(y),
                   **{n.lower(): float(v) for n, v in zip(extra, rest)}} for d, s, y, *rest in r.curve],
        "trades": [{"ticker": t.ticker, "entry_date": t.buy_date.isoformat(), "exit_date": t.sell_date.isoformat(),
                    "return": _frac(t.return_pct), "reason": t.condition} for t in r.trades]
                  + [{"ticker": t.ticker, "entry_date": t.buy_date.isoformat(), "exit_date": None,
                      "return": _frac(t.return_pct), "reason": ""} for t in r.open_positions],
        "warnings": _warning_texts(r),
        "finished_at": quota.now_utc().isoformat(),
    }


def _benchmarks(first: date, end: date) -> dict:
    """QQQ for the comparison table. If its prices can't be loaded the test finishes without it."""
    try:
        bars = provider.get_bars("QQQ", first, end)
    except MarketDataError:
        log.warning("No QQQ prices, so the test runs without it", exc_info=True)
        return {}
    return {"QQQ": bars} if bars else {}


def _run(backtest_id: str, user_id: str) -> tuple[dict, dict | None]:
    """The row fields and the daily record, from one run."""
    db = get_client()
    row = db.table("backtests").select("strategy_version_id").eq("id", backtest_id).eq("user_id", user_id) \
        .execute().data[0]
    version = db.table("strategy_versions").select("spec").eq("id", row["strategy_version_id"]) \
        .eq("user_id", user_id).execute().data[0]
    spec = parse_spec(version["spec"])
    end = last_close_day()
    start = _years_back(end, YEARS)
    first = start - timedelta(days=WARMUP_DAYS)
    bars = {t: _get_bars(t, first, end) for t in spec.universe}
    spy = _get_bars("SPY", first, end)
    result = run_backtest(spec, bars, spy, start, end, benchmarks=_benchmarks(first, end))
    return results_row(result), result.record


def _save_details(backtest_id: str, user_id: str, record: dict) -> bool:
    """Store the daily record. A failure is logged and the result is still saved without it."""
    try:
        get_client().table("backtest_details").upsert(
            {"backtest_id": backtest_id, "user_id": user_id, "format": record["format"], "days": record["days"],
             "tickers": record["tickers"], "workings": record["workings"]}, on_conflict="backtest_id").execute()
        return True
    except Exception:
        log.exception("Could not save the daily record for backtest %s", backtest_id)
        return False


def _trim_details(user_id: str) -> None:
    """Keep the user's newest KEEP_DETAILS records. The tests and their headline numbers stay."""
    try:
        db = get_client()
        rows = db.table("backtest_details").select("backtest_id").eq("user_id", user_id) \
            .order("created_at", desc=True).execute().data
        for r in rows[KEEP_DETAILS:]:
            db.table("backtest_details").delete().eq("backtest_id", r["backtest_id"]).eq("user_id", user_id).execute()
    except Exception:
        log.exception("Could not trim the daily records for user %s", user_id)


def run_job(backtest_id: str, user_id: str) -> None:
    record = None
    try:
        fields, record = _run(backtest_id, user_id)
    except _Failed as e:
        fields = {"status": "failed", "error": str(e)}
    except Exception:
        log.exception("Backtest %s failed", backtest_id)
        fields = {"status": "failed", "error": FAILED_MESSAGE}
    if fields["status"] == "failed":
        fields["finished_at"] = quota.now_utc().isoformat()
    saved = record is not None and _save_details(backtest_id, user_id, record)
    try:  # status filter: a row the stale rule or the restart sweep already closed is not reopened
        done = get_client().table("backtests").update(fields).eq("id", backtest_id).eq("user_id", user_id) \
            .eq("status", "running").execute().data
        if saved and not done:  # the test was closed meanwhile: drop the record just written
            get_client().table("backtest_details").delete().eq("backtest_id", backtest_id) \
                .eq("user_id", user_id).execute()
        elif saved:
            _trim_details(user_id)
    except Exception:
        log.exception("Could not save backtest %s", backtest_id)
        try:
            get_client().table("backtests").update({"status": "failed", "error": FAILED_MESSAGE,
                                                    "finished_at": quota.now_utc().isoformat()}) \
                .eq("id", backtest_id).eq("user_id", user_id).eq("status", "running").execute()
        except Exception:
            log.exception("Could not mark backtest %s failed", backtest_id)
