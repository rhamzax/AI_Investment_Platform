"""M1-16 fix 1: a refused model call costs nothing; stored prices missing the last weekday are downloaded again."""
from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace

import pytest

from agents import strategist as agent
from agents.strategist import run_strategist
from market import Bar, CachedProvider
from routes import strategist
from test_m1_16 import Busy, Counting, FakeTable, START, models  # noqa: F401 (models: autouse fixture)
from test_m1_routes import ME, db  # noqa: F401 (fixture)
from test_strategist import FakeLLM


# ---- a refused call is free ----

def test_settle_refunds_the_whole_reservation_for_a_refused_call(db):
    assert strategist._settle(ME, [SimpleNamespace(input_tokens=None, output_tokens=None, refused=True)]) == D(0)


def test_run_marks_429_and_5xx_as_refused_but_not_a_timeout_or_a_plain_error():
    flags = {}
    for name, e in {"429": Busy(429), "503": Busy(503), "timeout": TimeoutError("x"), "plain": RuntimeError("boom"),
                    "words": RuntimeError("503 UNAVAILABLE overloaded")}.items():
        flags[name] = [u.refused for u in run_strategist(FakeLLM(e), "idea").usage]
    assert flags == {"429": [True], "503": [True], "timeout": [False], "plain": [False], "words": [False]}


def test_refused_error_inside_a_wrapper_counts():
    try:
        try:
            raise Busy(503)
        except Busy as inner:
            raise RuntimeError("Error calling model") from inner
    except RuntimeError as e:
        assert agent._refused(e)


# ---- a late end means one more download ----

FRI, WED = date(2024, 3, 8), date(2024, 3, 13)  # the Mon-Tue-Wed after Friday are weekdays


class Cut:
    """Gives bars only up to `stop`, like a market that has not published the last days."""
    def __init__(self, stop):
        self.stop, self.calls, self.inner = stop, 0, Counting()

    def get_bars(self, ticker, start, end):
        self.calls += 1
        return tuple(b for b in self.inner.get_bars(ticker, start, end) if b.date <= self.stop)


def test_history_missing_a_weekday_before_end_is_downloaded_again():
    table = FakeTable()
    CachedProvider(Counting(), table=table).get_bars("AAA", START, FRI)
    again = Counting()
    bars = CachedProvider(again, table=table).get_bars("AAA", START, WED)
    assert again.calls == 1 and bars[-1].date == WED


def test_only_a_weekend_after_the_last_bar_is_not_downloaded_again():
    table = FakeTable()
    CachedProvider(Counting(), table=table).get_bars("AAA", START, FRI)
    again = Counting()
    CachedProvider(again, table=table).get_bars("AAA", START, date(2024, 3, 10))  # Sunday
    assert again.calls == 0


def test_a_holiday_gap_is_downloaded_once_then_used():
    table = FakeTable()
    cut = Cut(FRI)
    p = CachedProvider(cut, table=table)
    first = p.get_bars("AAA", START, WED)
    assert cut.calls == 1 and first[-1].date == FRI
    second = p.get_bars("AAA", date(2020, 1, 3), WED)  # a new range, so not the memory cache: the table is read
    assert cut.calls == 1 and second[-1].date == FRI
    other = CachedProvider(Cut(FRI), table=table)  # another process has its own memory of what it downloaded
    other.get_bars("AAA", START, WED)
    assert other._inner.calls == 1
