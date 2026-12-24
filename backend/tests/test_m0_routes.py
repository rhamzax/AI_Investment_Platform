"""M0-4: the older routes need a login, positions belong to one user, CORS. No network: fake database."""
import copy
import uuid
from types import SimpleNamespace

import pytest
from fastapi import APIRouter
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

import auth
import main
from main import app

A, B = str(uuid.uuid4()), str(uuid.uuid4())
ORIGIN = "http://localhost:3000"


class Query:
    def __init__(self, db, table):
        self.db, self.table, self.op, self.filters, self.payload = db, table, "select", [], None

    def select(self, cols="*"):
        self.cols = cols
        return self

    def insert(self, row):
        self.op, self.payload = "insert", row
        return self

    def delete(self):
        self.op = "delete"
        return self

    def eq(self, col, val):
        self.filters.append((col, val))
        return self

    def execute(self):
        self.db.log.append((self.table, self.op, list(self.filters)))
        rows = self.db.tables.setdefault(self.table, [])
        if self.op == "insert":
            row = {"id": str(uuid.uuid4()), **copy.deepcopy(self.payload)}
            rows.append(row)
            return SimpleNamespace(data=[copy.deepcopy(row)])
        hit = [r for r in rows if all(r.get(c) == v for c, v in self.filters)]
        if self.op == "delete":
            rows[:] = [r for r in rows if r not in hit]
        return SimpleNamespace(data=copy.deepcopy(hit))


class FakeDB:
    def __init__(self):
        self.tables, self.log = {}, []

    def table(self, name):
        return Query(self, name)


@pytest.fixture
def db(monkeypatch):
    fake = FakeDB()
    synced = []
    monkeypatch.setattr(main, "get_client", lambda: fake)
    monkeypatch.setattr(main, "resolve_ticker", lambda t: (True, "Acme Inc"))
    monkeypatch.setattr(main, "ensure_ticker", lambda t, company_name=None: None)
    monkeypatch.setattr(main, "sync_daily_prices", lambda t: synced.append(t) or 3)
    monkeypatch.setattr(main, "generate_thesis", lambda t: synced.append(("thesis", t)))
    fake.synced = synced
    return fake


def as_user(user_id, owner=False):
    app.dependency_overrides[auth.get_current_user] = lambda: auth.CurrentUser(user_id, owner)
    return TestClient(app)


@pytest.fixture(autouse=True)
def clean():
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def signed_out(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://proj.supabase.co")  # so a junk token fails as 401, not 503
    return TestClient(app)


def test_every_route_but_health_needs_login(signed_out):
    paths = [r for r in app.routes if isinstance(r, APIRoute) and r.path != "/health"]
    assert paths
    for route in paths:
        url = route.path.replace("{ticker}", "AAA").replace("{position_id}", A).replace("{backtest_id}", A)
        url = url.replace("{strategy_id}", A).replace("{run_id}", A).replace("{version}", "1")
        for headers in ({}, {"Authorization": "Bearer junk"}):
            for method in route.methods:
                r = signed_out.request(method, url, headers=headers, json={} if method == "POST" else None)
                assert r.status_code == 401, (method, route.path, headers, r.status_code)


def test_health_needs_no_login(signed_out):
    assert signed_out.get("/health").status_code == 200


# ---- /generate: owner only ----

def test_generate_owner_only(db):
    assert as_user(A, owner=False).post("/generate/aapl").status_code == 403
    assert db.synced == []
    r = as_user(A, owner=True).post("/generate/aapl")
    assert r.status_code == 202 and r.json()["ticker"] == "AAPL"
    assert db.synced == [("thesis", "AAPL")]


# ---- /tickers/search ----

def test_search_needs_login_and_works_for_a_user(monkeypatch, signed_out):
    assert signed_out.get("/tickers/search", params={"q": "ap"}).status_code == 401
    quote = {"symbol": "AAPL", "longname": "Apple Inc.", "exchDisp": "NASDAQ", "quoteType": "EQUITY"}
    monkeypatch.setattr(main.yf, "Search", lambda q, max_results: SimpleNamespace(quotes=[quote]))
    r = as_user(A).get("/tickers/search", params={"q": "ap"})
    assert r.json()["results"][0]["ticker"] == "AAPL"
    assert as_user(A).get("/tickers/search", params={"q": "x" * 51}).status_code == 422


# ---- /positions ----

def test_create_position_takes_user_from_token_not_body(db):
    r = as_user(A).post("/positions", json={"ticker": " aapl ", "shares": "1.5", "cost_basis": "10.25", "user_id": B})
    assert r.status_code == 201
    assert r.json()["user_id"] == A
    assert db.tables["positions"] == [{"id": r.json()["id"], "user_id": A, "ticker": "AAPL", "shares": "1.5", "cost_basis": "10.25"}]
    assert db.synced == ["AAPL"]


def test_create_position_rejects_bad_input(db):
    c = as_user(A)
    for body in (
        {"ticker": "AAPL", "shares": 0, "cost_basis": 1},
        {"ticker": "AAPL", "shares": 1, "cost_basis": -1},
        {"ticker": "", "shares": 1, "cost_basis": 1},
        {"ticker": "AAPL", "shares": "abc", "cost_basis": 1},
        {"ticker": "AAPL", "shares": 1},
    ):
        assert c.post("/positions", json=body).status_code == 422
    assert "positions" not in db.tables


def test_delete_position_wrong_user_gets_404_and_keeps_row(db):
    db.tables["positions"] = [{"id": "11111111-1111-1111-1111-111111111111", "user_id": A, "ticker": "AAPL"}]
    url = "/positions/11111111-1111-1111-1111-111111111111"
    assert as_user(B, owner=True).delete(url).status_code == 404  # even the owner flag does not reach another's row
    assert len(db.tables["positions"]) == 1
    assert as_user(A).delete(url).status_code == 204
    assert db.tables["positions"] == []
    assert as_user(A).delete(url).status_code == 404
    assert as_user(A).delete("/positions/not-a-uuid").status_code == 422


def test_every_positions_query_filters_by_user(db):
    c = as_user(A)
    c.post("/positions", json={"ticker": "AAPL", "shares": 1, "cost_basis": 1})
    c.post("/prices/sync")
    c.delete(f"/positions/{uuid.uuid4()}")
    for table, op, filters in db.log:
        if table == "positions" and op != "insert":
            assert ("user_id", A) in filters, (op, filters)


# ---- /prices/sync ----

def test_sync_only_syncs_the_callers_tickers(db):
    db.tables["positions"] = [
        {"id": "1", "user_id": A, "ticker": "AAPL"},
        {"id": "2", "user_id": B, "ticker": "MSFT"},
    ]
    r = as_user(A).post("/prices/sync")
    assert r.json() == {"synced": {"AAPL": 3}}
    assert db.synced == ["AAPL"]
    assert as_user(B).post("/prices/sync").json() == {"synced": {"MSFT": 3}}


def test_sync_signed_out_touches_nothing(db, signed_out):
    assert signed_out.post("/prices/sync").status_code == 401
    assert db.log == [] and db.synced == []


# ---- CORS and server errors ----

def test_cors_allows_only_the_configured_origin(signed_out):
    ok = signed_out.get("/health", headers={"Origin": ORIGIN})
    assert ok.headers["access-control-allow-origin"] == ORIGIN
    bad = signed_out.get("/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in bad.headers
    assert "*" not in main.CORS_ORIGINS


def test_cors_star_is_dropped_and_others_kept():
    assert main.parse_cors_origins("*,http://a.test") == ["http://a.test"]


def test_cors_empty_means_local_frontend():
    assert main.parse_cors_origins("") == ["http://localhost:3000"]
    assert main.parse_cors_origins(" , ") == ["http://localhost:3000"]
    assert main.parse_cors_origins("*") == ["http://localhost:3000"]


def test_unhandled_error_is_plain_and_has_cors_headers(signed_out):
    router = APIRouter()

    @router.get("/_boom")
    def boom():
        raise RuntimeError("secret internals")

    app.include_router(router)
    try:
        r = TestClient(app, raise_server_exceptions=False).get("/_boom", headers={"Origin": ORIGIN})
    finally:
        app.router.routes.pop()
    assert r.status_code == 500
    assert r.headers["access-control-allow-origin"] == ORIGIN
    assert "secret internals" not in r.text and "detail" in r.json()
