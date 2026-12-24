"""M2-1 fixes: every page of orders, fund yield in percent, a bad search result, a holding with no price. No network."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from types import SimpleNamespace

import market.yfinance_provider as yfp
from market.yfinance_provider import YFinanceProvider
from paper import service
from test_m2_paper import account, env, place  # noqa: F401  (env is a fixture)

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


class PagedTable:
    """Like Supabase: never more than 1,000 rows a call, and range() picks the window."""
    def __init__(self, rows, calls):
        self.rows, self.calls, self.f, self.window = rows, calls, [], (0, 999)

    def select(self, cols="*"):
        return self

    def eq(self, c, v):
        self.f.append((c, v))
        return self

    def order(self, c, desc=False):
        return self

    def range(self, a, b):
        self.window = (a, min(b, a + 999))
        return self

    def execute(self):
        self.calls.append((list(self.f), self.window))
        hit = [r for r in self.rows if all(r[c] == v for c, v in self.f)]
        return SimpleNamespace(data=hit[self.window[0]:self.window[1] + 1])


def order_row(i, user):
    return {"id": f"{i:05d}", "user_id": user, "status": "filled", "placed_at": (T0 + timedelta(minutes=i)).isoformat(),
            "shares": "1", "dollars": None, "limit_price": None, "fill_shares": "1", "fill_price": "10",
            "filled_on": "2026-01-02"}


def test_fetch_orders_reads_every_page_for_this_user_only(monkeypatch):
    rows = [order_row(i, "me") for i in range(2503)] + [order_row(i, "other") for i in range(5)]
    calls = []
    monkeypatch.setattr(service, "get_client", lambda: SimpleNamespace(table=lambda name: PagedTable(rows, calls)))
    got = service.fetch_orders("me")
    assert [o["id"] for o in got] == [f"{i:05d}" for i in range(2503)]
    assert len(calls) == 3 and all(("user_id", "me") in f for f, _ in calls)
    assert [w for _, w in calls] == [(0, 999), (1000, 1999), (2000, 2999)]


def test_fetch_orders_exact_multiple_of_a_page_stops(monkeypatch):
    calls = []
    rows = [order_row(i, "me") for i in range(1000)]
    monkeypatch.setattr(service, "get_client", lambda: SimpleNamespace(table=lambda name: PagedTable(rows, calls)))
    assert len(service.fetch_orders("me")) == 1000 and len(calls) == 2  # the empty second page ends it


# ---- yield ----

def fake_info(monkeypatch, info):
    monkeypatch.setattr(yfp.yf, "Ticker", lambda t: SimpleNamespace(get_info=lambda: info))
    return YFinanceProvider().get_details("VTI")


def test_fund_yield_fraction_becomes_percent_and_stock_yield_stays(monkeypatch):
    fund = fake_info(monkeypatch, {"quoteType": "ETF", "yield": 0.0123, "dividendYield": 9})
    assert fund.dividend_yield == D("1.23")  # Yahoo's fraction 0.0123 is 1.23%
    stock = fake_info(monkeypatch, {"quoteType": "EQUITY", "dividendYield": 0.44, "yield": 0.5})
    assert stock.dividend_yield == D("0.44")  # already a percent
    assert fake_info(monkeypatch, {"quoteType": "ETF"}).dividend_yield is None


# ---- search ----

def test_search_skips_results_that_are_not_dicts(monkeypatch):
    good = {"symbol": "SPY", "quoteType": "ETF", "longname": "SPDR S&P 500", "exchDisp": "NYSE Arca"}
    monkeypatch.setattr(yfp.yf, "Search", lambda q, max_results: SimpleNamespace(quotes=[None, "SPY", 5, good]))
    hits = YFinanceProvider().search("spy")
    assert [h.ticker for h in hits] == ["SPY"]


# ---- no price ----

def test_holding_without_a_price_keeps_its_value_and_says_so(env):
    place(env)
    assert account(env)["holdings"][0]["price_missing"] is False
    env.prov.missing = {"AAA"}
    acct = account(env)
    h = acct["holdings"][0]
    assert h["price_missing"] is True and h["day_change"] is None and h["day_change_pct"] is None
    assert h["value"] == "1020.51"  # 10 shares at cost 102.0510, as the fill test shows
    assert acct["holdings_value"] == h["value"] and acct["day_change"] == "0.00"
