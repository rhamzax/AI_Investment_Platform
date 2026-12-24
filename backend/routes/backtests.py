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
from backtest import BacktestResult, PeriodResult, run_backtest
from db.client import get_client
from limits import quota
from market import CachedProvider, MarketDataError, ProviderUnavailableError
from market.yfinance_provider import YFinanceProvider
from strategy.spec import parse_spec

log = logging.getLogger(__name__)
router = APIRouter()

TESTS_PER_DAY = 50
YEARS = 10
WARMUP_DAYS = 420  # bars before the start, so the indicators are ready on day one
FAILED_MESSAGE = "Test failed, try again"
NEW_YORK = ZoneInfo("America/New_York")

# One provider for the life of the process, so its cache is kept between tests.
# prices_daily keeps a day's downloads over a restart (see market/cached.py).
provider = CachedProvider(YFinanceProvider(), table=lambda: get_client().table("prices_daily"))

WARNING_TEXT = {
    "too_few_trades": "Fewer than 30 trades, so this result could be down to luck.",
    "open_positions": "Some positions were still open when the test ended.",
    "daily_trading_costs": "This trades every day. A cost of 0.05% on each buy and each sell adds up to about 22% a year.",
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


def results_row(r: BacktestResult) -> dict:
    return {
        "status": "done", "error": None,
        "start_date": r.in_sample.start.isoformat(), "split_date": r.split_date.isoformat(),
        "end_date": r.held_out.end.isoformat(),
        "in_sample": _metrics(r.in_sample), "held_out": _metrics(r.held_out),
        "spy": {"total_return": _frac(r.spy_return_pct)},
        "curve": [{"date": d.isoformat(), "strategy": float(s), "spy": float(y)} for d, s, y in r.curve],
        "trades": [{"ticker": t.ticker, "entry_date": t.buy_date.isoformat(), "exit_date": t.sell_date.isoformat(),
                    "return": _frac(t.return_pct), "reason": t.condition} for t in r.trades]
                  + [{"ticker": t.ticker, "entry_date": t.buy_date.isoformat(), "exit_date": None,
                      "return": _frac(t.return_pct), "reason": ""} for t in r.open_positions],
        "warnings": _warning_texts(r),
        "finished_at": quota.now_utc().isoformat(),
    }


def _run(backtest_id: str, user_id: str) -> dict:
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
    return results_row(run_backtest(spec, bars, spy, start, end))


def run_job(backtest_id: str, user_id: str) -> None:
    try:
        fields = _run(backtest_id, user_id)
    except _Failed as e:
        fields = {"status": "failed", "error": str(e)}
    except Exception:
        log.exception("Backtest %s failed", backtest_id)
        fields = {"status": "failed", "error": FAILED_MESSAGE}
    if fields["status"] == "failed":
        fields["finished_at"] = quota.now_utc().isoformat()
    try:  # status filter: a row the stale rule or the restart sweep already closed is not reopened
        get_client().table("backtests").update(fields).eq("id", backtest_id).eq("user_id", user_id) \
            .eq("status", "running").execute()
    except Exception:
        log.exception("Could not save backtest %s", backtest_id)
        try:
            get_client().table("backtests").update({"status": "failed", "error": FAILED_MESSAGE,
                                                    "finished_at": quota.now_utc().isoformat()}) \
                .eq("id", backtest_id).eq("user_id", user_id).eq("status", "running").execute()
        except Exception:
            log.exception("Could not mark backtest %s failed", backtest_id)
