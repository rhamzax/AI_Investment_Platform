"""M2-5 latest-price fills, market hours, no 10% rule on people's own orders. Fixed clock, fixed quotes, no network."""
import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

import pytest

from market import NoDataError, ProviderUnavailableError
from market.cached import CachedProvider
from market.hours import _easter, close_time, is_open
from paper import rules
from test_m2_paper import ME, NY, account, at, env, place  # noqa: F401

D = Decimal
OPEN_NOW = datetime(2026, 3, 3, 10, 0, tzinfo=NY)  # Tuesday


def ny(*a):
    return datetime(*a, tzinfo=NY)


# ---- the market's days ----

@pytest.mark.parametrize("day", [
    (2026, 1, 1), (2026, 1, 19), (2026, 2, 16), (2026, 4, 3), (2026, 5, 25), (2026, 6, 19), (2026, 7, 3),
    (2026, 9, 7), (2026, 11, 26), (2026, 12, 25), (2027, 6, 18), (2027, 12, 24), (2022, 12, 26), (2026, 3, 7), (2026, 3, 8)])
def test_closed_days(day):
    assert close_time(date(*day)) is None and not is_open(ny(*day, 11, 0))


@pytest.mark.parametrize("day", [(2026, 12, 24), (2026, 11, 27), (2025, 7, 3), (2024, 7, 3), (2025, 11, 28), (2025, 12, 24)])
def test_early_closes_at_13(day):
    assert close_time(date(*day)) == time(13, 0)


@pytest.mark.parametrize("day", [(2026, 12, 23), (2026, 7, 2), (2026, 3, 3), (2027, 12, 23), (2021, 12, 31)])
def test_ordinary_days_close_at_16(day):
    assert close_time(date(*day)) == time(16, 0)


def test_open_and_close_edges_in_new_york_time():
    assert not is_open(ny(2026, 3, 3, 9, 29)) and is_open(ny(2026, 3, 3, 9, 30)) and is_open(ny(2026, 3, 3, 15, 59))
    assert not is_open(ny(2026, 3, 3, 16, 0))
    assert is_open(ny(2026, 12, 24, 12, 59)) and not is_open(ny(2026, 12, 24, 13, 0))  # today's early close
    assert is_open(datetime(2026, 3, 9, 13, 30, tzinfo=timezone.utc))  # 09:30 in New York after the clocks moved


def test_easter():
    assert [_easter(y) for y in (2024, 2025, 2026)] == [date(2024, 3, 31), date(2025, 4, 20), date(2026, 4, 5)]


# ---- which quotes may fill ----

@pytest.mark.parametrize("quote_at, ok", [
    (ny(2026, 3, 3, 9, 58), True),
    (ny(2026, 3, 3, 9, 40), True),      # exactly 20 minutes old
    (ny(2026, 3, 3, 9, 39, 59), False),  # a second older
    (ny(2026, 3, 2, 15, 59), False),     # yesterday
    (ny(2026, 3, 3, 10, 0, 1), False),   # from the future
    (ny(2026, 3, 3, 9, 20), False),      # before the open
    (datetime(2026, 3, 3, 9, 58), False),  # no time zone
])
def test_quote_time_rules(quote_at, ok):
    quote = (D("105"), quote_at)
    assert (rules.usable_quote(quote, OPEN_NOW) == quote) is ok


@pytest.mark.parametrize("quote", [None, (D("0"), ny(2026, 3, 3, 9, 58)), (D("NaN"), ny(2026, 3, 3, 9, 58)),
                                   (105.0, ny(2026, 3, 3, 9, 58)), ("105", ny(2026, 3, 3, 9, 58)), (D("105"), None), "bad"])
def test_missing_or_bad_quote_never_fills(quote):
    assert rules.usable_quote(quote, OPEN_NOW) is None


def test_no_quote_fills_when_the_market_is_shut():
    quote = (D("105"), ny(2026, 3, 3, 15, 59))
    assert rules.usable_quote(quote, ny(2026, 3, 3, 16, 0)) is None  # just closed
    assert rules.usable_quote((D("105"), ny(2026, 12, 24, 12, 55)), ny(2026, 12, 24, 13, 5)) is None  # after the early close
    assert rules.usable_quote((D("105"), ny(2026, 3, 7, 11, 0)), ny(2026, 3, 7, 11, 5)) is None  # Saturday


def test_quote_fill_prices():
    q = (D("105"), ny(2026, 3, 3, 9, 58))
    order = lambda side, type_="market", limit=None: {"side": side, "type": type_, "limit_price": limit}  # noqa: E731
    assert rules.decide_quote_fill(order("buy"), q, OPEN_NOW) == D("105.0525")
    assert rules.decide_quote_fill(order("sell"), q, OPEN_NOW) == D("104.9475")
    assert rules.decide_quote_fill(order("buy", "limit", D("105")), q, OPEN_NOW) == D("105.0000")  # no slippage
    assert rules.decide_quote_fill(order("buy", "limit", D("104.99")), q, OPEN_NOW) is None
    assert rules.decide_quote_fill(order("sell", "limit", D("105")), q, OPEN_NOW) == D("105.0000")
    assert rules.decide_quote_fill(order("sell", "limit", D("105.01")), q, OPEN_NOW) is None
    assert rules.decide_quote_fill(order("buy"), None, OPEN_NOW) is None


# ---- orders through the routes ----

def quote(env, price, when=None):
    env.calls = []
    when = when or ny(2026, 3, 3, 9, 58)

    def get_quote(ticker):
        env.calls.append(ticker)
        return D(price), when
    env.prov.get_quote = get_quote


def test_market_order_fills_at_once_at_the_latest_price(env):
    env.prov.until = date(2026, 3, 3)  # no later day's open exists, so only the latest price can fill it
    quote(env, "105")
    o = place(env)
    assert (o["status"], o["fill_price"], o["filled_on"]) == ("filled", "105.0525", "2026-03-03")
    assert o["price_time"] == "2026-03-03T14:58:00+00:00"  # the price's time, in UTC
    assert account(env)["cash"] == "48949.47"  # 10 x 105.0525 = 1050.525 -> 1050.53


def test_no_ten_percent_rule_only_cash_limits_the_size(env):
    env.prov.until = date(2026, 3, 3)
    quote(env, "105")
    big = place(env, shares="300")  # 31,515.75 is 63% of the account
    assert big["status"] == "filled"
    r = env.http.post("/paper/orders", json={"client_id": str(uuid.uuid4()), "ticker": "AAA", "side": "buy",
                                              "type": "market", "shares": "200"})  # 21,010 against 18,484 left
    assert r.status_code == 422 and r.json()["detail"] == "You have $18,484.25 available."


def test_stale_quote_waits_for_the_next_open(env):
    env.prov.until = date(2026, 3, 3)
    quote(env, "105", ny(2026, 3, 3, 9, 39))  # 21 minutes old
    assert place(env)["status"] == "waiting"
    assert account(env)["holdings"] == []
    env.prov.until = date(2026, 3, 9)  # later days' prices arrive: Wednesday's open 102 x 1.0005
    assert account(env)["holdings"][0]["average_cost"] == "102.05"


@pytest.mark.parametrize("when", [ny(2026, 3, 2, 15, 59), ny(2026, 3, 3, 10, 5)])  # yesterday's, from the future
def test_quote_from_another_day_or_the_future_waits(env, when):
    env.prov.until = date(2026, 3, 3)
    quote(env, "105", when)
    assert place(env)["status"] == "waiting"


def test_missing_quote_waits(env):
    env.prov.until = date(2026, 3, 3)

    def none(ticker):
        raise NoDataError("none")
    env.prov.get_quote = none
    assert place(env)["status"] == "waiting"
    env.prov.get_quote = lambda t: (_ for _ in ()).throw(ProviderUnavailableError("down"))
    assert account(env)["holdings"] == []


def test_shut_market_does_not_even_ask_for_a_quote(env):
    env.prov.until = date(2026, 3, 6)
    at(env, 2026, 3, 7, 11, 0)  # Saturday
    quote(env, "105", ny(2026, 3, 7, 10, 59))
    assert place(env)["status"] == "waiting" and env.calls == []


def test_early_close_day_fills_before_13_and_waits_after(env):
    env.prov.until = date(2026, 3, 3)
    at(env, 2026, 12, 24, 12, 30)
    quote(env, "105", ny(2026, 12, 24, 12, 29))
    assert place(env)["status"] == "filled"
    at(env, 2026, 12, 24, 13, 30)
    quote(env, "105", ny(2026, 12, 24, 13, 29))  # a fresh price, but the market closed at 13:00
    assert place(env, shares="1")["status"] == "waiting"


def test_limit_order_fills_when_the_account_is_read_and_the_price_reaches_it(env):
    env.prov.until = date(2026, 3, 3)
    quote(env, "105")
    o = place(env, type="limit", limit_price="100")
    assert o["status"] == "waiting"
    assert account(env)["holdings"] == []
    quote(env, "99.5")
    acct = account(env)
    assert acct["waiting"] == [] and acct["holdings"][0]["average_cost"] == "99.50"  # the latest price, no slippage
    filled = env.http.get("/paper/orders").json()["orders"][0]
    assert (filled["fill_price"], filled["filled_on"]) == ("99.5000", "2026-03-03")


def test_one_users_quote_fill_never_touches_another(env):
    env.prov.until = date(2026, 3, 3)
    quote(env, "105", ny(2026, 3, 3, 9, 39))
    place(env)
    env.user = "00000000-0000-4000-8000-000000000009"
    quote(env, "105")
    assert account(env)["holdings"] == []
    env.user = ME
    assert env.db.tables["paper_orders"][0]["status"] == "waiting"


# ---- stock page and 1D chart ----

def test_stock_page_shows_the_latest_price_and_its_time_while_open(env):
    env.prov.until = date(2026, 3, 3)
    quote(env, "105")
    s = env.http.get("/market/stocks/AAA").json()
    assert (s["price"], s["price_time"], s["market_open"], s["as_of"]) == ("105.00", "2026-03-03T14:58:00+00:00", True, "2026-03-03")
    assert (s["day_change"], s["day_change_pct"]) == ("4.00", "3.96")  # against the last close, 101


@pytest.mark.parametrize("now, when", [((2026, 3, 3, 10, 0), ny(2026, 3, 3, 9, 30)),   # stale
                                       ((2026, 3, 3, 16, 5), ny(2026, 3, 3, 15, 59)),  # after the close
                                       ((2026, 3, 7, 11, 0), ny(2026, 3, 7, 10, 59))])  # weekend
def test_stock_page_falls_back_to_the_last_close(env, now, when):
    env.prov.until = date(2026, 3, 3)
    at(env, *now)
    quote(env, "105", when)
    s = env.http.get("/market/stocks/AAA").json()
    assert (s["price"], s["price_time"]) == ("101.00", None)


def test_one_day_chart(env):
    start = ny(2026, 3, 3, 9, 30)
    points = ((ny(2026, 3, 2, 15, 59), D("99")),  # the day before: left out
              (start, D("101")), (start + timedelta(minutes=1), D("102")))
    env.prov.get_intraday = lambda t: points
    c = env.http.get("/market/stocks/AAA/chart?range=1D").json()
    assert c == {"range": "1D", "points": [{"date": "2026-03-03T14:30:00+00:00", "close": "101.00"},
                                           {"date": "2026-03-03T14:31:00+00:00", "close": "102.00"}],
                 "change": "2.00", "change_pct": "2.00"}  # against the March 2 close, 100


def test_one_day_chart_with_no_prices_is_404(env):
    def none(ticker):
        raise NoDataError("none")
    env.prov.get_intraday = none
    assert env.http.get("/market/stocks/AAA/chart?range=1D").status_code == 404


# ---- the cache ----

class Inner:
    def __init__(self):
        self.calls, self.fail = 0, False

    def get_quote(self, ticker):
        self.calls += 1
        if self.fail:
            raise ProviderUnavailableError("down")
        return D(self.calls), OPEN_NOW


def test_quote_is_kept_five_seconds_and_a_failure_is_not():
    inner, t = Inner(), [100.0]
    cache = CachedProvider(inner, clock=lambda: t[0])
    assert cache.get_quote("AAA")[0] == 1 and cache.get_quote("AAA")[0] == 1
    t[0] = 104.9
    assert cache.get_quote("AAA")[0] == 1 and inner.calls == 1
    t[0] = 105.0
    assert cache.get_quote("AAA")[0] == 2
    assert cache.get_quote("BBB")[0] == 3  # per ticker
    t[0] = 200.0
    inner.fail = True
    with pytest.raises(ProviderUnavailableError):
        cache.get_quote("AAA")
    inner.fail = False
    assert cache.get_quote("AAA")[0] == 5  # the failed call counted as 4
