"""M0-4: the older routes need a login, positions belong to one user, CORS. No network: fake database."""
import copy
import re
import uuid
from types import SimpleNamespace

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

import auth
import main
from main import app
from market.base import SearchHit
from paper import service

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


SAMPLE = {"ticker": "AAA", "version": "1", "day": "2024-01-02"}  # any other {name} gets a uuid


def all_routes(routes=None, prefix=""):
    """(full path, route) for every route, also those inside include_router()."""
    for r in app.routes if routes is None else routes:
        if hasattr(r, "original_router"):  # an included router
            yield from all_routes(r.original_router.routes, prefix + r.include_context.prefix)
        else:
            yield prefix + r.path, r


def test_every_route_but_health_needs_login(signed_out):
    # Walks every route the app has, so a new route (or docs page) is caught without editing this test.
    found = [(p, r) for p, r in all_routes() if p != "/health"]
    assert len(found) > 15  # the included routers really were walked
    for path, route in found:
        assert getattr(route, "methods", None), ("not a plain route, cover it by hand", path)
        url = re.sub(r"\{(\w+)(?::\w+)?\}", lambda m: SAMPLE.get(m.group(1), A), path)
        for headers in ({}, {"Authorization": "Bearer junk"}):
            for method in route.methods:
                r = signed_out.request(method, url, headers=headers, json={} if method == "POST" else None)
                assert r.status_code == 401, (method, path, headers, r.status_code)


def test_docs_pages_are_off_by_default():
    assert {"/docs", "/redoc", "/openapi.json"}.isdisjoint(p for p, _ in all_routes())


def test_health_needs_no_login(signed_out):
    assert signed_out.get("/health").status_code == 200


# ---- /generate is gone: nobody is an owner ----

def test_generate_route_is_gone(db):
    for owner in (False, True):
        assert as_user(A, owner).post("/generate/aapl").status_code == 404
    assert db.synced == []
    assert not any(p.startswith("/generate") for p, _ in all_routes())


# ---- /tickers/search ----

def test_search_needs_login_and_works_for_a_user(monkeypatch, signed_out):
    assert signed_out.get("/tickers/search", params={"q": "ap"}).status_code == 401
    hit = SearchHit("AAPL", "Apple Inc.", "NASDAQ", "EQUITY")
    monkeypatch.setattr(service.provider, "search", lambda q: (hit,))  # the route moved to routes/market.py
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
    assert as_user(B).delete(url).status_code == 404
    assert len(db.tables["positions"]) == 1
    assert as_user(A).delete(url).status_code == 204
    assert db.tables["positions"] == []
    assert as_user(A).delete(url).status_code == 404
    assert as_user(A).delete("/positions/not-a-uuid").status_code == 422


def test_two_users_positions_stay_apart(db):
    body = {"ticker": "AAPL", "shares": 1, "cost_basis": 1}
    a_id = as_user(A).post("/positions", json=body).json()["id"]
    b_id = as_user(B).post("/positions", json=body).json()["id"]
    assert as_user(A).delete(f"/positions/{b_id}").status_code == 404
    assert as_user(B).delete(f"/positions/{a_id}").status_code == 404
    assert {r["user_id"] for r in db.tables["positions"]} == {A, B}
    assert as_user(A).delete(f"/positions/{a_id}").status_code == 204
    assert [r["user_id"] for r in db.tables["positions"]] == [B]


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
