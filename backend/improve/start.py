"""Starting an improve run (by a user or by a "Keep improving" switch) and the daily starter that wakes inside the API process."""
import asyncio
import logging
from datetime import datetime, timedelta
from threading import Thread

from fastapi import HTTPException
from postgrest.exceptions import APIError

from backtest.stretches import parts
from db.client import get_client
from improve import loop
from limits import quota
from routes import backtests as bt
from routes.strategist import reserve_cents

log = logging.getLogger(__name__)

RUNS_PER_DAY = 2  # runs a user starts by hand; keep runs take spend only
KEEP_ROUNDS = 6
START_EVERY = 600  # seconds between wake-ups of the starter
MISSING_TABLE = {"42P01", "PGRST205"}
_missing_logged = False


def _dates(user_id: str, strategy_id: str) -> tuple[str, str, str]:
    """(end, B start, C start). A second run on the same strategy reuses the first run's dates (design section 1)."""
    first = get_client().table("improve_runs").select("end_date, b_start, c_start").eq("user_id", user_id) \
        .eq("strategy_id", strategy_id).order("created_at").limit(1).execute().data
    if first:
        return first[0]["end_date"], first[0]["b_start"], first[0]["c_start"]
    end = bt.last_close_day()
    start = bt._years_back(end, bt.YEARS)
    try:
        spy = bt._get_bars("SPY", start - timedelta(days=bt.WARMUP_DAYS), end)
        _, b, c = parts([x.date for x in spy if start <= x.date <= end])
    except (bt._Failed, ValueError) as e:
        raise HTTPException(503, str(e) if isinstance(e, bt._Failed) else "Not enough price history") from None
    return end.isoformat(), b[0].isoformat(), c[0].isoformat()


def create_run(user_id: str, strategy_id: str, version_id: str, max_rounds: int, keep_id: str | None = None) -> str:
    """The new running row's id. Raises quota.JobRunning (one already running) or HTTPException 429/503.
    The one-running index makes a double start one run."""
    db = get_client()
    end, b_start, c_start = _dates(user_id, strategy_id)
    scored = db.table("improve_runs").select("id, held_out").eq("user_id", user_id).eq("strategy_id", strategy_id).execute().data
    row = {"user_id": user_id, "strategy_id": strategy_id, "base_version_id": version_id, "keep_id": keep_id,
           "status": "running", "end_date": end, "b_start": b_start, "c_start": c_start, "max_rounds": max_rounds,
           "cost_cap_cents": str(loop.COST_CAP_CENTS), "held_out_uses": 1 + sum(r["held_out"] is not None for r in scored)}
    run_id = quota.insert_running("improve_runs", row, user_id, {"stop_reason": "error", "finished_at": quota.now_utc().isoformat()},
                                  age_column="beat_at")
    try:
        taken = quota.take(user_id, None if keep_id else "improve", RUNS_PER_DAY, reserve_cents())
        if taken == "ok":
            quota.refund(user_id, None, reserve_cents())  # that was a check that a call fits: every call reserves its own
    except Exception:
        db.table("improve_runs").delete().eq("id", run_id).eq("user_id", user_id).execute()
        raise
    if taken != "ok":
        db.table("improve_runs").delete().eq("id", run_id).eq("user_id", user_id).execute()
        if taken == "user_limit":
            raise HTTPException(429, f"{RUNS_PER_DAY} improving runs a day")
        raise HTTPException(503, "Improving is paused until tomorrow")
    return run_id


def start_thread(run_id: str, user_id: str) -> None:
    Thread(target=loop.run_job, args=(run_id, user_id), daemon=True, name=f"improve-{run_id}").start()


def start_due() -> int:
    """Start a run for each switch that is on, due, and has none running. One failure never stops the others."""
    global _missing_logged
    db = get_client()
    try:  # shortcut: a system-wide scan of a small table, not a user query
        keeps = db.table("improve_keep").select("*").eq("enabled", True).execute().data
    except APIError as e:
        if e.code not in MISSING_TABLE:
            raise
        if not _missing_logged:
            log.warning("Improve tables are missing, so Keep improving does nothing until the migration is run")
            _missing_logged = True
        return 0
    started = 0
    for k in keeps:
        try:
            if datetime.fromisoformat(k["resume_at"]) > quota.now_utc():
                continue
            version = db.table("strategy_versions").select("id").eq("id", k["base_version_id"]).eq("user_id", k["user_id"]).execute().data
            if not version:
                continue
            try:
                run_id = create_run(k["user_id"], k["strategy_id"], k["base_version_id"], KEEP_ROUNDS, k["id"])
            except quota.JobRunning:
                continue
            except HTTPException:  # the day's spending limit is spent
                loop._keep_update(k["id"], k["user_id"], {"resume_at": loop.next_utc_midnight().isoformat()})
                continue
            start_thread(run_id, k["user_id"])
            started += 1
        except Exception:
            log.exception("Could not start the Keep improving run for switch %s", k.get("id"))
    return started


async def starter() -> None:
    while True:
        await asyncio.sleep(START_EVERY)
        try:
            await asyncio.to_thread(start_due)
        except Exception:
            log.exception("The Keep improving starter failed, it will try again")
