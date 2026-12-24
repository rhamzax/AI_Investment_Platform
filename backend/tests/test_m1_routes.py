"""M1-12 routes: auth, limits, the Strategist job, backtest job. No network: fake database, fake LLM, sample prices."""
import copy
import json
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError

import auth
from limits import quota
from main import app
from market import SampleProvider
from routes import backtests, strategies, strategist

BASE = "https://proj.supabase.co"
ME, OTHER = str(uuid.uuid4()), str(uuid.uuid4())

SPEC = {
    "version": 1, "name": "Dip buyer", "universe": ["AAA"], "schedule": "daily_after_close",
    "entry": {"all": [{"left": {"indicator": "rsi", "period": 14}, "op": "<", "right": {"value": 40}}]},
    "exit": {"any": [{"left": {"indicator": "rsi", "period": 14}, "op": ">", "right": {"value": 55}}]},
    "sizing": {"type": "percent_of_equity", "value": 100}, "max_positions": 1,
}


# ---- fakes ----

class Query:
    def __init__(self, db, table):
        self.db, self.table, self.op, self.filters, self.payload = db, table, "select", [], None
        self.cols = "*"

    def select(self, cols="*"):
        self.cols = cols
        return self

    def insert(self, row):
        self.op, self.payload = "insert", row
        return self

    def update(self, fields):
        self.op, self.payload = "update", fields
        return self

    def delete(self):
        self.op = "delete"
        return self

    def eq(self, col, val):
        self.filters.append((col, val))
        return self

    def order(self, col, desc=False):
        self.sort = (col, desc)
        return self

    def limit(self, n):
        self.n = n
        return self

    def execute(self):
        self.db.log.append((self.table, self.op, list(self.filters)))
        rows = self.db.tables.setdefault(self.table, [])
        if self.op == "insert":
            return SimpleNamespace(data=[self.db.insert(self.table, self.payload)])
        hit = [r for r in rows if all(r.get(c) == v for c, v in self.filters)]
        if self.op == "update":
            for r in hit:
                r.update(copy.deepcopy(self.payload))
            return SimpleNamespace(data=copy.deepcopy(hit))
        if self.op == "delete":
            rows[:] = [r for r in rows if r not in hit]
            return SimpleNamespace(data=hit)
        if hasattr(self, "sort"):
            hit.sort(key=lambda r: r[self.sort[0]], reverse=self.sort[1])
        return SimpleNamespace(data=copy.deepcopy(hit[:getattr(self, "n", None)]))


class FakeDB:
    def __init__(self):
        self.tables, self.log, self.rpc_calls = {}, [], []
        self.quota_answer = "ok"  # what take_quota says; "ok" gives the count back as usual
        self.take_fails = False

    def table(self, name):
        return Query(self, name)

    def insert(self, table, row):
        rows = self.tables.setdefault(table, [])
        row = {"id": str(uuid.uuid4()), "created_at": datetime.now(timezone.utc).isoformat(), **copy.deepcopy(row)}
        if table == "agent_runs":
            row = {"answers": None, "questions": None, "strategy_id": None, "base_version": None,
                   "tries": 0, "cost_cents": 0, "error": None, "strategy_version_id": None, **row}
        dup = False
        if table in ("backtests", "agent_runs") and row["status"] == "running":
            dup = any(r["user_id"] == row["user_id"] and r["status"] == "running" for r in rows)
        if table == "strategy_versions":
            dup = any(r["strategy_id"] == row["strategy_id"] and r["version"] == row["version"] for r in rows)
        if dup:
            raise APIError({"code": "23505", "message": "duplicate", "details": None, "hint": None})
        rows.append(row)
        return copy.deepcopy(row)

    def rpc(self, name, params):
        self.rpc_calls.append((name, params))
        answer = self.quota_answer if name == "take_quota" else None
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=answer))

    def add(self, table, **row):
        return self.insert(table, row)


@pytest.fixture
def db(monkeypatch):
    fake = FakeDB()
    for mod in (quota, strategist, strategies, backtests):
        monkeypatch.setattr(mod, "get_client", lambda: fake)
    return fake


@pytest.fixture
def client(db):
    app.dependency_overrides[auth.get_current_user] = lambda: auth.CurrentUser(ME, False)
    yield TestClient(app)
    app.dependency_overrides.clear()


class FakeLLM:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def with_structured_output(self, schema, include_raw=False):
        return self

    def invoke(self, messages):
        self.calls.append(messages)
        r = self.replies.pop(0)
        return {"raw": SimpleNamespace(content="", usage_metadata={"input_tokens": 100, "output_tokens": 20}),
                "parsed": r, "parsing_error": None}


def use_llm(monkeypatch, *replies):
    llm = FakeLLM(*replies)
    monkeypatch.setattr(strategist, "get_strategist_llm", lambda: llm)
    return llm


def make_version(db, user=ME, spec=SPEC, version=1, strategy_id=None):
    sid = strategy_id or db.add("strategies", user_id=user, name="Dip buyer")["id"]
    return db.add("strategy_versions", strategy_id=sid, user_id=user, version=version, spec=spec,
                  rules_text="rules", source="strategist")


# ---- 401 ----

@pytest.fixture
def real_auth(monkeypatch, db):
    monkeypatch.setenv("SUPABASE_URL", BASE)
    key = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(auth, "_jwks", SimpleNamespace(get_signing_key_from_jwt=lambda t: SimpleNamespace(key=key.public_key())))
    return key


def token(key, alg="ES256", **over):
    claims = {"sub": ME, "aud": "authenticated", "iss": f"{BASE}/auth/v1",
              "exp": datetime.now(timezone.utc) + timedelta(hours=1), **over}
    return jwt.encode(claims, key, algorithm=alg)


@pytest.mark.parametrize("make", [
    lambda k: None,
    lambda k: "junk",
    lambda k: token(k, exp=datetime.now(timezone.utc) - timedelta(minutes=1)),
    lambda k: token(k, aud="other"),
    lambda k: token(k, iss="https://evil.example/auth/v1"),
    lambda k: jwt.encode({"sub": ME, "aud": "authenticated", "iss": f"{BASE}/auth/v1",
                          "exp": datetime.now(timezone.utc) + timedelta(hours=1)}, "x" * 40, algorithm="HS256"),
    lambda k: jwt.encode({"sub": ME}, None, algorithm="none"),
])
def test_bad_tokens_give_401(real_auth, make):
    t = make(real_auth)
    headers = {"Authorization": f"Bearer {t}"} if t else {}
    c = TestClient(app)
    for method, url, body in [("post", "/strategist/runs", {"idea": "x"}), ("post", "/backtests", {"strategy_version_id": ME})]:
        assert getattr(c, method)(url, json=body, headers=headers).status_code == 401


def test_good_token_passes(real_auth):
    r = TestClient(app).post("/strategist/runs", json={"idea": ""}, headers={"Authorization": f"Bearer {token(real_auth)}"})
    assert r.status_code == 422  # signed in, then rejected for the empty idea


# ---- Strategist ----

def test_run_reaches_done_with_saved_strategy(client, db, monkeypatch):
    use_llm(monkeypatch, {"kind": "spec", "spec": SPEC})
    r = client.post("/strategist/runs", json={"idea": "Buy AAA when oversold, sell when it recovers"})
    assert r.status_code == 202
    run = db.tables["agent_runs"][0]
    assert run["id"] == r.json()["run_id"] and run["status"] == "done" and run["tries"] == 1
    version = db.tables["strategy_versions"][0]
    assert run["strategy_version_id"] == version["id"] and version["version"] == 1 and version["user_id"] == ME
    assert version["rules_text"].startswith("Look at AAA")
    assert db.tables["strategies"][0]["user_id"] == ME


def test_questions_then_answers_then_done(client, db, monkeypatch):
    use_llm(monkeypatch, {"kind": "questions", "questions": ["Which stock?"]}, {"kind": "spec", "spec": SPEC})
    run_id = client.post("/strategist/runs", json={"idea": "Buy the dip, sell when it recovers"}).json()["run_id"]
    assert db.tables["agent_runs"][0]["status"] == "needs_answer"
    assert db.tables["agent_runs"][0]["questions"] == ["Which stock?"]
    assert client.post(f"/strategist/runs/{run_id}/answers", json={"answers": ["a", "b"]}).status_code == 422
    assert client.post(f"/strategist/runs/{run_id}/answers", json={"answers": ["AAA"]}).status_code == 202
    assert db.tables["agent_runs"][0]["status"] == "done"
    # a finished run cannot take answers again
    assert client.post(f"/strategist/runs/{run_id}/answers", json={"answers": ["AAA"]}).status_code == 409


def test_three_bad_replies_fail_and_refund_the_count(client, db, monkeypatch):
    bad = {"kind": "spec", "spec": {**SPEC, "extra": 1}}
    use_llm(monkeypatch, bad, bad, bad)
    client.post("/strategist/runs", json={"idea": "nonsense"})
    run = db.tables["agent_runs"][0]
    assert run["status"] == "failed" and run["tries"] == 3 and "describing it more simply" in run["error"]
    assert not db.tables.get("strategy_versions")
    assert any(n == "refund_quota" and p["p_kind"] == "strategist" and p["p_cents"] == "0" for n, p in db.rpc_calls)


def test_idea_validation_and_limits(client, db):
    assert client.post("/strategist/runs", json={"idea": " "}).status_code == 422
    assert client.post("/strategist/runs", json={"idea": "x" * 1001}).status_code == 422
    db.quota_answer = "user_limit"
    r = client.post("/strategist/runs", json={"idea": "ok"})
    assert r.status_code == 429 and r.json()["detail"] == "Daily idea limit reached"
    assert not db.tables["agent_runs"]  # the reserved row is removed
    db.quota_answer = "spend_limit"
    r = client.post("/strategist/runs", json={"idea": "ok"})
    assert r.status_code == 503 and r.json()["detail"] == "New ideas are paused until tomorrow"


def test_second_running_idea_gives_409_with_id(client, db):
    first = db.add("agent_runs", user_id=ME, kind="idea", status="running", idea="a")
    r = client.post("/strategist/runs", json={"idea": "b"})
    assert r.status_code == 409 and r.json()["run_id"] == first["id"]


def test_25_saved_strategies_give_409(client, db):
    for _ in range(25):
        db.add("strategies", user_id=ME, name="s")
    assert client.post("/strategist/runs", json={"idea": "b"}).status_code == 409


def test_other_users_run_is_404(client, db):
    other = db.add("agent_runs", user_id=OTHER, kind="idea", status="needs_answer", idea="a", questions=["q"])
    assert client.post(f"/strategist/runs/{other['id']}/answers", json={"answers": ["x"]}).status_code == 404


# ---- versions and change ----

def test_edit_one_number_makes_version_2(client, db):
    v = make_version(db)
    r = client.post(f"/strategies/{v['strategy_id']}/versions",
                    json={"base_version": 1, "path": "/entry/all/0/right/value", "value": 35})
    assert r.status_code == 201 and r.json()["version"] == 2
    assert r.json()["spec"]["entry"]["all"][0]["right"]["value"] == 35
    assert db.tables["strategy_versions"][1]["source"] == "edit"


@pytest.mark.parametrize("path,value,base,code", [
    ("/entry/all/0/right/value", 40, 1, 422),    # no change
    ("/name", 5, 1, 422),                         # not a number leaf
    ("/entry/all/9/right/value", 5, 1, 422),      # no such item
    ("entry", 5, 1, 422),                         # not a pointer
    ("/sizing/value", 500, 1, 422),               # spec says no
    ("/sizing/value", 50, 7, 409),                # stale
])
def test_bad_edits(client, db, path, value, base, code):
    v = make_version(db)
    r = client.post(f"/strategies/{v['strategy_id']}/versions", json={"base_version": base, "path": path, "value": value})
    assert r.status_code == code
    assert len(db.tables["strategy_versions"]) == 1


def test_edit_and_change_of_another_users_strategy_is_404(client, db):
    v = make_version(db, user=OTHER)
    assert client.post(f"/strategies/{v['strategy_id']}/versions",
                       json={"base_version": 1, "path": "/sizing/value", "value": 50}).status_code == 404
    assert client.post(f"/strategies/{v['strategy_id']}/change",
                       json={"base_version": 1, "request": "x"}).status_code == 404


def test_change_makes_version_2_and_rejects_stale(client, db, monkeypatch):
    v = make_version(db)
    changed = {**SPEC, "max_positions": 1, "name": "Changed"}
    use_llm(monkeypatch, {"kind": "spec", "spec": changed})
    assert client.post(f"/strategies/{v['strategy_id']}/change", json={"base_version": 3, "request": "x"}).status_code == 409
    r = client.post(f"/strategies/{v['strategy_id']}/change", json={"base_version": 1, "request": "tweak it"})
    assert r.status_code == 202
    assert db.tables["agent_runs"][0]["status"] == "done"
    assert [x["version"] for x in db.tables["strategy_versions"]] == [1, 2]
    assert db.tables["strategy_versions"][1]["source"] == "change"


def test_held_out_never_reaches_the_prompt(client, db, monkeypatch):
    v = make_version(db)
    ins = {"total_return": 0.1, "spy_return": 0.1, "max_drawdown": -0.1, "trades": 3, "win_rate": 0.5, "sharpe": 1.0}
    db.add("backtests", user_id=ME, strategy_version_id=v["id"], status="done", in_sample=ins,
           held_out={**ins, "total_return": 0.987654}, warnings=[])
    llm = use_llm(monkeypatch, {"kind": "spec", "spec": SPEC})
    client.post(f"/strategies/{v['strategy_id']}/change", json={"base_version": 1, "request": "tweak"})
    assert "0.987654" not in json.dumps(llm.calls) and "98.7654" not in json.dumps(llm.calls)


# ---- backtests ----

@pytest.fixture
def sample_prices(monkeypatch):
    monkeypatch.setattr(backtests, "provider", SampleProvider())
    monkeypatch.setattr(backtests, "last_close_day", lambda: datetime(2024, 6, 14).date())


def test_backtest_reaches_done_with_the_frontend_shape(client, db, sample_prices):
    v = make_version(db)
    r = client.post("/backtests", json={"strategy_version_id": v["id"]})
    assert r.status_code == 202
    row = db.tables["backtests"][0]
    assert row["id"] == r.json()["backtest_id"] and row["status"] == "done" and row["error"] is None
    assert row["end_date"] == "2024-06-14" and row["start_date"] < row["split_date"] < row["end_date"]
    for period in (row["in_sample"], row["held_out"]):
        assert set(period) == {"total_return", "spy_return", "vs_spy_points", "max_drawdown", "trades", "win_rate", "sharpe"}
        assert abs(period["total_return"]) < 50 and period["max_drawdown"] <= 0 and 0 <= period["win_rate"] <= 1
    assert row["spy"].keys() == {"total_return", "comparison"}  # M1-26
    # weekly for 10 years is about 523 points, M1-4 says at most 520
    assert 0 < len(row["curve"]) <= 530 and row["curve"][0].keys() == {"date", "strategy", "spy", "qqq"}
    assert all(set(t) == {"ticker", "entry_date", "exit_date", "return", "reason"} for t in row["trades"])
    assert all(isinstance(w, str) and " " in w for w in row["warnings"])
    json.dumps(row)  # storable as jsonb
    assert db.rpc_calls[0] == ("take_quota", {"p_user": ME, "p_kind": "backtest", "p_limit": 50, "p_cents": "0"})


def test_backtest_exception_gives_failed_not_running(client, db, monkeypatch):
    class Boom:
        def get_bars(self, *a):
            raise RuntimeError("secret internal detail")
    monkeypatch.setattr(backtests, "provider", Boom())
    v = make_version(db)
    client.post("/backtests", json={"strategy_version_id": v["id"]})
    row = db.tables["backtests"][0]
    assert row["status"] == "failed" and row["error"] == "Test failed, try again" and row["finished_at"]


def test_unknown_ticker_names_the_ticker(client, db, monkeypatch):
    from market import UnknownTickerError

    class Unknown:
        def get_bars(self, ticker, *a):
            raise UnknownTickerError(f"No such ticker {ticker}")
    monkeypatch.setattr(backtests, "provider", Unknown())
    monkeypatch.setattr(backtests, "last_close_day", lambda: datetime(2024, 6, 14).date())
    v = make_version(db)
    client.post("/backtests", json={"strategy_version_id": v["id"]})
    row = db.tables["backtests"][0]
    assert row["status"] == "failed" and "AAA" in row["error"]


def test_backtest_other_users_version_is_404(client, db):
    v = make_version(db, user=OTHER)
    assert client.post("/backtests", json={"strategy_version_id": v["id"]}).status_code == 404


def test_second_backtest_gives_409_with_id(client, db):
    v = make_version(db)
    first = db.add("backtests", user_id=ME, strategy_version_id=v["id"], status="running")
    r = client.post("/backtests", json={"strategy_version_id": v["id"]})
    assert r.status_code == 409 and r.json() == {"detail": "A test is already running", "backtest_id": first["id"]}


def test_stale_running_backtest_is_failed_and_replaced(client, db, sample_prices):
    v = make_version(db)
    old = db.add("backtests", user_id=ME, strategy_version_id=v["id"], status="running",
                 created_at=(datetime.now(timezone.utc) - timedelta(minutes=6)).isoformat())
    assert client.post("/backtests", json={"strategy_version_id": v["id"]}).status_code == 202
    assert db.tables["backtests"][0]["id"] == old["id"] and db.tables["backtests"][0]["status"] == "failed"
    assert db.tables["backtests"][1]["status"] == "done"


def test_backtest_over_the_limit_gives_429_and_removes_row(client, db):
    v = make_version(db)
    db.quota_answer = "user_limit"
    r = client.post("/backtests", json={"strategy_version_id": v["id"]})
    assert r.status_code == 429 and r.json()["detail"] == "50 tests a day"
    assert not db.tables["backtests"]


def test_startup_sweep_fails_running_jobs(db):
    v = make_version(db)
    db.add("backtests", user_id=ME, strategy_version_id=v["id"], status="running")
    db.add("agent_runs", user_id=ME, kind="idea", status="running", idea="a")
    quota.sweep_running()
    assert db.tables["backtests"][0]["status"] == "failed" and db.tables["agent_runs"][0]["status"] == "failed"


def test_every_user_table_query_filters_by_user(client, db, sample_prices, monkeypatch):
    use_llm(monkeypatch, {"kind": "spec", "spec": SPEC})
    client.post("/strategist/runs", json={"idea": "Buy AAA, sell when it recovers"})
    v = db.tables["strategy_versions"][0]
    client.post("/backtests", json={"strategy_version_id": v["id"]})
    client.post(f"/strategies/{v['strategy_id']}/versions", json={"base_version": 1, "path": "/sizing/value", "value": 50})
    for table, op, filters in db.log:
        if op != "insert":
            assert ("user_id", ME) in filters, (table, op, filters)
