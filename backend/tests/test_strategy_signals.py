import datetime
import random
from decimal import Decimal
from fractions import Fraction

import pytest

from market import Bar
from strategy.signals import BarError, entry_signals, exit_signals, rank_tickers, rank_values
from strategy.spec import parse_spec

D0 = datetime.date(2024, 1, 1)


def bars_from(closes, start=D0):
    return [Bar(start + datetime.timedelta(days=i), *[Decimal(c)] * 4, 1000) for i, c in enumerate(closes)]


def spec(entry, exit=None, universe=("SPY",), rank_by=None):
    d = {"version": 1, "name": "t", "universe": list(universe), "schedule": "daily_after_close",
         "entry": {"all": entry},
         "exit": {"any": exit or [{"rule": "max_holding_days", "value": 5}]},
         "sizing": {"type": "percent_of_equity", "value": 10}, "max_positions": 5}
    if rank_by:
        d["rank_by"] = rank_by
    return parse_spec(d)


def cmp(left, op, right):
    return {"left": left, "op": op, "right": right}


CLOSE = {"field": "close"}


def test_crossing_at_equality():
    # closes 1,2,2,3,2,2,1 against the line 2.
    # above: needs yesterday <= 2 and today > 2. Only day 3 (2 -> 3). Days 1-2 touch 2 but are not above.
    # below: needs yesterday >= 2 and today < 2. Only day 6 (2 -> 1). Day 4 (3 -> 2) only touches.
    b = bars_from([1, 2, 2, 3, 2, 2, 1])
    assert entry_signals(spec([cmp(CLOSE, "crosses_above", {"value": 2})]), b) == [0, 0, 0, 1, 0, 0, 0]
    assert entry_signals(spec([cmp(CLOSE, "crosses_below", {"value": 2})]), b) == [0, 0, 0, 0, 0, 0, 1]
    # strict < and > are false on equality
    assert entry_signals(spec([cmp(CLOSE, ">", {"value": 2})]), b) == [0, 0, 0, 1, 0, 0, 0]
    assert entry_signals(spec([cmp(CLOSE, "<", {"value": 2})]), b) == [1, 0, 0, 0, 0, 0, 1]


def test_none_is_false():
    # closes 1,4,2,5; sma2 = None, 5/2, 3, 7/2
    # day1: close 4 > 5/2 today, but yesterday's sma is None -> no cross
    # day3: yesterday 2 <= 3, today 5 > 7/2 -> cross
    b = bars_from([1, 4, 2, 5])
    sma2 = {"indicator": "sma", "period": 2}
    assert entry_signals(spec([cmp(CLOSE, "crosses_above", sma2)]), b) == [0, 0, 0, 1]
    assert entry_signals(spec([cmp(CLOSE, ">", sma2)]), b) == [0, 1, 0, 1]
    assert entry_signals(spec([cmp(CLOSE, "<", {"indicator": "sma", "period": 9})]), b) == [0] * 4
    assert entry_signals(spec([cmp(CLOSE, ">", {"indicator": "sma", "period": 9})]), b) == [0] * 4


def test_stop_loss_and_holding_days():
    # entry on day 1 at 100, stop 8% -> level 92; equality (92) sells. Day 0 is before entry.
    b = bars_from([50, 100, 93, 92, 91])
    s = spec([cmp(CLOSE, ">", {"value": 1})], [{"rule": "stop_loss_pct", "value": 8}])
    assert exit_signals(s, b, b[1].date, Decimal("100")) == [0, 0, 0, 1, 1]
    # held = 0,1,2,3 from day 1; max 2 -> exit from held 2
    h = spec([cmp(CLOSE, ">", {"value": 1})], [{"rule": "max_holding_days", "value": 2}])
    assert exit_signals(h, b, b[1].date, Decimal("100")) == [0, 0, 0, 1, 1]
    with pytest.raises(BarError):
        exit_signals(h, b, datetime.date(1999, 1, 1), Decimal("100"))
    with pytest.raises(BarError):
        exit_signals(h, b, b[1].date, Decimal("0"))


def test_rank_tickers():
    u = ("A", "B", "C", "D")
    low = spec([cmp(CLOSE, ">", {"value": 1})], universe=u, rank_by={"indicator": "rsi", "period": 14, "order": "lowest_first"})
    high = spec([cmp(CLOSE, ">", {"value": 1})], universe=u, rank_by={"indicator": "rsi", "period": 14, "order": "highest_first"})
    none = spec([cmp(CLOSE, ">", {"value": 1})], universe=u)
    vals = {"D": Fraction(10), "C": Fraction(5), "A": None, "B": Fraction(5)}
    assert rank_tickers(low, vals) == ["B", "C", "D", "A"]  # tie B/C by universe order, None last
    assert rank_tickers(high, vals) == ["D", "B", "C", "A"]
    assert rank_tickers(none, vals) == ["A", "B", "C", "D"]
    with pytest.raises(ValueError):
        rank_tickers(low, {"ZZZ": Fraction(1)})


def _bar(day, **kw):
    v = dict(date=D0 + datetime.timedelta(days=day), open=Decimal(1), high=Decimal(1), low=Decimal(1),
             close=Decimal(1), volume=1)
    v.update(kw)
    return Bar(**v)


@pytest.mark.parametrize("bad", [
    [_bar(1), _bar(0)],  # out of order
    [_bar(0), _bar(0)],  # duplicate day
    [_bar(0, close=Decimal(0))],
    [_bar(0, low=Decimal(-1))],
    [_bar(0, open=Decimal("NaN"))],
    [_bar(0, high=Decimal("Infinity"))],
    [_bar(0, close=1.5)],  # float
    [_bar(0, close=True)],
    [_bar(0, volume=-1)],
    [_bar(0, volume=1.0)],
    [_bar(0, close=Decimal(2))],  # close above high
    [_bar(0, close=1)],  # int price: market.Bar prices are Decimal
    [_bar(0, date=datetime.datetime(2024, 1, 1))],
])
def test_bad_bars_refused(bad):
    with pytest.raises(BarError):
        entry_signals(spec([cmp(CLOSE, ">", {"value": 1})]), bad)


# ---- no look-ahead, over many seeded random histories and strategies ----

def random_bars(rng, n, start=D0, price=Decimal(100)):
    out, day = [], start
    for _ in range(n):
        day += datetime.timedelta(days=rng.choice([1, 1, 1, 3]))
        o = price
        price = max(Decimal("0.01"), (price * Decimal(1 + rng.uniform(-0.04, 0.04))).quantize(Decimal("0.01")))
        out.append(Bar(day, o, max(o, price) + 1, max(Decimal("0.01"), min(o, price) - 1), price, rng.randint(0, 10**6)))
    return out


def random_operand(rng, allow_value=True):
    kind = rng.choice(["indicator", "field", "value"] if allow_value else ["indicator", "field"])
    if kind == "indicator":
        return {"indicator": rng.choice(["sma", "ema", "rsi", "highest", "lowest"]), "period": rng.randint(2, 20)}
    if kind == "field":
        return {"field": rng.choice(["open", "high", "low", "close"])}
    return {"value": rng.choice([30, 50, 70, 95, 100, 105])}


def random_condition(rng):
    return cmp(random_operand(rng, False), rng.choice(["<", ">", "crosses_above", "crosses_below"]), random_operand(rng))


def random_spec(rng):
    entry = [random_condition(rng) for _ in range(rng.randint(1, 3))]
    exit = [random_condition(rng) for _ in range(rng.randint(0, 1))]
    exit += rng.sample([{"rule": "max_holding_days", "value": rng.randint(2, 10)},
                        {"rule": "stop_loss_pct", "value": rng.choice([2, 5, 8.5])}], rng.randint(1 - len(exit), 2))
    d = {"version": 1, "name": "r", "universe": ["SPY"], "schedule": "daily_after_close",
         "entry": {rng.choice(["all", "any"]): entry}, "exit": {rng.choice(["all", "any"]): exit},
         "sizing": {"type": "percent_of_equity", "value": 100}, "max_positions": 1,
         "rank_by": {"indicator": rng.choice(["rsi", "sma"]), "period": rng.randint(2, 20), "order": "lowest_first"}}
    return parse_spec(d)


def test_future_bars_never_change_past_signals():
    entries = exits = changed_later = 0
    for seed in range(400):
        rng = random.Random(seed)
        s = random_spec(rng)
        bars = random_bars(rng, rng.randint(1, 80))
        k = rng.randrange(len(bars))
        e = rng.randrange(k + 1)
        price = bars[e].open
        future = random_bars(rng, rng.randint(0, 40), bars[k].date, Decimal(rng.randint(5, 300)))
        variants = [bars[:k + 1], bars[:k + 1] + future]

        full_entry = entry_signals(s, bars)
        full_exit = exit_signals(s, bars, bars[e].date, price)
        full_rank = rank_values(s, bars)
        assert full_entry == entry_signals(s, bars)  # same input, same output
        entries += sum(full_entry)
        exits += sum(full_exit)
        for v in variants:
            assert entry_signals(s, v)[:k + 1] == full_entry[:k + 1], seed
            assert exit_signals(s, v, bars[e].date, price)[:k + 1] == full_exit[:k + 1], seed
            assert rank_values(s, v)[:k + 1] == full_rank[:k + 1], seed
        changed_later += entry_signals(s, variants[1])[k + 1:] != full_entry[k + 1:]
    # the test is not vacuous: signals fire, and changing the future does change later days
    assert entries > 500 and exits > 500 and changed_later > 50
