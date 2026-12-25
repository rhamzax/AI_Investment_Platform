"""Daily limits and the one-running-job rule. The counting is done by SQL (take_quota), not here."""
import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from postgrest.exceptions import APIError

from db.client import get_client

log = logging.getLogger(__name__)

STALE_AFTER = timedelta(minutes=5)
STALE_MESSAGE = "That run took too long, run it again"
RESTART_MESSAGE = "Server restarted, run it again"
UNIQUE_VIOLATION = "23505"
NO_LIMIT = 1_000_000_000


class JobRunning(Exception):
    def __init__(self, job_id: str):
        self.job_id = job_id


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def unlimited(user_id: str) -> bool:
    """True for an account Hamza has freed from the per-account limits (app_metadata.no_limits, which only the
    secret key can write). The shared daily spend cap still holds. A failed lookup keeps the limit."""
    try:
        user = get_client().auth.admin.get_user_by_id(user_id).user
        return user.app_metadata.get("no_limits") is True
    except Exception:
        log.warning("Could not check whether an account has limits", exc_info=True)
        return False


def take(user_id: str, kind: str | None, limit: int, cents: Decimal = Decimal(0)) -> str:
    """'ok', 'user_limit' or 'spend_limit'. kind None reserves spend only."""
    result = _take(user_id, kind, limit, cents)
    if result == "user_limit" and unlimited(user_id):
        result = _take(user_id, kind, NO_LIMIT, cents)  # still counted, so the pages show what was used
    return result


def _take(user_id: str, kind: str | None, limit: int, cents: Decimal) -> str:
    result = get_client().rpc("take_quota", {"p_user": user_id, "p_kind": kind, "p_limit": limit,
                                             "p_cents": str(cents)}).execute().data
    if result not in ("ok", "user_limit", "spend_limit"):
        raise RuntimeError("take_quota returned an unexpected value")
    return result


def refund(user_id: str, kind: str | None, cents: Decimal = Decimal(0)) -> None:
    """kind None gives back spend only, cents 0 gives back the count only."""
    get_client().rpc("refund_quota", {"p_user": user_id, "p_kind": kind, "p_cents": str(cents)}).execute()


def charge(cents: Decimal) -> None:
    """Add spend that already happened, even past the daily cap."""
    get_client().rpc("charge_quota", {"p_cents": str(cents)}).execute()


def insert_running(table: str, row: dict, user_id: str, stale_update: dict, age_column: str = "created_at") -> str:
    """Insert a running job. A second one raises JobRunning(id of the first), unless the first is older
    than 5 minutes: that one is marked failed with `stale_update` and the insert is tried again.
    `age_column` is what "older" reads: a long job passes the heartbeat column it updates, so it is not called stale."""
    db = get_client()
    for _ in range(3):
        try:
            return db.table(table).insert(row).execute().data[0]["id"]
        except APIError as e:
            if e.code != UNIQUE_VIOLATION:
                raise
        running = db.table(table).select(f"id, {age_column}").eq("user_id", user_id).eq("status", "running").execute().data
        if not running:
            continue  # it finished between our insert and our read
        if now_utc() - datetime.fromisoformat(running[0][age_column]) <= STALE_AFTER:
            raise JobRunning(running[0]["id"])
        db.table(table).update({"status": "failed", "error": STALE_MESSAGE, **stale_update}) \
            .eq("id", running[0]["id"]).eq("user_id", user_id).eq("status", "running").execute()
    raise RuntimeError("Could not start the job")


def sweep_running() -> None:
    """Server start: nothing can still be running. shortcut: assumes one uvicorn worker, move to a lease column if we add workers."""
    db = get_client()
    # A system-wide sweep, not a user query, so it has no user_id filter.
    db.table("backtests").update({"status": "failed", "error": RESTART_MESSAGE,
                                  "finished_at": now_utc().isoformat()}).eq("status", "running").execute()
    db.table("agent_runs").update({"status": "failed", "error": RESTART_MESSAGE}).eq("status", "running").execute()
    # Rounds already saved stay. A "Keep improving" switch (improve_keep) is not touched: it starts a new run by itself.
    db.table("improve_runs").update({"status": "failed", "stop_reason": "error", "error": RESTART_MESSAGE,
                                     "finished_at": now_utc().isoformat()}).eq("status", "running").execute()
