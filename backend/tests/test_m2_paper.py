"""M2-1 practice brokerage. Fixed prices, a fake database and a fake provider: no network.

The fake database re-implements the two SQL functions (paper_place_order, paper_fill_order) in Python, so these
tests prove the Python rules and how the service uses the functions, NOT the SQL itself: the row lock, the
`status = 'waiting'` check under it, unique (user_id, client_id), the table checks and RLS need a live run.
"""
import copy
import uuid
from datetime import date, datetime, timezone
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError

import auth
from main import app
from market.base import Bar, Details, NoDataError, UnknownTickerError
from paper import rules, service
from routes import market as market_routes

D = Decimal
NY = ZoneInfo("America/New_York")
ME, OTHER = str(uuid.uuid4()), str(uuid.uuid4())


def bar(day, o, h, l, c):
    return Bar(day, D(o), D(h), D(l), D(c), 1000)


# Mon 2 March 2026 to Mon 9 March 2026.
AAA = [bar(date(2026, 3, 2), 100, 101, 99, 100), bar(date(2026, 3, 3), 100, 102, 99, 101),
       bar(date(2026, 3, 4), 102, 103, 100, 102), bar(date(2026, 3, 5), 98, 99, 96, 97),
       bar(date(2026, 3, 6), 97, 99, 96, 98), bar(date(2026, 3, 9), 99, 100, 98, 99)]
SPY = [bar(b.date, 400 + i, 405 + i, 395 + i, 400 + i) for i, b in enumerate(AAA)]
ODD = [bar(b.date, "333.3334", "340", "330", "333.3334") for b in AAA]  # for dollar rounding
BARS = {"AAA": AAA, "SPY": SPY, "ODD": ODD, "BBB": AAA}


class FakeProvider:
    def __init__(self):
        self.until = date(2026, 3, 9)  # the last day with a bar
        self.missing: set[str] = set()

    def get_bars(self, ticker, start, end):
        if ticker in self.missing or ticker not in BARS:
            raise UnknownTickerError(f"Unknown ticker {ticker}.")
        out = tuple(b for b in BARS[ticker] if start <= b.date <= min(end, self.until))
        if not out:
            raise NoDataError("none")
        return out

    def get_details(self, ticker):
        return Details(f"{ticker} Corp", "NASDAQ", "stock", None, None, None, None)

    def search(self, q):
        return ()


class Q:
    def __init__(self, db, name):
        self.db, self.name, self.op, self.f, self.sort, self.n, self.payload = db, name, "select", [], None, None, None

    def select(self, cols="*"):
        return self

    def eq(self, c, v):
        self.f.append((c, v))
        return self

    def order(self, c, desc=False):
        self.sort = (c, desc)
        return self

    def limit(self, n):
        self.n = n
        return self

    def update(self, fields):
        self.op, self.payload = "update", fields
        return self

    def upsert(self, row, on_conflict=None, ignore_duplicates=False):
        self.op, self.payload = "upsert", row
        return self

    def execute(self):
        rows = self.db.tables[self.name]
        if self.op == "upsert":
            if not any(r["user_id"] == self.payload["user_id"] for r in rows):
                rows.append({"starting_cash": "50000", "created_at": self.db.now().isoformat(), **self.payload})
            return SimpleNamespace(data=[])
        hit = [r for r in rows if all(r.get(c) == v for c, v in self.f)]
        if self.op == "update":
            for r in hit:
                r.update(self.payload)
        if self.sort:
            hit.sort(key=lambda r: r[self.sort[0]], reverse=self.sort[1])
        return SimpleNamespace(data=copy.deepcopy(hit[: self.n] if self.n else hit))


class FakeDb:
    def __init__(self):
        self.tables = {"paper_accounts": [], "paper_orders": []}
        self.now = lambda: datetime(2026, 3, 3, 15, 0, tzinfo=timezone.utc)
        self.fills = 0

    def table(self, name):
        return Q(self, name)

    def _cash(self, user):
        c = D(50000)
        for r in self.tables["paper_orders"]:
            if r["user_id"] == user and r["status"] == "filled":
                v = (D(r["fill_shares"]) * D(r["fill_price"])).quantize(D("0.01"), ROUND_HALF_UP)
                c += v if r["side"] == "sell" else -v
        return c

    def _held(self, user, ticker):
        return sum((D(r["fill_shares"]) * (1 if r["side"] == "buy" else -1) for r in self.tables["paper_orders"]
                    if r["user_id"] == user and r["ticker"] == ticker and r["status"] == "filled"), D(0))

    def rpc(self, name, args):
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=getattr(self, name)(**args)))

    def paper_place_order(self, p_user, p_order, p_prices, p_buy_slip, p_need, p_sell_shares):
        rows = self.tables["paper_orders"]
        for r in rows:
            if r["user_id"] == p_user and r["client_id"] == p_order["client_id"]:
                return copy.deepcopy(r)
        waiting = [r for r in rows if r["user_id"] == p_user and r["status"] == "waiting"]
        if p_order["side"] == "buy":
            reserved = D(0)
            for r in waiting:
                if r["side"] == "buy":
                    reserved += D(r["dollars"]) if r["dollars"] else D(r["shares"]) * (
                        D(r["limit_price"]) if r["type"] == "limit" else D(p_prices.get(r["ticker"], 0)) * D(p_buy_slip))
            avail = self._cash(p_user) - reserved
            if D(p_need) > avail:
                raise APIError({"code": "P0001", "message": f"paper: You have {rules.usd(max(avail, D(0)))} available.",
                                "details": None, "hint": None})
        else:
            held = self._held(p_user, p_order["ticker"]) - sum(
                (D(r["shares"]) for r in waiting if r["side"] == "sell" and r["ticker"] == p_order["ticker"] and r["shares"]), D(0))
            if D(p_sell_shares) > held:
                raise APIError({"code": "P0001", "message": "paper: You can sell up to fewer shares.", "details": None, "hint": None})
        row = {"id": str(uuid.uuid4()), "user_id": p_user, "status": "waiting", "reason": None, "filled_on": None,
               "fill_shares": None, "fill_price": None,
               **{k: p_order.get(k) for k in ("ticker", "side", "type", "shares", "dollars", "limit_price", "client_id", "placed_at")}}
        rows.append(row)
        return copy.deepcopy(row)

    def paper_fill_order(self, p_user, p_order, p_shares, p_price, p_day):
        row = next((r for r in self.tables["paper_orders"]
                    if r["id"] == p_order and r["user_id"] == p_user and r["status"] == "waiting"), None)
        if row is None:
            return "skipped"
        shares, price = D(p_shares), D(p_price)
        if row["side"] == "buy" and (shares * price).quantize(D("0.01"), ROUND_HALF_UP) > self._cash(p_user):
            row.update(status="rejected", reason="Not enough cash when it filled.")
            return "rejected"
        row.update(status="filled", filled_on=p_day, fill_shares=p_shares, fill_price=p_price)
        self.fills += 1
        return "filled"


@pytest.fixture
def env(monkeypatch):
    db, prov = FakeDb(), FakeProvider()
    clock = {"now": datetime(2026, 3, 3, 10, 0, tzinfo=NY)}  # Tuesday 10:00 in New York
    db.now = lambda: clock["now"]
    monkeypatch.setattr(service, "get_client", lambda: db)
    monkeypatch.setattr(service, "provider", prov)
    monkeypatch.setattr(service, "utc_now", lambda: clock["now"].astimezone(timezone.utc))
    monkeypatch.setattr(service, "last_close_day", lambda: prov.until)
    monkeypatch.setattr(market_routes, "last_close_day", lambda: prov.until)
    state = SimpleNamespace(db=db, prov=prov, clock=clock, user=ME)
    app.dependency_overrides[auth.get_current_user] = lambda: auth.CurrentUser(state.user, False)
    state.http = TestClient(app)
    yield state
    app.dependency_overrides.clear()


def place(env, expect=201, **kw):
    body = {"client_id": str(uuid.uuid4()), "ticker": "AAA", "side": "buy", "type": "market", "shares": "10", **kw}
    body = {k: v for k, v in body.items() if v is not None}
    r = env.http.post("/paper/orders", json=body)
    assert r.status_code == expect, r.text
    return r.json()


def account(env):
    r = env.http.get("/paper/account")
    assert r.status_code == 200, r.text
    return r.json()


def at(env, *a):
    env.clock["now"] = datetime(*a, tzinfo=NY)


def settle_after(env, until=date(2026, 3, 9)):
    """Bars exist up to `until` only when the order is placed: before this the order can see no later price."""
    env.prov.until = until


# ---- when does it fill ----

def test_market_fills_next_open_plus_slippage(env):
    env.prov.until = date(2026, 3, 3)  # only Tuesday's bar exists yet
    o = place(env)
    assert o["status"] == "waiting"
    assert account(env)["waiting"][0]["id"] == o["id"]
    settle_after(env)
    acct = account(env)
    assert acct["waiting"] == []
    h = acct["holdings"][0]
    assert (h["shares"], h["average_cost"]) == ("10.0000", "102.05")  # Wednesday open 102 x 1.0005 = 102.0510
    assert acct["cash"] == "48979.49"  # 50000 - 1020.51
    filled = env.http.get("/paper/orders").json()["orders"][0]
    assert (filled["filled_on"], filled["fill_price"]) == ("2026-03-04", "102.0510")


@pytest.mark.parametrize("placed, day", [
    ((2026, 3, 3, 9, 0), "2026-03-03"),    # before 9:30: that day's open
    ((2026, 3, 3, 9, 29), "2026-03-03"),
    ((2026, 3, 3, 9, 30), "2026-03-04"),   # at 9:30 and after: the next open
    ((2026, 3, 3, 17, 0), "2026-03-04"),
    ((2026, 3, 7, 12, 0), "2026-03-09"),   # Saturday: Monday
    ((2026, 3, 8, 8, 0), "2026-03-09"),    # Sunday morning: Monday
    ((2026, 3, 6, 20, 0), "2026-03-09"),   # Friday evening: Monday
])
def test_fill_day(env, placed, day):
    at(env, *placed)
    env.prov.until = date(2026, 3, 2)
    place(env)
    settle_after(env)
    assert env.http.get("/paper/orders").json()["orders"][0]["filled_on"] == day


def test_new_york_time_not_utc(env):
    # 13:00 UTC on 8 March is 09:00 New York (DST began that day): still before the open, but 8 March is a Sunday.
    # Monday 9 March 13:20 UTC = 09:20 New York, before the open: fills Monday.
    env.clock["now"] = datetime(2026, 3, 9, 13, 20, tzinfo=timezone.utc)
    env.prov.until = date(2026, 3, 6)
    place(env)
    settle_after(env)
    assert env.http.get("/paper/orders").json()["orders"][0]["filled_on"] == "2026-03-09"


def test_missing_price_waits_and_never_guesses(env):
    env.prov.until = date(2026, 3, 3)
    place(env)
    assert account(env)["holdings"] == []
    env.prov.missing = {"AAA"}  # outage on the later day too
    settle_after(env)
    acct = account(env)
    assert acct["holdings"] == [] and len(acct["waiting"]) == 1 and acct["cash"] == "50000.00"


def test_unknown_ticker_gets_a_plain_message(env):
    r = env.http.post("/paper/orders", json={"client_id": str(uuid.uuid4()), "ticker": "ZZZ", "side": "buy",
                                              "type": "market", "shares": "1"})
    assert r.status_code == 422 and "ZZZ" in r.json()["detail"]


# ---- limit orders ----

def test_limit_buy_waits_until_range_reaches_it(env):
    at(env, 2026, 3, 2, 12, 0)
    env.prov.until = date(2026, 3, 2)
    place(env, type="limit", limit_price="90")
    settle_after(env)
    assert account(env)["waiting"][0]["status"] == "waiting"  # lowest low is 96: never reached
    assert account(env)["holdings"] == []


def test_limit_buy_fills_at_better_of_open_and_limit(env):
    at(env, 2026, 3, 4, 12, 0)  # Wednesday: Thursday open 98, low 96
    env.prov.until = date(2026, 3, 4)
    place(env, type="limit", limit_price="97")
    place(env, type="limit", limit_price="99")
    settle_after(env)
    got = {o["limit_price"]: o for o in env.http.get("/paper/orders").json()["orders"]}
    assert got["97.0000"]["fill_price"] == "97.0000"  # the limit: Thursday's open 98 is worse
    assert got["99.0000"]["fill_price"] == "98.0000"  # the open: 98 is better than 99, no slippage


def test_limit_sell_fills_at_better_of_open_and_limit(env):
    place(env, shares="10")  # Tuesday 10:00: fills Wednesday open
    account(env)
    at(env, 2026, 3, 4, 12, 0)
    env.prov.until = date(2026, 3, 4)
    place(env, side="sell", type="limit", limit_price="98.5", shares="4")   # Thursday: high 99 reaches it, open 98 is worse
    place(env, side="sell", type="limit", limit_price="97", shares="3")     # open 98 is better than 97
    settle_after(env)
    got = {o["limit_price"]: o for o in env.http.get("/paper/orders").json()["orders"] if o["side"] == "sell"}
    assert (got["98.5000"]["fill_price"], got["97.0000"]["fill_price"]) == ("98.5000", "98.0000")


# ---- dollars ----

def test_dollar_buy_rounds_shares_down(env):
    env.prov.until = date(2026, 3, 3)
    place(env, ticker="ODD", shares=None, dollars="1000")
    settle_after(env)
    h = account(env)["holdings"][0]
    # open 333.3334 x 1.0005 = 333.5001; 1000 / 333.5001 = 2.99849...; 2.9985 shares would cost 1000.00005, so 2.9984
    assert h["shares"] == "2.9984"


def test_dollar_buy_never_overspends_after_open_gap(env):
    ledger = rules.Ledger(D("1000"))
    order = {"side": "buy", "ticker": "AAA", "shares": None, "dollars": D("1000"), "type": "market"}
    shares, why = rules.fill_shares(order, D("250"), ledger)  # 1000 / 250 = 4: fits
    assert (shares, why) == (D("4.0000"), None)
    ledger.cash = D("900")  # an earlier fill used some cash
    shares, why = rules.fill_shares(order, D("250"), ledger)
    assert (shares, why) == (D("3.6000"), None) and shares * 250 <= 900
    shares_order = {**order, "shares": D("5"), "dollars": None}
    assert rules.fill_shares(shares_order, D("250"), ledger)[1] == "Not enough cash when it filled."


# ---- cash, shares, 10% ----

def test_cash_limit_counts_waiting_orders(env):
    env.prov.until = date(2026, 3, 3)
    # A waiting buy of $48,800 (planted: the 10% rule would stop a real one) leaves $1,200 of the $50,000 free.
    env.db.tables["paper_orders"].append({
        "id": str(uuid.uuid4()), "user_id": ME, "ticker": "BBB", "side": "buy", "type": "limit", "shares": None,
        "dollars": "48800", "limit_price": "1.0000", "status": "waiting", "reason": None, "client_id": str(uuid.uuid4()),
        "placed_at": env.clock["now"].isoformat(), "filled_on": None, "fill_shares": None, "fill_price": None})
    assert account(env)["available_cash"] == "1200.00" and account(env)["cash"] == "50000.00"
    r = env.http.post("/paper/orders", json={"client_id": str(uuid.uuid4()), "ticker": "AAA", "side": "buy",
                                              "type": "market", "shares": "20"})  # about 2,020 against 1,200 free
    assert (r.status_code, r.json()["detail"]) == (422, "You have $1,200.00 available.")


def test_share_limit_counts_waiting_sells(env):
    place(env, shares="20")
    account(env)  # filled Wednesday
    place(env, side="sell", shares="15")
    r = env.http.post("/paper/orders", json={"client_id": str(uuid.uuid4()), "ticker": "AAA", "side": "sell",
                                              "type": "market", "shares": "6"})
    assert r.status_code == 422 and "up to 5 shares" in r.json()["detail"]
    place(env, side="sell", shares="5")  # exactly what is left


def test_cannot_sell_what_you_do_not_own(env):
    r = env.http.post("/paper/orders", json={"client_id": str(uuid.uuid4()), "ticker": "AAA", "side": "sell",
                                              "type": "market", "shares": "1"})
    assert r.status_code == 422 and "no shares of AAA" in r.json()["detail"]


def test_ten_percent_rule(env):
    env.prov.until = date(2026, 3, 3)  # last close 101, nothing fills yet
    place(env, shares="40")  # 4,040 of 50,000: fine
    r = env.http.post("/paper/orders", json={"client_id": str(uuid.uuid4()), "ticker": "AAA", "side": "buy",
                                              "type": "market", "shares": "20"})  # another 2,020: over 5,000
    assert r.status_code == 422 and "at most 10%" in r.json()["detail"] and "$960.00" in r.json()["detail"]
    place(env, shares="9")  # 909 fits exactly under the 960 left: waiting buys count towards the same stock


def test_ten_percent_constant_is_one_value():
    assert rules.MAX_POSITION_PCT == D("0.10")
    assert rules.BUY_SLIP == D("1.0005") and rules.SELL_SLIP == D("0.9995")  # the backtester's slippage


# ---- same request twice, settling twice, cancelling ----

def test_same_client_id_places_one_order(env):
    cid = str(uuid.uuid4())
    first = place(env, client_id=cid)
    again = place(env, client_id=cid)
    assert again["id"] == first["id"]
    assert len(env.db.tables["paper_orders"]) == 1


def test_settling_twice_fills_once(env):
    env.prov.until = date(2026, 3, 3)
    place(env)
    settle_after(env)
    stale = copy.deepcopy(env.db.tables["paper_orders"])  # what a second tab read before the first settled
    first = account(env)
    assert env.db.fills == 1
    real_fetch = service.fetch_orders
    service.fetch_orders = lambda user: [service._order(r) for r in copy.deepcopy(stale)]
    try:
        service.settle(ME)  # a second settle that still sees the order as waiting
    finally:
        service.fetch_orders = real_fetch
    assert env.db.fills == 1  # the waiting check refused
    assert account(env)["cash"] == first["cash"] and account(env)["holdings"][0]["shares"] == "10.0000"


def test_cancel_waiting_then_cancel_after_fill(env):
    env.prov.until = date(2026, 3, 3)
    waiting = place(env)
    r = env.http.delete(f"/paper/orders/{waiting['id']}")
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    settle_after(env)
    assert account(env)["holdings"] == []  # a cancelled order never fills
    env.prov.until = date(2026, 3, 3)
    filled = place(env)
    settle_after(env)
    account(env)
    r = env.http.delete(f"/paper/orders/{filled['id']}")
    assert r.status_code == 409 and "already filled" in r.json()["detail"]


def test_cancel_unknown_order_is_404(env):
    assert env.http.delete(f"/paper/orders/{uuid.uuid4()}").status_code == 404


# ---- average cost ----

def test_average_cost_is_not_changed_by_a_sell():
    ledger = rules.Ledger(D("50000"))
    ledger.apply("buy", "AAA", D("10"), D("100"))
    ledger.apply("buy", "AAA", D("10"), D("110"))
    assert ledger.average_cost["AAA"] == D("105")
    ledger.apply("sell", "AAA", D("5"), D("200"))
    assert (ledger.shares["AAA"], ledger.average_cost["AAA"]) == (D("15"), D("105"))
    ledger.apply("buy", "AAA", D("5"), D("125"))
    assert ledger.average_cost["AAA"] == (15 * D("105") + 5 * D("125")) / 20
    ledger.apply("sell", "AAA", D("20"), D("100"))
    assert "AAA" not in ledger.shares and "AAA" not in ledger.average_cost


def test_partial_sell_through_the_routes(env):
    place(env, shares="20")
    account(env)
    place(env, side="sell", shares="5")
    h = account(env)["holdings"][0]
    assert (h["shares"], h["average_cost"]) == ("15.0000", "102.05")


def test_money_is_strings_and_decimal(env):
    acct = account(env)
    assert acct["cash"] == "50000.00" and acct["starting_cash"] == "50000.00" and acct["total_return"] == "0.00"
    assert all(isinstance(v, str) for k, v in acct.items() if k not in ("holdings", "waiting", "as_of"))


# ---- input ----

@pytest.mark.parametrize("body", [
    {"shares": "1", "dollars": "5"}, {"shares": None, "dollars": None}, {"shares": "0"}, {"shares": "-1"},
    {"shares": "1.00001"}, {"type": "limit"}, {"limit_price": "5"}, {"ticker": "a b"}, {"side": "short"},
    {"shares": "abc"}, {"extra": 1},
])
def test_bad_orders_get_one_plain_sentence(env, body):
    full = {"client_id": str(uuid.uuid4()), "ticker": "AAA", "side": "buy", "type": "market", "shares": "1", **body}
    r = env.http.post("/paper/orders", json={k: v for k, v in full.items() if v is not None})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


# ---- two users ----

def test_users_cannot_see_or_cancel_each_others_orders(env):
    mine = place(env)
    env.user = OTHER
    assert env.http.get("/paper/orders").json()["orders"] == []
    assert account(env)["waiting"] == [] and account(env)["cash"] == "50000.00"
    assert env.http.delete(f"/paper/orders/{mine['id']}").status_code == 404
    env.user = ME
    assert env.db.tables["paper_orders"][0]["status"] != "cancelled"
    assert [o["id"] for o in env.http.get("/paper/orders").json()["orders"]] == [mine["id"]]


def test_same_client_id_from_two_users_is_two_orders(env):
    cid = str(uuid.uuid4())
    a = place(env, client_id=cid)
    env.user = OTHER
    b = place(env, client_id=cid)
    assert a["id"] != b["id"]


# ---- history ----

def test_history_has_spy_for_the_same_dates(env):
    place(env, shares="10")
    h = env.http.get("/paper/account/history").json()["points"]
    assert h[0]["date"] == "2026-03-03" and h[0]["spy"] == "50000.00"
    assert [p["date"] for p in h][:2] == ["2026-03-03", "2026-03-04"]
    assert D(h[1]["spy"]) == (D(50000) / D(401) * D(402)).quantize(D("0.01"), ROUND_HALF_UP)


# ---- sign-in ----

@pytest.mark.parametrize("method, path", [
    ("get", "/paper/account"), ("get", "/paper/account/history"), ("get", "/paper/orders"),
    ("post", "/paper/orders"), ("delete", f"/paper/orders/{uuid.uuid4()}"),
    ("get", "/market/stocks/AAPL"), ("get", "/market/stocks/AAPL/chart"), ("get", "/market/explore"),
    ("get", "/tickers/search?q=app"),
])
def test_no_token_is_401(method, path):
    app.dependency_overrides.clear()
    r = getattr(TestClient(app), method)(path, **({"json": {}} if method == "post" else {}))
    assert r.status_code == 401


# ---- market routes ----

def test_stock_page_and_chart(env):
    s = env.http.get("/market/stocks/aaa").json()
    assert (s["ticker"], s["price"], s["as_of"], s["kind"]) == ("AAA", "99.00", "2026-03-09", "stock")
    assert (s["day_change"], s["high_52w"], s["low_52w"], s["market_cap"]) == ("1.00", "103.00", "96.00", None)
    c = env.http.get("/market/stocks/AAA/chart?range=1W").json()
    assert c.get("range") == "1W", c
    assert c["points"][-1] == {"date": "2026-03-09", "close": "99.00"}
    assert env.http.get("/market/stocks/AAA/chart?range=2D").status_code == 422
    assert env.http.get("/market/stocks/NOPE").status_code == 404


def test_explore_leaves_out_a_failing_stock(env, monkeypatch):
    market_routes._explore = None
    bars = {"AAPL": tuple(AAA), "SPY": tuple(SPY)}  # every other stock fails
    monkeypatch.setattr(service, "load_bars", lambda tickers, s, e: {t: bars[t] for t in tickers if t in bars})
    r = env.http.get("/market/explore")
    assert r.status_code == 200
    stocks = [s["ticker"] for g in r.json()["groups"] for s in g["stocks"]]
    assert stocks == ["AAPL", "SPY"]
    assert len(r.json()["groups"][0]["stocks"][0]["spark"]) == 6
    assert market_routes._explore is None  # a partial page is not kept for the day
    market_routes._explore = None
