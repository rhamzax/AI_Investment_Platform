"""M1-26 comparison rows and M1-23 day-by-day routes. Fake database, sample prices, no network."""
import inspect
import json
import logging
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import auth
from main import app
from market import NoDataError, SampleProvider
from routes import backtests, strategist
from test_m1_routes import ME, OTHER, SPEC, Query, client, db, make_version, sample_prices  # noqa: F401

ROUTES = ("details", "days/{day}", "tickers/AAA")


@pytest.fixture(autouse=True)
def fake_upsert(db, monkeypatch):
    """The shared fake has no upsert: add one that replaces a row with the same key."""
    db.fail_details = False
    real = Query.execute

    def upsert(self, row, on_conflict=None):
        self.op, self.payload, self.key = "upsert", row, on_conflict
        return self

    def execute(self):
        if self.op != "upsert":
            return real(self)
        db.log.append((self.table, "upsert", [(self.key, self.payload[self.key])]))
        if db.fail_details:
            raise RuntimeError("database down")
        rows = db.tables.setdefault(self.table, [])
        rows[:] = [r for r in rows if r[self.key] != self.payload[self.key]]
        rows.append({"created_at": datetime.now(timezone.utc).isoformat(), **json.loads(json.dumps(self.payload))})
        return SimpleNamespace(data=[])

    monkeypatch.setattr(Query, "upsert", upsert, raising=False)
    monkeypatch.setattr(Query, "execute", execute)


def run(client, db, user=ME):
    v = make_version(db, user=user)
    r = client.post("/backtests", json={"strategy_version_id": v["id"]})
    assert r.status_code == 202, r.text
    return r.json()["backtest_id"]


def act_as(user, owner):
    app.dependency_overrides[auth.get_current_user] = lambda: auth.CurrentUser(user, owner)


def url(bid, route, day="2024-03-14"):
    return f"/backtests/{bid}/" + route.format(day=day)


# ---- comparison rows ----

def test_row_has_comparison_and_qqq_on_every_curve_point(client, db, sample_prices):
    run(client, db)
    row = db.tables["backtests"][0]
    assert row["status"] == "done"
    names = [c["name"] for c in row["spy"]["comparison"]]
    assert names == ["Strategy", "SPY", "QQQ"]
    for c in row["spy"]["comparison"]:
        assert c.keys() == {"name", "start", "end", "return", "cagr", "max_drawdown"}
        assert c["start"] == 100000.0 and c["max_drawdown"] <= 0 and isinstance(c["cagr"], float)
    assert all(p.keys() == {"date", "strategy", "spy", "qqq"} for p in row["curve"])
    json.dumps(row)


def test_missing_qqq_still_finishes_without_it(client, db, sample_prices, monkeypatch):
    class NoQQQ(SampleProvider):
        def get_bars(self, ticker, start, end):
            if ticker == "QQQ":
                raise NoDataError("no QQQ")
            return super().get_bars(ticker, start, end)
    monkeypatch.setattr(backtests, "provider", NoQQQ())
    run(client, db)
    row = db.tables["backtests"][0]
    assert row["status"] == "done"
    assert [c["name"] for c in row["spy"]["comparison"]] == ["Strategy", "SPY"]
    assert all(p.keys() == {"date", "strategy", "spy"} for p in row["curve"])


def test_cagr_is_null_when_none_and_drawdown_never_positive():
    from backtest import ComparisonRow
    from decimal import Decimal as D
    c = backtests._comparison(ComparisonRow("QQQ", D("100000.00"), D("110000.00"), D("10.00"), None, D("12.50")))
    assert c == {"name": "QQQ", "start": 100000.0, "end": 110000.0, "return": 0.1, "cagr": None, "max_drawdown": -0.125}


def test_benchmark_left_out_has_plain_text():
    assert backtests.WARNING_TEXT["benchmark_left_out"].endswith("comparison.")
    assert backtests.WARNING_TEXT["benchmark_left_out"] != "Check this result carefully."


# ---- the daily record and its routes ----

def test_job_stores_the_record_and_owner_reads_all_three_routes(client, db, sample_prices):
    act_as(ME, True)
    bid = run(client, db)
    assert db.tables["backtest_details"][0]["backtest_id"] == bid
    d = client.get(url(bid, "details"))
    assert d.status_code == 200 and d.json()["tickers"] == ["AAA"] and len(d.json()["dates"]) > 2000
    day = d.json()["dates"][100]
    got = client.get(url(bid, "days/{day}", day))
    assert got.status_code == 200 and got.json()["date"] == day
    t = client.get(url(bid, "tickers/AAA"))
    assert t.status_code == 200 and t.json()["ticker"] == "AAA"
    assert client.get(url(bid, "tickers/ZZZ")).status_code == 404
    assert client.get(url(bid, "days/{day}", "2024-03-16")).status_code == 404  # a Saturday
    assert client.get(url(bid, "days/{day}", "not-a-date")).status_code == 422
    for table, op, filters in db.log:  # every read or delete on the table is for this user
        if table == "backtest_details" and op in ("select", "delete"):
            assert ("user_id", ME) in filters


@pytest.mark.parametrize("route", ROUTES)
def test_non_owner_reads_their_own_test(client, db, sample_prices, route):
    bid = run(client, db)  # the fixture user is not the owner: M2-5 opened these routes to every signed-in user
    assert client.get(url(bid, route)).status_code == 200


@pytest.mark.parametrize("route", ROUTES)
def test_another_users_test_is_404_like_a_missing_one(client, db, sample_prices, route):
    bid = run(client, db)
    act_as(OTHER, False)  # a non-owner, like every user now
    mine = client.get(url(bid, route))
    missing = client.get(url("00000000-0000-4000-8000-000000000000", route))
    assert mine.status_code == missing.status_code == 404
    assert mine.json() == missing.json() == {"detail": "Test not found"}


def test_a_running_test_is_404(client, db):
    act_as(ME, True)
    bid = db.add("backtests", user_id=ME, status="running", strategy_version_id=make_version(db)["id"])["id"]
    assert client.get(url(bid, "details")).json() == {"detail": "Test not found"}


def test_old_test_without_a_record_says_no_details(client, db):
    act_as(ME, True)
    bid = db.add("backtests", user_id=ME, status="done", strategy_version_id=make_version(db)["id"])["id"]
    for route in ROUTES:
        r = client.get(url(bid, route))
        assert r.status_code == 404 and r.json() == {"detail": "No daily record", "code": "no_details"}


def test_failed_record_save_keeps_the_result(client, db, sample_prices, caplog):
    db.fail_details = True
    with caplog.at_level(logging.ERROR):
        run(client, db)
    assert db.tables["backtests"][0]["status"] == "done" and not db.tables.get("backtest_details")
    assert "Could not save the daily record" in caplog.text


def test_21st_record_removes_only_this_users_oldest(client, db, sample_prices):
    for i in range(20):
        db.tables.setdefault("backtest_details", []).append(
            {"backtest_id": f"old-{i:02d}", "user_id": ME, "created_at": f"2024-01-01T00:00:{i:02d}+00:00"})
    db.tables["backtest_details"].append(
        {"backtest_id": "other-old", "user_id": OTHER, "created_at": "2023-01-01T00:00:00+00:00"})
    bid = run(client, db)
    mine = [r["backtest_id"] for r in db.tables["backtest_details"] if r["user_id"] == ME]
    assert len(mine) == 20 and "old-00" not in mine and bid in mine and "old-01" in mine
    assert [r["backtest_id"] for r in db.tables["backtest_details"] if r["user_id"] == OTHER] == ["other-old"]


def test_a_test_closed_meanwhile_drops_its_record(client, db, sample_prices, monkeypatch):
    real = backtests._save_details

    def save_then_close(bid, user, record):
        ok = real(bid, user, record)
        db.tables["backtests"][0]["status"] = "failed"  # the restart sweep got there first
        return ok
    monkeypatch.setattr(backtests, "_save_details", save_then_close)
    run(client, db)
    assert db.tables["backtests"][0]["status"] == "failed" and not db.tables["backtest_details"]


# ---- agents never see held-out numbers ----

def test_change_context_reads_neither_spy_nor_details(db, monkeypatch):
    v = make_version(db)
    insample = {"total_return": 0.1, "max_drawdown": -0.05, "trades": 40, "win_rate": 0.5, "sharpe": 1.0}
    db.add("backtests", user_id=ME, strategy_version_id=v["id"], status="done", in_sample=insample, warnings=[],
           held_out={"total_return": 0.987654}, spy={"total_return": 0.2, "comparison": []})
    seen = []
    real = Query.select
    monkeypatch.setattr(Query, "select", lambda self, cols="*": (seen.append((self.table, cols)), real(self, cols))[1])
    spec, context = strategist._change_context(ME, v["strategy_id"], 1)
    assert seen == [("strategy_versions", "id, spec"), ("backtests", "in_sample, warnings")]
    assert context is not None and "0.987654" not in json.dumps(str(context))
    assert "backtest_details" not in inspect.getsource(strategist)
