"""Whether a spec's entry and exit conditions hold on each day of one ticker's bars.

Day t only ever reads bars[0..t]. A condition with a None value is false.
crosses_above on day t: yesterday left <= right and today left > right (crosses_below mirrors it).
So touching the line is not a cross, and going from equal to above is one. Same as verify/Agentum.
Indicators are computed on close.
"""
import datetime
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Mapping, Sequence

from strategy.indicators import BY_NAME
from strategy.spec import (FIELDS, Comparison, FieldRef, Group, Indicator, MaxHoldingDays,
                           StopLossPct, StrategySpec, Value)

Number = Decimal | int | Fraction


@dataclass(frozen=True)
class Bar:
    date: datetime.date
    open: Number
    high: Number
    low: Number
    close: Number
    volume: Number


class BarError(ValueError):
    pass


def _exact(x, what: str, allow_zero: bool = False) -> Fraction:
    # Floats are refused: prices arrive as Decimal from PriceProvider.
    if isinstance(x, bool) or not isinstance(x, (Decimal, int, Fraction)):
        raise BarError(f"{what} must be a Decimal or whole number.")
    if isinstance(x, Decimal) and not x.is_finite():
        raise BarError(f"{what} must be finite.")
    f = Fraction(x)
    if f < 0 or (f == 0 and not allow_zero):
        raise BarError(f"{what} must be {'zero or more' if allow_zero else 'positive'}.")
    return f


class _Columns:
    """Checked bars as exact columns, with indicator results cached per (name, period)."""

    def __init__(self, bars: Sequence[Bar]):
        self.dates = []
        for i, b in enumerate(bars):
            if not isinstance(b, Bar) or type(b.date) is not datetime.date:
                raise BarError(f"Bar {i} must be a Bar with a datetime.date.")
            if self.dates and b.date <= self.dates[-1]:
                raise BarError(f"Bar {i} ({b.date}) is not after the previous bar. Bars must be in date order with no duplicates.")
            self.dates.append(b.date)
        self.cols = {f: [_exact(getattr(b, f), f"Bar {i} {f}", allow_zero=f == "volume")
                         for i, b in enumerate(bars)] for f in FIELDS}
        self._cache = {}

    def indicator(self, name: str, period: int) -> list:
        key = (name, period)
        if key not in self._cache:
            self._cache[key] = BY_NAME[name](self.cols["close"], period)
        return self._cache[key]

    def at(self, operand, t: int) -> Fraction | None:
        if t < 0:
            return None
        if isinstance(operand, Value):
            return operand.fraction
        if isinstance(operand, FieldRef):
            return self.cols[operand.field][t]
        assert isinstance(operand, Indicator)
        return self.indicator(operand.indicator, operand.period)[t]


def _lt(a, b) -> bool:
    return a is not None and b is not None and a < b


def _holds(cond, c: _Columns, t: int, held: int | None, entry_price: Fraction | None) -> bool:
    if isinstance(cond, MaxHoldingDays):
        return held is not None and held >= cond.value
    if isinstance(cond, StopLossPct):
        # Equality triggers: close exactly at the stop level sells.
        return held is not None and c.cols["close"][t] <= entry_price * (1 - Fraction(str(cond.value)) / 100)
    assert isinstance(cond, Comparison)
    a, b = c.at(cond.left, t), c.at(cond.right, t)
    if cond.op == "<":
        return _lt(a, b)
    if cond.op == ">":
        return _lt(b, a)
    a0, b0 = c.at(cond.left, t - 1), c.at(cond.right, t - 1)
    if a0 is None or b0 is None:
        return False
    if cond.op == "crosses_above":
        return a0 <= b0 and _lt(b, a)
    return a0 >= b0 and _lt(a, b)


def _group(g: Group, c: _Columns, t: int, held=None, entry_price=None) -> bool:
    results = (_holds(cond, c, t, held, entry_price) for cond in g.conditions)
    return all(results) if g.all is not None else any(results)


def entry_signals(spec: StrategySpec, bars: Sequence[Bar]) -> list[bool]:
    """True on day t when the entry conditions hold at t's close (fill would be t+1's open)."""
    c = _Columns(bars)
    return [_group(spec.entry, c, t) for t in range(len(bars))]


def exit_signals(spec: StrategySpec, bars: Sequence[Bar], entry_date: datetime.date,
                 entry_price: Number) -> list[bool]:
    """For a position bought at entry_price on entry_date's open: True on day t when the exit
    conditions hold at t's close. Days before entry_date are False. Holding days count bars,
    so held = 0 on the entry day itself."""
    c = _Columns(bars)
    price = _exact(entry_price, "entry_price")
    if entry_date not in c.dates:
        raise BarError("entry_date is not one of the bar dates.")
    e = c.dates.index(entry_date)
    return [t >= e and _group(spec.exit, c, t, t - e, price) for t in range(len(bars))]


def rank_values(spec: StrategySpec, bars: Sequence[Bar]) -> list[Fraction | None]:
    """The rank_by indicator on each day, or all None when the spec has no rank_by."""
    if spec.rank_by is None:
        return [None] * len(bars)
    return list(_Columns(bars).indicator(spec.rank_by.indicator, spec.rank_by.period))


def rank_tickers(spec: StrategySpec, values: Mapping[str, Fraction | None]) -> list[str]:
    """Order candidate tickers for buying. rank_by first (missing values last), then universe order."""
    order = {t: i for i, t in enumerate(spec.universe)}
    unknown = [t for t in values if t not in order]
    if unknown:
        raise ValueError(f"{len(unknown)} candidate ticker(s) are not in the universe.")
    if spec.rank_by is None:
        return sorted(values, key=order.__getitem__)
    sign = 1 if spec.rank_by.order == "lowest_first" else -1
    return sorted(values, key=lambda t: (values[t] is None, sign * (values[t] or 0), order[t]))
