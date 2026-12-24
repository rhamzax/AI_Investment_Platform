from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pandas as pd
import pytest
from yfinance.exceptions import YFPricesMissingError, YFTzMissingError

import market.yfinance_provider as yfp
from market import (
    BadDataError, Bar, CachedProvider, InvalidTickerError, NoDataError,
    ProviderUnavailableError, SampleProvider, UnknownTickerError,
)
from market.base import normalize
from market.yfinance_provider import YFinanceProvider

D = Decimal
START, END = date(2024, 1, 2), date(2024, 1, 12)


def bar(day, o="10", h="11", l="9", c="10", v=100):
    return Bar(day, D(o), D(h), D(l), D(c), v)


# --- SampleProvider -------------------------------------------------------

def test_sample_is_ordered_unique_valid_and_repeatable():
    bars = SampleProvider(1).get_bars("SPY", START, END)
    dates = [b.date for b in bars]
    assert dates == sorted(set(dates)) and len(bars) == 9  # weekdays only: gaps stay gaps
    assert bars == SampleProvider(1).get_bars("SPY", START, END)
    assert bars != SampleProvider(2).get_bars("SPY", START, END)
    assert bars[0].close != SampleProvider(1).get_bars("AAPL", START, END)[0].close


def test_sample_subrange_matches_full_range():
    full = {b.date: b for b in SampleProvider().get_bars("SPY", START, END)}
    for b in SampleProvider().get_bars("SPY", date(2024, 1, 5), date(2024, 1, 9)):
        assert full[b.date] == b


def test_bars_are_immutable():
    with pytest.raises(Exception):
        SampleProvider().get_bars("SPY", START, END)[0].close = D(1)


def test_start_after_end_rejected():
    with pytest.raises(ValueError):
        SampleProvider().get_bars("SPY", END, START)


@pytest.mark.parametrize("t", ["spy", "", "A" * 11, "BRK B", "SPY;DROP", "é", "SPY\n"])
def test_bad_ticker_pattern(t):
    with pytest.raises(InvalidTickerError):
        SampleProvider().get_bars(t, START, END)


@pytest.mark.parametrize("t", ["SPY", "BRK.B", "BF-B", "A" * 10, "123"])
def test_good_ticker_pattern(t):
    SampleProvider().get_bars(t, START, END)


# --- normalize ------------------------------------------------------------

def test_normalize_sorts_and_drops_duplicates():
    out = normalize("X", [bar(date(2024, 1, 3)), bar(date(2024, 1, 2)), bar(date(2024, 1, 3), c="10.5", h="12")])
    assert [b.date for b in out] == [date(2024, 1, 2), date(2024, 1, 3)]
    assert out[1].close == D("10.5")


@pytest.mark.parametrize("kw", [
    {"o": "0"}, {"c": "-1"}, {"h": "NaN"}, {"v": -1}, {"h": "9.5"}, {"l": "10.5"},
])
def test_normalize_rejects_bad_values(kw):
    with pytest.raises(BadDataError, match="X"):
        normalize("X", [bar(date(2024, 1, 2), **kw)])


# --- CachedProvider -------------------------------------------------------

class Counting:
    def __init__(self):
        self.calls = []

    def get_bars(self, ticker, start, end):
        self.calls.append((ticker, start, end))
        return SampleProvider().get_bars(ticker, start, end)


def test_cache_hits_do_not_call_inner():
    inner = Counting()
    c = CachedProvider(inner)
    assert c.get_bars("SPY", START, END) == c.get_bars("SPY", START, END)
    assert len(inner.calls) == 1


def test_cache_never_returns_too_few_days():
    inner = Counting()
    c = CachedProvider(inner)
    short = c.get_bars("SPY", date(2024, 1, 2), date(2024, 1, 5))
    longer = c.get_bars("SPY", START, END)
    assert len(longer) > len(short) and longer == SampleProvider().get_bars("SPY", START, END)
    assert len(inner.calls) == 2


def test_cache_does_not_mix_tickers():
    c = CachedProvider(Counting())
    assert c.get_bars("SPY", START, END) != c.get_bars("AAPL", START, END)


def test_cache_is_bounded_and_evicts_oldest():
    inner = Counting()
    c = CachedProvider(inner, max_entries=2)
    for t in ("A", "B", "C"):
        c.get_bars(t, START, END)
    c.get_bars("C", START, END)  # still cached
    c.get_bars("A", START, END)  # evicted
    assert [x[0] for x in inner.calls] == ["A", "B", "C", "A"]


def test_cache_asks_again_when_the_range_reaches_today():
    inner = Counting()
    c = CachedProvider(inner)
    today = datetime.now(timezone.utc).date()
    for _ in range(2):
        c.get_bars("SPY", today - timedelta(days=9), today)
    assert len(inner.calls) == 2


def test_cache_does_not_store_errors():
    class Flaky:
        n = 0

        def get_bars(self, ticker, start, end):
            self.n += 1
            if self.n == 1:
                raise ProviderUnavailableError("down")
            return ()

    c = CachedProvider(Flaky())
    with pytest.raises(ProviderUnavailableError):
        c.get_bars("SPY", START, END)
    assert c.get_bars("SPY", START, END) == ()


# --- YFinanceProvider (fake yf.Ticker, no network) ------------------------

def frame(rows):
    idx = pd.DatetimeIndex([r[0] for r in rows], tz="America/New_York")
    return pd.DataFrame([r[1:] for r in rows], index=idx, columns=["Open", "High", "Low", "Close", "Volume"])


def fake(monkeypatch, result):
    seen = {}

    class T:
        def __init__(self, ticker):
            seen["ticker"] = ticker

        def history(self, **kw):
            seen.update(kw)
            if isinstance(result, Exception):
                raise result
            return result

    monkeypatch.setattr(yfp.yf, "Ticker", T)
    return seen


AFTER_CLOSE = lambda: datetime(2024, 1, 12, 22, 0, tzinfo=timezone.utc)  # Fri 17:00 ET
MARKET_OPEN = lambda: datetime(2024, 1, 12, 17, 0, tzinfo=timezone.utc)  # Fri 12:00 ET


def test_yf_returns_bars_with_gap_left_and_timeout(monkeypatch):
    nan = float("nan")
    seen = fake(monkeypatch, frame([
        ("2024-01-02", 10, 11, 9, 10, 100),
        ("2024-01-03", nan, nan, nan, nan, 0),  # missing day: skipped, not filled
        ("2024-01-05", 10, 11, 9, 10.5, 100),
    ]))
    bars = YFinanceProvider(AFTER_CLOSE).get_bars("SPY", START, END)
    assert [b.date for b in bars] == [date(2024, 1, 2), date(2024, 1, 5)]
    assert isinstance(bars[0].close, Decimal) and seen["timeout"] and seen["raise_errors"] and seen["auto_adjust"] is True


def test_yf_makes_ohlc_consistent(monkeypatch):
    fake(monkeypatch, frame([("2024-01-02", 10.2, 10.19, 10.01, 10, 5)]))
    b = YFinanceProvider(AFTER_CLOSE).get_bars("SPY", START, END)[0]
    assert b.high == D("10.2") and b.low == D("10")


@pytest.mark.parametrize("row", [(100, 50, 200, 100, 1), (10, 10, 9, 100, 1), (100, 101, 100, 10, 1)])
def test_yf_refuses_high_or_low_that_is_really_wrong(monkeypatch, row):
    fake(monkeypatch, frame([("2024-01-02", *row)]))
    with pytest.raises(BadDataError, match="SPY"):
        YFinanceProvider(AFTER_CLOSE).get_bars("SPY", START, END)


def test_yf_drops_a_day_that_is_still_in_the_future_in_new_york(monkeypatch):
    # Monday 22:00 in New York is Tuesday noon in Tokyo.
    fake(monkeypatch, frame([("2024-01-08", 10, 11, 9, 10, 1), ("2024-01-09", 10, 11, 9, 10, 1)]))
    monday_night = lambda: datetime(2024, 1, 9, 3, 0, tzinfo=timezone.utc)
    assert [b.date for b in YFinanceProvider(monday_night).get_bars("7203.T", START, END)] == [date(2024, 1, 8)]


def test_yf_drops_unfinished_day_while_market_open(monkeypatch):
    rows = [("2024-01-11", 10, 11, 9, 10, 1), ("2024-01-12", 10, 11, 9, 10, 1)]
    fake(monkeypatch, frame(rows))
    assert [b.date for b in YFinanceProvider(MARKET_OPEN).get_bars("SPY", START, END)] == [date(2024, 1, 11)]
    assert len(YFinanceProvider(AFTER_CLOSE).get_bars("SPY", START, END)) == 2


def test_yf_empty_is_no_data(monkeypatch):
    fake(monkeypatch, frame([]))
    with pytest.raises(NoDataError, match="SPY"):
        YFinanceProvider(AFTER_CLOSE).get_bars("SPY", START, END)


def test_yf_only_unfinished_day_is_no_data(monkeypatch):
    fake(monkeypatch, frame([("2024-01-12", 10, 11, 9, 10, 1)]))
    with pytest.raises(NoDataError):
        YFinanceProvider(MARKET_OPEN).get_bars("SPY", START, END)


@pytest.mark.parametrize("row", [(10, 11, 9, -1, 1), (10, 11, 9, float("nan"), 1), (10, 11, 9, 10, float("nan"))])
def test_yf_bad_values(monkeypatch, row):
    fake(monkeypatch, frame([("2024-01-02", *row)]))
    with pytest.raises(BadDataError, match="SPY"):
        YFinanceProvider(AFTER_CLOSE).get_bars("SPY", START, END)


def test_yf_unknown_ticker(monkeypatch):
    fake(monkeypatch, YFTzMissingError("ZZZZ"))
    with pytest.raises(UnknownTickerError, match="Unknown ticker ZZZZ"):
        YFinanceProvider(AFTER_CLOSE).get_bars("ZZZZ", START, END)


def test_yf_known_ticker_without_prices_is_no_data(monkeypatch):
    fake(monkeypatch, YFPricesMissingError("SPY", "secret internals"))
    with pytest.raises(NoDataError, match="SPY") as e:
        YFinanceProvider(AFTER_CLOSE).get_bars("SPY", START, END)
    assert "secret" not in str(e.value)


def test_yf_network_failure_hides_internals(monkeypatch):
    fake(monkeypatch, ConnectionError("https://query1.finance.yahoo.com refused"))
    with pytest.raises(ProviderUnavailableError, match="SPY") as e:
        YFinanceProvider(AFTER_CLOSE).get_bars("SPY", START, END)
    assert "yahoo" not in str(e.value) and e.value.__cause__ is None


def test_yf_rejects_bad_ticker_before_any_call(monkeypatch):
    fake(monkeypatch, RuntimeError("must not be called"))
    with pytest.raises(InvalidTickerError):
        YFinanceProvider(AFTER_CLOSE).get_bars("spy", START, END)
