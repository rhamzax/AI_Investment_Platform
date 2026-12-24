"""Whether a spec's entry and exit conditions hold on each day of one ticker's bars.

Day t only ever reads bars[0..t]. A condition with a None value is false.
crosses_above on day t: yesterday left <= right and today left > right (crosses_below mirrors it).
So touching the line is not a cross, and going from equal to above is one. Same as verify/Agentum.
Indicators are computed on close unless `of` names another field. `days_ago` reads bar t-n
(None before the first bar), and crosses_* shifts both of its days. `times` multiplies exactly.
"""
import datetime
from decimal import Decimal
from fractions import Fraction
from functools import lru_cache
from typing import Mapping, Sequence

from market.base import BadDataError, Bar, check_bar
from strategy.indicators import BY_NAME
from strategy.spec import (FIELDS, Comparison, FieldRef, Group, Indicator, MaxHoldingDays,
                           StopLossPct, StrategySpec, GainTargetPct, Value)

Number = Decimal | int | Fraction


class BarError(ValueError):
    pass


def _exact(x, what: str) -> Fraction:
    # Floats are refused: prices arrive as Decimal from PriceProvider.
    if isinstance(x, bool) or not isinstance(x, (Decimal, int, Fraction)):
        raise BarError(f"{what} must be a Decimal or whole number.")
    if isinstance(x, Decimal) and not x.is_finite():
        raise BarError(f"{what} must be finite.")
    if x <= 0:
        raise BarError(f"{what} must be positive.")
    return Fraction(x)


class Columns:
    """Checked bars as exact columns, with indicator results cached per (name, period)."""

    def __init__(self, bars: Sequence[Bar]):
        self.dates = []
        for i, b in enumerate(bars):
            if not isinstance(b, Bar) or type(b.date) is not datetime.date:
                raise BarError(f"Bar {i} must be a market.Bar with a datetime.date.")
            if not all(type(getattr(b, f)) is Decimal for f in FIELDS[:4]) or type(b.volume) is not int:
                raise BarError(f"Bar {i} ({b.date}) prices must be Decimal and volume an int.")
            try:
                check_bar("bar", b)  # the one place bar numbers are checked
            except BadDataError:
                raise BarError(f"Bar {i} ({b.date}) has bad or inconsistent numbers.") from None
            if self.dates and b.date <= self.dates[-1]:
                raise BarError(f"Bar {i} ({b.date}) is not after the previous bar. Bars must be in date order with no duplicates.")
            self.dates.append(b.date)
        self.index = {d: i for i, d in enumerate(self.dates)}
        self.cols = {f: [Fraction(getattr(b, f)) for b in bars] for f in FIELDS}
        self._cache = {}

    def indicator(self, name: str, period: int, of: str = "close") -> list:
        key = (name, period, of)
        if key not in self._cache:
            self._cache[key] = BY_NAME[name](self.cols[of], period)
        return self._cache[key]

    def at(self, operand, t: int) -> Fraction | None:
        if t < 0:
            return None
        if isinstance(operand, Value):
            return _value(operand.value)
        t -= operand.days_ago or 0
        if t < 0:
            return None  # not enough history: the condition is false
        if isinstance(operand, FieldRef):
            v = self.cols[operand.field][t]
        else:
            assert isinstance(operand, Indicator)
            v = self.indicator(operand.indicator, operand.period, operand.of or "close")[t]
        k = operand.times_fraction
        return v if v is None or k is None else v * k


@lru_cache(maxsize=256)
def _value(x: float) -> Fraction:
    return Fraction(str(x))  # as Value.fraction, parsed once per constant instead of once per day


def _lt(a, b) -> bool:
    return a is not None and b is not None and a < b


def exit_level(cond: StopLossPct | GainTargetPct, entry_price: Fraction) -> Fraction:
    """The close at which stop_loss_pct (at or below) or gain_target_pct (at or above) sells."""
    pct = Fraction(str(cond.value)) / 100
    return entry_price * (1 - pct if isinstance(cond, StopLossPct) else 1 + pct)


def _holds(cond, c: Columns, t: int, held: int | None, entry_price: Fraction | None) -> bool:
    if isinstance(cond, MaxHoldingDays):
        return held is not None and held >= cond.value
    if isinstance(cond, StopLossPct):
        # Equality triggers: close exactly at the stop level sells.
        return held is not None and c.cols["close"][t] <= exit_level(cond, entry_price)
    if isinstance(cond, GainTargetPct):
        # Equality triggers, like the stop.
        return held is not None and c.cols["close"][t] >= exit_level(cond, entry_price)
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


def _bits(conds, c: Columns, t: int, held=None, entry_price=None) -> int:
    """Bit k is set when conds[k] holds on day t."""
    return sum(1 << k for k, x in enumerate(conds) if _holds(x, c, t, held, entry_price))


def _group_reason(g: Group, bits: int) -> tuple | None:
    """The conditions that make the group hold, from its bits, or None when it does not hold."""
    if g.all is not None:
        return g.all if bits == (1 << len(g.all)) - 1 else None
    return next(((x,) for k, x in enumerate(g.any) if bits >> k & 1), None)


class Signals:
    """One ticker's bars, checked once. Every indicator is computed once and shared by all days
    and trades, so a backtest asks for signals day by day without recomputing anything.
    Each day's conditions are worked out once and shared by the decision and the daily record."""

    def __init__(self, spec: StrategySpec, bars: Sequence[Bar] | Columns):
        self.spec = spec
        self.c = bars if isinstance(bars, Columns) else Columns(bars)  # Columns: already checked, cache shared
        self.dates, self.index = self.c.dates, self.c.index
        self._entry_conds = spec.entry.conditions if spec.entry else ()
        self._entry_bits = {}  # t -> bits; entry conditions never depend on a position
        self._exit_last = (None, 0)  # ((t, held, entry_price), bits): the decision, then the record, ask in turn

    def _entry(self, t: int) -> int:
        if t not in self._entry_bits:
            self._entry_bits[t] = _bits(self._entry_conds, self.c, t)
        return self._entry_bits[t]

    def _exit(self, t: int, held: int, entry_price: Fraction) -> int:
        key = (t, held, entry_price)
        if self._exit_last[0] != key:
            self._exit_last = (key, _bits(self.spec.exit.conditions, self.c, t, held, entry_price))
        return self._exit_last[1]

    def entry(self, t: int) -> bool:
        # No entry group (overnight, open_to_close only) means every day that has a bar.
        return self.spec.entry is None or _group_reason(self.spec.entry, self._entry(t)) is not None

    def exit_reason(self, t: int, held: int, entry_price: Fraction) -> tuple | None:
        """The exit conditions that hold on day t for a position held `held` bars, or None."""
        if self.spec.exit is None:
            return None  # the schedule is the exit
        return _group_reason(self.spec.exit, self._exit(t, held, entry_price))

    def mask(self, t: int, held: int | None = None, entry_price: Fraction | None = None) -> int:
        """Bit k is condition k from _holds: entry conditions first, then exit (only when held)."""
        bits = self._entry(t)
        if self.spec.exit and held is not None:
            bits |= self._exit(t, held, entry_price) << len(self._entry_conds)
        return bits

    def rank(self, t: int) -> Fraction | None:
        r = self.spec.rank_by
        return None if r is None else self.c.indicator(r.indicator, r.period)[t]


def entry_signals(spec: StrategySpec, bars: Sequence[Bar] | Columns) -> list[bool]:
    """True on day t when the entry conditions hold at t's close (fill would be t+1's open)."""
    s = Signals(spec, bars)
    return [s.entry(t) for t in range(len(s.dates))]


def exit_signals(spec: StrategySpec, bars: Sequence[Bar], entry_date: datetime.date,
                 entry_price: Number) -> list[bool]:
    """For a position bought at entry_price on entry_date's open: True on day t when the exit
    conditions hold at t's close. Days before entry_date are False. Holding days count bars,
    so held = 0 on the entry day itself."""
    s = Signals(spec, bars)
    price = _exact(entry_price, "entry_price")
    if entry_date not in s.index:
        raise BarError("entry_date is not one of the bar dates.")
    e = s.index[entry_date]
    return [t >= e and s.exit_reason(t, t - e, price) is not None for t in range(len(bars))]


def rank_values(spec: StrategySpec, bars: Sequence[Bar]) -> list[Fraction | None]:
    """The rank_by indicator on each day, or all None when the spec has no rank_by."""
    s = Signals(spec, bars)
    return [s.rank(t) for t in range(len(bars))]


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
