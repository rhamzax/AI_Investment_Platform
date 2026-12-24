"""M1-12 fix 1: closed rows stay closed, the deadline, overspend, positive drawdown, backtester numbers, the cap, nulls."""
import json
from decimal import Decimal as D
from pathlib import Path
from types import SimpleNamespace

import pytest

from agents.strategist import CALL_ATTEMPTS, CALL_TIMEOUT, InSample, WORST_CALL_SECONDS
from limits import quota
from routes import backtests, strategist
from backtest import run_backtest
from test_backtest import CLOSE_ABOVE_10, HOLD_2, day, flat_spy, make_spec, series
from test_m1_routes import ME, SPEC, FakeLLM, client, db, make_version, use_llm  # noqa: F401 (fixtures)

GOOD = {"kind": "spec", "spec": SPEC}


class HookLLM(FakeLLM):
    """Runs `hook` during the model call, like the world changing while we wait."""
    def __init__(self, hook, *replies):
        super().__init__(*replies)
        self.hook = hook

    def invoke(self, messages):
        self.hook()
        return super().invoke(messages)


def use_hook_llm(monkeypatch, hook, *replies):
    monkeypatch.setattr(strategist, "get_strategist_llm", lambda: HookLLM(hook, *replies))


# ---- 1. a closed row stays closed ----

def test_row_closed_during_the_call_saves_no_strategy(client, db, monkeypatch):
    def close():
        db.tables["agent_runs"][0].update(status="failed", error=quota.STALE_MESSAGE)
    use_hook_llm(monkeypatch, close, GOOD)
    client.post("/strategist/runs", json={"idea": "Buy AAA when oversold, sell when it recovers"})
    run = db.tables["agent_runs"][0]
    assert run["status"] == "failed" and run["error"] == quota.STALE_MESSAGE
    assert not db.tables.get("strategies") and not db.tables.get("strategy_versions")


def test_row_closed_after_the_save_takes_the_strategy_back(client, db, monkeypatch):
    real = strategist._save

    def save_then_close(run, user_id, built):
        out = real(run, user_id, built)
        db.tables["agent_runs"][0].update(status="failed", error=quota.STALE_MESSAGE)
        return out
    monkeypatch.setattr(strategist, "_save", save_then_close)
    use_llm(monkeypatch, GOOD)
    client.post("/strategist/runs", json={"idea": "Buy AAA when oversold, sell when it recovers"})
    assert db.tables["agent_runs"][0]["status"] == "failed"
    assert not db.tables["strategies"] and not db.tables["strategy_versions"]


def test_update_filters_on_running(db):
    row = db.add("agent_runs", user_id=ME, kind="idea", status="failed", idea="a", error="e")
    assert strategist._update(row["id"], ME, {"status": "done"}) is False
    assert db.tables["agent_runs"][0]["status"] == "failed"


# ---- 1. the deadline ----

def test_limits_keep_the_run_under_four_minutes():
    assert (CALL_TIMEOUT, CALL_ATTEMPTS) == (30, 2) and WORST_CALL_SECONDS == 60
    assert 3 * WORST_CALL_SECONDS <= strategist.RUN_SECONDS <= 240  # a call starts only if it can end by then
    assert strategist.RUN_SECONDS < quota.STALE_AFTER.total_seconds()


def test_no_new_try_is_started_past_the_deadline(client, db, monkeypatch):
    bad = {"kind": "spec", "spec": {**SPEC, "extra": 1}}
    llm = use_llm(monkeypatch, bad, bad, bad)
    clock = iter([0, 0, 200])  # deadline set, first try, second try 200 s in: 200 + 60 > 240
    monkeypatch.setattr(strategist, "monotonic", lambda: next(clock))
    client.post("/strategist/runs", json={"idea": "nonsense"})
    run = db.tables["agent_runs"][0]
    assert len(llm.calls) == 1 and run["status"] == "failed" and run["error"] == strategist.SLOW_MESSAGE
    assert not db.tables.get("strategy_versions")


# ---- 2. overspend ----

def test_a_call_over_its_reservation_is_charged_past_the_cap(db):
    usage = [SimpleNamespace(input_tokens=10**9, output_tokens=10**8)]
    cost = strategist._settle(ME, usage)
    reserve = strategist.reserve_cents()
    assert cost > reserve
    assert ("charge_quota", {"p_cents": str(cost - reserve)}) in db.rpc_calls
    assert not [c for c in db.rpc_calls if c[0] == "refund_quota"]


def test_a_cheap_call_is_refunded_not_charged(db):
    strategist._settle(ME, [SimpleNamespace(input_tokens=1, output_tokens=1)])
    assert [c[0] for c in db.rpc_calls] == ["refund_quota"]


def test_charge_function_is_in_schema_and_migration_with_the_same_grants():
    for path in ("db/schema.sql", "db/migrations/002_m1_strategies.sql"):
        text = (Path(__file__).parents[1] / path).read_text()
        assert "function public.charge_quota(p_cents numeric)" in text
        assert "do update set cents = spend_daily.cents + p_cents;" in text  # no cap in the conflict branch
        assert "revoke execute on function public.charge_quota(numeric) from public, anon, authenticated;" in text
        assert "grant execute on function public.charge_quota(numeric) to service_role;" in text


# ---- 3 and 6. what the Strategist is given ----

def test_drawdown_given_to_the_strategist_is_positive_and_nulls_stay_null():
    stored = {"total_return": 0.184, "max_drawdown": -0.123, "trades": 0, "win_rate": None, "sharpe": None}
    got = strategist._in_sample(stored)
    assert got["max_drawdown_pct"] == D("12.3") and got["return_pct"] == D("18.4")
    assert got["win_rate_pct"] is None and got["sharpe"] is None
    InSample(**got)  # and the Strategist accepts it


# ---- 4 and 6. numbers stored from the backtester ----

TRADING = series([(10, 10), (10, 11), (12, 12), (12, 13), (13, 14), (15, 15), (16, 16), (16, 17), (17, 18), (19, 19)])


def test_stored_spy_and_trade_returns_are_the_backtesters():
    r = run_backtest(make_spec(["AAA"], CLOSE_ABOVE_10, HOLD_2), {"AAA": TRADING}, flat_spy(10), day(0), day(9))
    # SPY: 999 shares at 100.05 plus 50.05 cash is 99950.05 on every close, so -0.05% over the whole run.
    assert r.spy_return_pct == D("-0.05")
    # (14.9925 / 12.006 - 1) = 24.875%, (18.9905 / 16.008 - 1) = 18.631%
    assert [t.return_pct for t in r.trades] == [D("24.88"), D("18.63")]
    row = backtests.results_row(r)
    assert row["spy"]["total_return"] == -0.0005  # M1-26: spy also carries "comparison"
    assert [t["return"] for t in row["trades"]] == [0.2488, 0.1863]


def test_missing_sharpe_and_win_rate_are_null():
    quiet = series([(5, 5)] * 10)  # never above 10: no trades, flat curve
    r = run_backtest(make_spec(["AAA"], CLOSE_ABOVE_10, HOLD_2), {"AAA": quiet}, flat_spy(10), day(0), day(9))
    row = backtests.results_row(r)
    for period in (row["in_sample"], row["held_out"]):
        assert period["win_rate"] is None and period["sharpe"] is None and period["trades"] == 0
    json.dumps(row)


# ---- 5. the cap at the moment of saving ----

def fill_up(db, n=24):
    for _ in range(n):
        db.add("strategies", user_id=ME, name="s")


def test_cap_is_checked_again_when_saving(client, db, monkeypatch):
    fill_up(db)  # 24: the check at the start passes
    use_hook_llm(monkeypatch, lambda: db.add("strategies", user_id=ME, name="late"), GOOD)
    r = client.post("/strategist/runs", json={"idea": "Buy AAA when oversold, sell when it recovers"})
    assert r.status_code == 202
    run = db.tables["agent_runs"][0]
    assert run["status"] == "failed" and run["error"] == strategist.FULL_MESSAGE
    assert not db.tables.get("strategy_versions") and len(db.tables["strategies"]) == 25
    assert any(n == "refund_quota" and p["p_kind"] == "strategist" for n, p in db.rpc_calls)


def test_cap_is_checked_when_saving_after_answers(client, db, monkeypatch):
    fill_up(db, 25)
    run = db.add("agent_runs", user_id=ME, kind="idea", status="needs_answer", idea="a", questions=["Which?"])
    use_llm(monkeypatch, GOOD)
    assert client.post(f"/strategist/runs/{run['id']}/answers", json={"answers": ["AAA"]}).status_code == 202
    got = db.tables["agent_runs"][0]
    assert got["status"] == "failed" and got["error"] == strategist.FULL_MESSAGE
    assert not db.tables.get("strategy_versions")


def test_a_change_to_a_saved_strategy_is_not_blocked_by_the_cap(client, db, monkeypatch):
    v = make_version(db)
    fill_up(db, 24)  # 25 in all
    use_llm(monkeypatch, {"kind": "spec", "spec": {**SPEC, "name": "Changed"}})
    client.post(f"/strategies/{v['strategy_id']}/change", json={"base_version": 1, "request": "tweak it"})
    assert db.tables["agent_runs"][0]["status"] == "done"
