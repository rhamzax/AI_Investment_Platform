"""The backtester, exactly as docs/design/M1-2.md says. Pure: no network, clock, database or randomness."""
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from fractions import Fraction
from math import floor
from typing import Mapping, Sequence

from backtest.engine import (BUY_SLIPPAGE, Account, ClosedPosition, decide_orders, decide_same_day,
                             fill_orders, fill_same_day, mark)
from market.base import Bar
from strategy.signals import Columns, Signals
from strategy.spec import Comparison, FieldRef, StrategySpec, Value

START_CASH = Fraction(100_000)
HELD_OUT_PCT = 30
MIN_TRADES = 30


@dataclass(frozen=True)
class SpyStats:
    return_pct: Decimal
    max_drawdown_pct: Decimal
    sharpe: Decimal | None


@dataclass(frozen=True)
class PeriodResult:
    start: date
    end: date
    return_pct: Decimal
    max_drawdown_pct: Decimal
    trades: int
    win_rate_pct: Decimal | None
    sharpe: Decimal | None
    spy: SpyStats
    vs_spy_points: Decimal  # return_pct minus spy.return_pct, taken before either is rounded


@dataclass(frozen=True)
class Trade:
    ticker: str
    buy_date: date
    shares: int
    buy_price: Decimal
    sell_date: date
    sell_price: Decimal
    profit: Decimal
    condition: str
    return_pct: Decimal  # sell price over buy price (slippage included), in percent


@dataclass(frozen=True)
class OpenTrade:
    """A position still held on the last day: valued at the last close, nothing sold, no sell slippage."""
    ticker: str
    buy_date: date
    shares: int
    buy_price: Decimal
    last_close: Decimal
    return_pct: Decimal  # last close over buy price (slippage included), in percent


@dataclass(frozen=True)
class BacktestResult:
    in_sample: PeriodResult
    held_out: PeriodResult
    split_date: date
    curve: tuple[tuple[date, Decimal, Decimal], ...]
    trades: tuple[Trade, ...]
    warnings: tuple[str, ...]
    vs_spy_points: Decimal  # whole run, start to end
    spy_return_pct: Decimal  # SPY over the whole run, start to end
    open_positions: tuple[OpenTrade, ...] = ()  # not counted in trades, win rate or any return above
    slippage_paid: Decimal = Decimal(0)  # dollars, every fill: shares times |slipped price - raw price|


def _round(x: Fraction, places: int) -> Decimal:
    return Decimal(round(x * 10 ** places)).scaleb(-places)  # round() on a Fraction is exact, half to even


def _return_pct(start: Fraction, values: Sequence[Fraction]) -> Decimal:
    return _round((values[-1] / start - 1) * 100, 2)


def _vs_spy(start, values, spy_start, spy_values) -> Decimal:
    return _round((values[-1] / start - spy_values[-1] / spy_start) * 100, 2)


def _drawdown_pct(start: Fraction, values: Sequence[Fraction]) -> Decimal:
    peak, worst = start, Fraction(0)
    for v in values:
        peak = max(peak, v)
        worst = max(worst, (peak - v) / peak)
    return _round(worst * 100, 2)


def _sharpe(start: Fraction, values: Sequence[Fraction]) -> Decimal | None:
    # shortcut: 60-digit Decimal, not Fraction, because exact sums of thousands of ratios get huge.
    # Deterministic, and wrong at 2 places only if the true value is within 1e-50 of a rounding edge.
    with localcontext(prec=60):
        series = [Decimal(v.numerator) / v.denominator for v in [start, *values]]
        r = [b / a - 1 for a, b in zip(series, series[1:])]
        if len(r) < 2:
            return None
        mean = sum(r) / len(r)
        var = sum((x - mean) ** 2 for x in r) / (len(r) - 1)
        if var == 0:
            return None
        sharpe = mean / var.sqrt() * Decimal(252).sqrt()
    return sharpe.quantize(Decimal("0.01"), ROUND_HALF_EVEN)


def _period(days, values, start, spy_values, spy_start, closed) -> PeriodResult:
    wins = sum(c.sell_price > c.buy_price for c in closed)
    return PeriodResult(
        start=days[0], end=days[-1],
        return_pct=_return_pct(start, values), max_drawdown_pct=_drawdown_pct(start, values),
        trades=len(closed),
        win_rate_pct=_round(Fraction(wins * 100, len(closed)), 2) if closed else None,
        sharpe=_sharpe(start, values),
        spy=SpyStats(_return_pct(spy_start, spy_values), _drawdown_pct(spy_start, spy_values),
                     _sharpe(spy_start, spy_values)),
        vs_spy_points=_vs_spy(start, values, spy_start, spy_values))


def _num(v) -> str:
    return format(Decimal(str(v)).normalize(), "f")  # the spec's exact number: 1234.5678, 100, 8.5


def _describe(cond) -> str:
    if isinstance(cond, str):
        return cond  # next_open or same_close: the schedule sold it
    if isinstance(cond, Comparison):
        def side(x):
            if isinstance(x, Value):
                return _num(x.value)
            s = x.field if isinstance(x, FieldRef) else \
                f"{x.indicator}({x.period})" if x.of is None else f"{x.indicator}({x.of},{x.period})"
            s += f"[{x.days_ago} days ago]" if x.days_ago else ""
            return s if x.times is None else f"{_num(x.times)}*{s}"
        return f"{side(cond.left)} {cond.op} {side(cond.right)}"
    return f"{cond.rule} {_num(cond.value)}"


def _trade(c: ClosedPosition) -> Trade:
    return Trade(c.ticker, c.buy_date, c.shares, _round(c.buy_price, 4), c.sell_date, _round(c.sell_price, 4),
                 _round(c.shares * (c.sell_price - c.buy_price), 2), " and ".join(map(_describe, c.reason)),
                 _round((c.sell_price / c.buy_price - 1) * 100, 2))


def run_backtest(spec: StrategySpec, bars: Mapping[str, Sequence[Bar]], spy: Sequence[Bar],
                 start: date, end: date) -> BacktestResult:
    """One continuous run from $100,000 over the SPY dates from start to end. Bars before start
    only warm up indicators; bars after end are never read for any day up to end."""
    if not isinstance(spec, StrategySpec):
        raise TypeError("spec must be a StrategySpec.")
    if start > end:
        raise ValueError("start must not be after end.")
    if set(bars) != set(spec.universe):
        raise ValueError("bars must have exactly one entry per ticker in the universe.")
    spy_cols = Columns(spy)
    days = [d for d in spy_cols.dates if start <= d <= end]
    n = len(days)
    held = n * HELD_OUT_PCT // 100
    if held < 1:
        raise ValueError("Need at least 4 SPY trading days between start and end, so both periods have days.")
    signals = {t: Signals(spec, bars[t]) for t in spec.universe}

    account = Account(cash=START_CASH)
    spy_price = spy_cols.cols["open"][spy_cols.index[days[0]]] * BUY_SLIPPAGE
    spy_shares = floor(START_CASH / spy_price)
    spy_cash = START_CASH - spy_shares * spy_price
    values, spy_values, closed = [], [], []
    same_day = spec.schedule != "daily_after_close"
    for day in days:
        today = {t: bars[t][s.index[day]] for t, s in signals.items() if day in s.index}
        closed += (fill_same_day(spec, account, day, today) if same_day
                   else fill_orders(account, day, today, spec.max_positions))
        value = mark(account, today)
        values.append(value)
        spy_values.append(spy_cash + spy_shares * spy_cols.cols["close"][spy_cols.index[day]])
        (decide_same_day if same_day else decide_orders)(spec, account, day, signals, value)
    # Orders decided on the last day are never filled; open positions stay open.

    k = n - held
    split = days[k]
    in_sample = _period(days[:k], values[:k], START_CASH, spy_values[:k], START_CASH,
                        [c for c in closed if c.sell_date < split])
    held_out = _period(days[k:], values[k:], values[k - 1], spy_values[k:], spy_values[k - 1],
                       [c for c in closed if c.sell_date >= split])
    curve = tuple((days[i], _round(values[i], 2), _round(spy_values[i], 2)) for i in range(n)
                  if i in (0, n - 1) or days[i].isocalendar()[:2] != days[i + 1].isocalendar()[:2])
    warnings = (("too_few_trades",) if len(closed) < MIN_TRADES else ()) + \
               (("open_positions",) if account.positions else ()) + \
               (("daily_trading_costs",) if same_day else ())
    return BacktestResult(in_sample, held_out, split, curve, tuple(map(_trade, closed)), warnings,
                          _vs_spy(START_CASH, values, START_CASH, spy_values), _return_pct(START_CASH, spy_values),
                          tuple(OpenTrade(t, p.buy_date, p.shares, _round(p.buy_price, 4),
                                          _round(account.last_close[t], 4),
                                          _round((account.last_close[t] / p.buy_price - 1) * 100, 2))
                                for t, p in account.positions.items()),
                          _round(account.slippage, 2))
