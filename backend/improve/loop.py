"""M1-28 I5: one improving run (docs/design/M1-28.md sections 2 and 3).

The agent only proposes one change a round. Code checks it, tests it on parts A and B, and keeps or rejects it
(backtest/stretches.py). Part C is never passed to a round: bars are cut at the last day of B before any test.
The request text is written here from code-made pieces. It holds no user text, no earlier model text and no
number from B or C. Nothing here changes the user's strategy: only POST /improve/{id}/decision saves a version.
"""
import copy
import logging
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction
from time import monotonic

from agents.strategist import (WORST_CALL_SECONDS, Built, Failed, Questions, get_strategist_fallback_llm,
                               get_strategist_llm, run_strategist)
from backtest import run_backtest
from backtest.stretches import fragile, keep, neighbours, parts, stretch_scores
from db.client import get_client
from improve.diff import DiffError, one_change
from limits import quota
from routes import backtests as bt
from routes.strategist import _settle, reserve_cents
from strategy.possible import problems
from strategy.spec import CorePositionSpec, SpecError, StrategySpec, parse_spec

log = logging.getLogger(__name__)

MAX_SECONDS = 30 * 60
NO_GAIN_ROUNDS = 3
COST_CAP_CENTS = Decimal(50)
REJECTED_SHOWN = 5
CRASH_MESSAGE = "Something went wrong, run it again"
REQUEST = ("Propose exactly one change that may improve these rules. Do not change the stocks or the schedule. "
           'Reply with kind "spec" and a short reason for the change.')


class _Ended(Exception):
    """A limit or a stop ended the run. `reason` is the stop_reason."""

    def __init__(self, reason: str):
        self.reason = reason


class _Closed(Exception):
    """The row was closed meanwhile (stale rule, restart sweep): write nothing more."""


def next_utc_midnight():
    now = quota.now_utc()
    return (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)


def _flt(x) -> float:
    return float(x) if isinstance(x, Fraction) else x


def _update(run_id: str, user_id: str, fields: dict) -> bool:
    """Only while the row is running. False means nothing was written."""
    return bool(get_client().table("improve_runs").update(fields).eq("id", run_id).eq("user_id", user_id)
                .eq("status", "running").execute().data)


def _request(rejected: list[str]) -> str:
    if not rejected:
        return REQUEST
    return f"{REQUEST} Already tried and rejected: " + " ".join(t[:130] for t in rejected[-REJECTED_SHOWN:])


def _a_numbers(result) -> dict:
    """Part A only, in the Strategist's own shape."""
    p = result.in_sample
    return {"return_pct": p.return_pct, "max_drawdown_pct": p.max_drawdown_pct, "trades": p.trades,
            "win_rate_pct": p.win_rate_pct, "sharpe": p.sharpe}


def _view(result) -> dict:
    s = stretch_scores(result.record)
    return {"a": bt._metrics(result.in_sample), "b": bt._metrics(result.held_out), "dates": s["dates"],
            "scores": [_flt(x) for x in s["strategy"]]}


def _bought_in_b(result, b_start: date) -> bool:
    return any(t.buy_date >= b_start for t in (*result.trades, *result.open_positions))


# ---- fragility: the numbers a change touched ----

def _is_num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _changed_numbers(old, new, path=()) -> list:
    """(path, value) of every number in `new` that is not in `old`. Conditions are matched as a bag, as one_change does."""
    if old is None:
        old = {} if isinstance(new, dict) else [] if isinstance(new, list) else None
    if isinstance(new, dict) and isinstance(old, dict):
        return [x for k, v in new.items() for x in _changed_numbers(old.get(k), v, path + (k,))]
    if isinstance(new, list) and isinstance(old, list):
        left, fresh = list(old), []
        for i, x in enumerate(new):
            left.remove(x) if x in left else fresh.append((i, x))
        pairs = zip(fresh, left) if len(left) == len(fresh) else ((f, None) for f in fresh)
        return [x for (i, v), o in pairs for x in _changed_numbers(o, v, path + (i,))]
    return [(path, new)] if _is_num(new) and (not _is_num(old) or old != new) else []


def _nudged(new: StrategySpec, old: StrategySpec):
    """[(path, value, spec or None)] for the 2 neighbours of each changed number. None: parse_spec or problems refused it."""
    base = new.model_dump(mode="json", exclude_none=True)
    out = []
    for path, x in _changed_numbers(old.model_dump(mode="json", exclude_none=True), base):
        for v in neighbours(x):
            if v == x:
                continue
            d = copy.deepcopy(base)
            node = d
            for p in path[:-1]:
                node = node[p]
            node[path[-1]] = v
            try:
                spec = parse_spec(d)
                spec = spec if isinstance(spec, StrategySpec) and not problems(spec) else None
            except SpecError:
                spec = None
            out.append((".".join(map(str, path)), v, spec))
    return out


# ---- data ----

def load(run: dict, base: StrategySpec):
    """Prices once for the run: (A start, B end, C start, trimmed bars, trimmed SPY, full bars, full SPY)."""
    end = date.fromisoformat(run["end_date"])
    start = bt._years_back(end, bt.YEARS)
    first = start - timedelta(days=bt.WARMUP_DAYS)
    full = {t: bt._get_bars(t, first, end) for t in base.universe}
    spy_full = bt._get_bars("SPY", first, end)
    a, b, c = parts([x.date for x in spy_full if start <= x.date <= end])
    if (b[0].isoformat(), c[0].isoformat()) != (run["b_start"], run["c_start"]):
        raise ValueError("The stored dates no longer match the prices.")
    cut = b[-1]
    trim = lambda bars: tuple(x for x in bars if x.date <= cut)  # C never reaches a round
    return a[0], b, c[0], {t: trim(v) for t, v in full.items()}, trim(spy_full), full, spy_full


def spec_of(version_id: str, user_id: str) -> StrategySpec:
    row = get_client().table("strategy_versions").select("spec").eq("id", version_id).eq("user_id", user_id).execute().data
    spec = parse_spec(row[0]["spec"])
    if isinstance(spec, CorePositionSpec):
        raise ValueError("Improving is not available for this kind of strategy.")
    return spec


def score_c(run: dict, base: StrategySpec, winner: StrategySpec, loaded) -> dict:
    """The one scoring of C: the winner, the original and SPY on the same dates. Never reaches a prompt."""
    a0, b, c0, _, _, full, spy_full = loaded
    end = date.fromisoformat(run["end_date"])
    one = lambda spec: bt._metrics(run_backtest(spec, full, spy_full, a0, end).held_out)
    return {"start": c0.isoformat(), "end": end.isoformat(), "winner": one(winner), "original": one(base)}


def _history(user_id: str, run: dict) -> tuple[int, list[str]]:
    """(candidates tested in this strategy's earlier runs, change texts rejected there, oldest first)."""
    db = get_client()
    runs = db.table("improve_runs").select("id, created_at").eq("user_id", user_id) \
        .eq("strategy_id", run["strategy_id"]).order("created_at").execute().data
    tested, rejected = 0, []
    for r in runs:
        if r["id"] == run["id"]:
            continue
        for x in sorted(db.table("improve_rounds").select("n, status, change_text, after").eq("run_id", r["id"])
                        .eq("user_id", user_id).execute().data, key=lambda x: x["n"]):
            tested += x["after"] is not None
            if x["status"] == "rejected" and x["change_text"]:
                rejected.append(x["change_text"])
    return tested, rejected


def _start_spec(run: dict, user_id: str, base: StrategySpec) -> StrategySpec:
    """A keep run goes on from the last kept round of its switch."""
    if not run["keep_id"]:
        return base
    db = get_client()
    for r in db.table("improve_runs").select("id").eq("user_id", user_id).eq("keep_id", run["keep_id"]) \
            .order("created_at", desc=True).execute().data:
        if r["id"] == run["id"]:
            continue
        kept = [x for x in db.table("improve_rounds").select("n, spec").eq("run_id", r["id"]).eq("user_id", user_id)
                .eq("status", "kept").execute().data]
        if kept:
            return parse_spec(max(kept, key=lambda x: x["n"])["spec"])
    return base


# ---- one round ----

def _judge(built, cur_spec, cur, ctx, tried: int) -> dict:
    """The saved fields of one round, from the Strategist's outcome. Never raises for a bad proposal."""
    a0, b_start, cut, bars, spy = ctx
    if isinstance(built, Failed):
        return {"status": "rejected", "reason_code": built.reason}
    if isinstance(built, Questions):
        return {"status": "rejected", "reason_code": "asked_question"}
    if not isinstance(built, Built) or not isinstance(built.spec, StrategySpec):  # Unsupported lands here
        return {"status": "rejected", "reason_code": "invalid"}
    spec = built.spec.model_copy(update={"name": cur_spec.name})  # the name is not a change
    out = {"spec": spec.model_dump(mode="json", exclude_none=True), "agent_reason": built.reason}
    try:
        change = one_change(cur_spec, spec)
    except DiffError as e:
        return {**out, "status": "rejected", "reason_code": e.reason_code}
    out["change_text"] = change.text
    try:
        result = run_backtest(spec, bars, spy, a0, cut)
        code = "never_trades" if not _bought_in_b(result, b_start) else keep(result.record, cur.record, change.adds_condition, tried)
    except Exception:
        log.exception("Improve candidate could not be tested")
        return {**out, "status": "rejected", "reason_code": "invalid"}
    out |= {"before": _view(cur), "after": _view(result), "result": result, "spec_obj": spec,
            "spy": {"b_return": bt._frac(result.held_out.spy.return_pct), "dates": stretch_scores(result.record)["dates"],
                    "scores": [_flt(x) for x in stretch_scores(result.record)["spy"]]}}
    if code == "kept":
        tests = []
        for where, v, nspec in _nudged(spec, cur_spec):
            row = {"where": where, "value": v, "tested": nspec is not None}
            if nspec is not None:
                try:
                    row["record"] = run_backtest(nspec, bars, spy, a0, cut).record
                except Exception:
                    log.exception("Improve neighbour could not be tested")
                    row["tested"] = False
            tests.append(row)
        out["neighbours"] = [{k: v for k, v in t.items() if k != "record"} for t in tests]
        if fragile([t["record"] for t in tests if t.get("record")], cur.record):
            code = "fragile"
    return {**out, "status": "kept" if code == "kept" else "rejected", "reason_code": code}


def _run(run_id: str, user_id: str) -> None:
    db = get_client()
    run = db.table("improve_runs").select("*").eq("id", run_id).eq("user_id", user_id).execute().data[0]
    base = spec_of(run["base_version_id"], user_id)
    cur_spec = _start_spec(run, user_id, base)
    loaded = load(run, base)
    a0, b, _, bars, spy, _, _ = loaded
    ctx = (a0, b[0], b[-1], bars, spy)
    tried_before, rejected = _history(user_id, run)
    cur = run_backtest(cur_spec, bars, spy, a0, b[-1])
    reserve, cap = reserve_cents(), Decimal(str(run["cost_cap_cents"]))
    llm, fallback = get_strategist_llm(), get_strategist_fallback_llm()
    started, cost, tested, empty, best, reason = monotonic(), Decimal(str(run["cost_cents"])), 0, 0, run["best_round"], "rounds"

    def beat(fields=None):  # also the heartbeat: quota's stale rule reads beat_at
        if not _update(run_id, user_id, {"beat_at": quota.now_utc().isoformat(), **(fields or {})}):
            raise _Closed()

    try:
        for n in range(1, run["max_rounds"] + 1):
            if db.table("improve_runs").select("stop_requested").eq("id", run_id).eq("user_id", user_id) \
                    .execute().data[0]["stop_requested"]:
                raise _Ended("user")
            if monotonic() - started >= MAX_SECONDS:
                raise _Ended("time")
            if cost + reserve > cap:
                raise _Ended("cost")
            beat()
            calls = [0]

            def before_call():
                calls[0] += 1
                beat()
                if monotonic() - started + WORST_CALL_SECONDS > MAX_SECONDS:
                    raise _Ended("time")
                if cost + reserve * calls[0] > cap:
                    raise _Ended("cost")
                if quota.take(user_id, None, 0, reserve) != "ok":
                    raise _Ended("day_limit")

            try:
                res = run_strategist(llm, _request(rejected), current_spec=cur_spec, in_sample=_a_numbers(cur),
                                     before_call=before_call, fallback_llm=fallback)
            except (_Ended, _Closed) as e:
                cost += _settle(user_id, getattr(e, "usage", ()))  # tokens already used by earlier tries of this round
                raise
            spent = _settle(user_id, res.usage)
            cost += spent
            row = _judge(res.outcome, cur_spec, cur, ctx, tried_before + tested + 1)
            beat()
            tested += "result" in row
            result, spec_obj = row.pop("result", None), row.pop("spec_obj", None)
            if row["status"] == "kept":
                cur_spec, cur, best, empty = spec_obj, result, n, 0
            else:
                empty += 1
                if row.get("change_text"):
                    rejected.append(row["change_text"])
            db.table("improve_rounds").insert({"run_id": run_id, "user_id": user_id, "n": n, "cost_cents": str(spent), **row}).execute()
            beat({"cost_cents": str(cost), "best_round": best, "tried_total": tried_before + tested})
            if empty >= NO_GAIN_ROUNDS:
                raise _Ended("no_gain")
    except _Ended as e:
        reason = e.reason
    except _Closed:
        return

    fields = {"status": "stopped" if reason == "user" else "done", "stop_reason": reason, "cost_cents": str(cost),
              "best_round": best, "tried_total": tried_before + tested, "finished_at": quota.now_utc().isoformat()}
    if best and not run["keep_id"] and reason != "user":
        fields |= {"held_out": score_c(run, base, cur_spec, loaded), "held_out_uses": (run["held_out_uses"] or 0) + 1}
    if _update(run_id, user_id, fields) and run["keep_id"]:
        _after_keep_run(run, user_id, reason)


# ---- "Keep improving" bookkeeping ----

def _keep_update(keep_id: str, user_id: str, fields: dict) -> None:
    get_client().table("improve_keep").update({**fields, "updated_at": quota.now_utc().isoformat()}) \
        .eq("id", keep_id).eq("user_id", user_id).execute()


def _after_keep_run(run: dict, user_id: str, reason: str) -> None:
    """Wait for the next UTC day, and switch off when the last runs all found nothing (counted from the runs)."""
    db, keep_id = get_client(), run["keep_id"]
    k = db.table("improve_keep").select("max_empty_runs").eq("id", keep_id).eq("user_id", user_id).execute().data
    _keep_update(keep_id, user_id, {"resume_at": next_utc_midnight().isoformat()})
    if not k:
        return
    last = db.table("improve_runs").select("status, best_round, stop_reason").eq("keep_id", keep_id) \
        .eq("user_id", user_id).order("created_at", desc=True).limit(k[0]["max_empty_runs"]).execute().data
    if len(last) >= k[0]["max_empty_runs"] and all(
            r["status"] == "done" and r["best_round"] is None and r["stop_reason"] not in ("day_limit", "user") for r in last):
        _keep_update(keep_id, user_id, {"enabled": False, "stop_reason": "no_gain"})


def run_job(run_id: str, user_id: str) -> None:
    """Never raises. A crash keeps the finished rounds and ends the run `failed` with a fixed sentence."""
    error, keep_id, off = CRASH_MESSAGE, None, False
    try:
        try:
            _run(run_id, user_id)
            return
        except bt._Failed as e:
            error, off = str(e), True
        except Exception:
            log.exception("Improve run %s crashed", run_id)
        run = get_client().table("improve_runs").select("keep_id").eq("id", run_id).eq("user_id", user_id).execute().data
        keep_id = run[0]["keep_id"] if run else None
        _update(run_id, user_id, {"status": "failed", "stop_reason": "error", "error": error,
                                  "finished_at": quota.now_utc().isoformat()})
        if keep_id:
            _keep_update(keep_id, user_id, {"enabled": False, "stop_reason": "error"} if off
                         else {"resume_at": next_utc_midnight().isoformat()})
    except Exception:
        log.exception("Could not close improve run %s", run_id)
