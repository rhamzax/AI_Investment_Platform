"""The backtester, exactly as docs/design/M1-2.md says. Pure: no network, clock, database or randomness."""
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from fractions import Fraction
from math import floor
from typing import Mapping, Sequence

from backtest.engine import (BUY_SLIPPAGE, SELL_SLIPPAGE, Account, ClosedPosition, Log, decide_orders,
                             decide_same_day, fill_orders, fill_same_day, mark)
from market.base import Bar
from strategy.signals import Columns, Signals
from strategy.spec import Comparison, CorePositionSpec, FieldRef, StrategySpec, Value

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
    hold_return_pct: Decimal | None = None  # Core Position only: the fund bought and held, same dates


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
class ComparisonRow:
    """One line of the opening table: the whole run, from the same start money on the same dates."""
    name: str  # "Strategy", "SPY" or the benchmark ticker
    start_value: Decimal
    end_value: Decimal
    return_pct: Decimal
    cagr_pct: Decimal | None  # (end / start) ^ (365.25 / calendar days) - 1; None under 365 calendar days
    max_drawdown_pct: Decimal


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
    record: dict | None = field(default=None, repr=False)  # M1-23 daily record, JSON-ready; see backtest/explain.py
    # M1-26: Strategy, SPY, then each benchmark kept, in the order given. curve points carry the
    # kept benchmarks' values after SPY's, in the same order.
    comparison: tuple[ComparisonRow, ...] = ()
    # Core Position only (M1-24): the fund bought and held from the same start money; curve points carry it after SPY.
    hold_ticker: str | None = None
    hold_return_pct: Decimal | None = None
    next_orders: dict | None = None
    # M1-27 A2: None unless asked for (they cost a run each). See backtest/baselines.py.
    baselines: tuple["BaselineRow", ...] | None = None


@dataclass(frozen=True)
class BaselineRow:
    """A fixed rule set run by the same engine on the strategy's tickers, dates and money."""
    name: str
    start_value: Decimal
    end_value: Decimal
    return_pct: Decimal
    cagr_pct: Decimal | None
    max_drawdown_pct: Decimal
    sharpe: Decimal | None
    trades: int  # closed trades; positions still held at the end are not counted
    params: str


def _round(x: Fraction, places: int) -> Decimal:
    return Decimal(round(x * 10 ** places)).scaleb(-places)  # round() on a Fraction is exact, half to even


def _return_pct(start: Fraction, values: Sequence[Fraction]) -> Decimal:
    return _round((values[-1] / start - 1) * 100, 2)


def _vs_spy(start, values, spy_start, spy_values) -> Decimal:
    return _round((values[-1] / start - spy_values[-1] / spy_start) * 100, 2)


def _f(x, places: int) -> float | None:
    """The record's JSON number: exact half-to-even like _round, without Fraction's gcd on huge rsi/ema terms."""
    if x is None:
        return None
    q, r = divmod(x.numerator * 10 ** places, x.denominator)
    if 2 * r > x.denominator or (2 * r == x.denominator and q % 2):
        q += 1
    return float(Decimal(q).scaleb(-places))


def _drawdown(start: Fraction, values: Sequence[Fraction]):
    """The largest fall from a peak, and where: (fall, (peak index or None for start, trough index, peak, trough))."""
    peak, worst, peak_i, at = start, Fraction(0), None, (None, None, start, start)
    for i, v in enumerate(values):
        if v > peak:
            peak, peak_i = v, i
        fall = (peak - v) / peak
        if fall > worst:
            worst, at = fall, (peak_i, i, peak, v)
    return worst, at


RF_MAX_AGE_DAYS = 7  # a risk-free rate older than this (calendar days) is a gap, not carried forward


def daily_risk_free(days: Sequence[date], yields_pct: Mapping[date, Decimal]) -> list[Decimal]:
    """M1-27 A3: the daily risk-free rate for the return ending on each day. It is the annual yield
    in percent (DTB3, as FRED gives it) dated before that day, the latest one, turned into a daily
    rate as (1 + y)^(1/252) - 1. Bond holidays differ from stock holidays, so the latest rate up to
    RF_MAX_AGE_DAYS old is used; an older or missing one raises, never guessed."""
    known = sorted(yields_pct.items())
    out, j = [], -1
    with localcontext(prec=60):
        for d in days:
            while j + 1 < len(known) and known[j + 1][0] < d:
                j += 1
            if j < 0 or (d - known[j][0]).days > RF_MAX_AGE_DAYS:
                raise ValueError(f"No risk-free rate in the {RF_MAX_AGE_DAYS} days before {d}.")
            y = Decimal(known[j][1]) / 100
            out.append(((1 + y).ln() / 252).exp() - 1)
    return out


def _sharpe(start: Fraction, values: Sequence[Fraction], rf: Sequence[Decimal] | None = None):
    """(sharpe or None, number of daily returns, mean daily return, sd of daily returns).
    rf: one daily risk-free rate per value (daily_risk_free); the returns are then r - rf.
    Without it rf is 0, and every number is exactly what it was before rf existed."""
    # shortcut: 60-digit Decimal, not Fraction, because exact sums of thousands of ratios get huge.
    # Deterministic, and wrong at 2 places only if the true value is within 1e-50 of a rounding edge.
    with localcontext(prec=60):
        series = [Decimal(v.numerator) / v.denominator for v in [start, *values]]
        r = [b / a - 1 for a, b in zip(series, series[1:])]
        if rf is not None:
            r = [x - f for x, f in zip(r, rf, strict=True)]
        if len(r) < 2:
            return None, len(r), None, None
        mean = sum(r) / len(r)
        var = sum((x - mean) ** 2 for x in r) / (len(r) - 1)
        if var == 0:
            return None, len(r), mean, Decimal(0)
        sd = var.sqrt()
        sharpe = mean / sd * Decimal(252).sqrt()
    return sharpe.quantize(Decimal("0.01"), ROUND_HALF_EVEN), len(r), mean, sd


def _cagr(days, end_value: Fraction, start: Fraction = START_CASH) -> Decimal | None:
    span = (days[-1] - days[0]).days
    if span < 365:
        return None
    # shortcut: 60-digit Decimal ln/exp, as _sharpe; wrong at 2 places only within 1e-50 of a rounding edge.
    with localcontext(prec=60):
        ratio = Decimal((end_value / start).numerator) / (end_value / start).denominator
        cagr = ((ratio.ln() * Decimal("365.25") / span).exp() - 1) * 100
    return cagr.quantize(Decimal("0.01"), ROUND_HALF_EVEN)


def _row(name: str, days, values: Sequence[Fraction], start: Fraction = START_CASH) -> ComparisonRow:
    worst, _ = _drawdown(start, values)
    return ComparisonRow(name, _round(start, 2), _round(values[-1], 2), _return_pct(start, values),
                         _cagr(days, values[-1], start), _round(worst * 100, 2))


def _hold(cols: Columns, days, start: Fraction = START_CASH):
    """A benchmark bought at the first day's open exactly as SPY is, then held. A day without a bar
    keeps the last known close, as mark() does. The caller checks the first day has a bar."""
    raw = cols.cols["open"][cols.index[days[0]]]
    price = raw * BUY_SLIPPAGE
    shares = floor(start / price)
    cash = start - shares * price
    values, close = [], None
    for d in days:
        i = cols.index.get(d)
        close = close if i is None else cols.cols["close"][i]
        values.append(cash + shares * close)
    return {"raw": raw, "price": price, "shares": shares, "cash": cash, "values": values}


def _stats(days, start: Fraction, values: Sequence[Fraction], rf=None):
    """Return, drawdown and Sharpe, each with the working it was rounded from."""
    worst, (peak_i, trough_i, peak, trough) = _drawdown(start, values)
    sharpe, n, mean, sd = _sharpe(start, values, rf)
    ret, dd = _return_pct(start, values), _round(worst * 100, 2)
    work = {"start_value": _f(start, 2), "end_value": _f(values[-1], 2), "return": float(values[-1] / start - 1),
            "return_pct": float(ret),
            "drawdown": {"peak_date": None if peak_i is None else days[peak_i].isoformat(), "peak": _f(peak, 2),
                         "trough_date": None if trough_i is None else days[trough_i].isoformat(),
                         "trough": _f(trough, 2), "fall": float(worst), "pct": float(dd)},
            "sharpe": {"returns": n, "mean_daily": None if mean is None else float(mean),
                       "sd_daily": None if sd is None else float(sd), "value": None if sharpe is None else float(sharpe)}}
    if rf is not None:
        work["sharpe"]["minus_risk_free"] = True  # mean and sd above are of r - rf
    return ret, dd, sharpe, work


def _period(days, values, start, spy_values, spy_start, closed, rf=None) -> tuple[PeriodResult, dict]:
    wins = sum(c.sell_price > c.buy_price for c in closed)
    ret, dd, sharpe, work = _stats(days, start, values, rf)
    spy_ret, spy_dd, spy_sharpe, spy_work = _stats(days, spy_start, spy_values, rf)
    win_rate = _round(Fraction(wins * 100, len(closed)), 2) if closed else None
    vs = _vs_spy(start, values, spy_start, spy_values)
    work.update(start_date=days[0].isoformat(), end_date=days[-1].isoformat(), trades=len(closed), wins=wins,
                win_rate_pct=None if win_rate is None else float(win_rate), spy=spy_work, vs_spy_points=float(vs))
    return PeriodResult(start=days[0], end=days[-1], return_pct=ret, max_drawdown_pct=dd, trades=len(closed),
                        win_rate_pct=win_rate, sharpe=sharpe, spy=SpyStats(spy_ret, spy_dd, spy_sharpe),
                        vs_spy_points=vs), work


def _num(v) -> str:
    return format(Decimal(str(v)).normalize(), "f")  # the spec's exact number: 1234.5678, 100, 8.5


def operand_key(x) -> str:
    """How an operand is written in trade reasons and in the daily record: close, rsi(14), sma(high,20)[1 days ago]."""
    if isinstance(x, Value):
        return _num(x.value)
    s = x.field if isinstance(x, FieldRef) else \
        f"{x.indicator}({x.period})" if x.of is None else f"{x.indicator}({x.of},{x.period})"
    s += f"[{x.days_ago} days ago]" if x.days_ago else ""
    return s if x.times is None else f"{_num(x.times)}*{s}"


def _describe(cond) -> str:
    if isinstance(cond, str):
        return cond  # next_open or same_close: the schedule sold it
    if isinstance(cond, Comparison):
        return f"{operand_key(cond.left)} {cond.op} {operand_key(cond.right)}"
    return f"{cond.rule} {_num(cond.value)}"


def conditions(spec: StrategySpec) -> tuple:
    """Every condition in mask bit order: entry first, then exit."""
    return (spec.entry.conditions if spec.entry else ()) + (spec.exit.conditions if spec.exit else ())


def recorded_operands(spec: StrategySpec) -> dict:
    """Each non-constant operand once, by key. crosses_* also reads the day before, which is the
    same operand one more day ago, so that is recorded too."""
    out = {}
    for cond in conditions(spec):
        if isinstance(cond, Comparison):
            for x in (cond.left, cond.right):
                if not isinstance(x, Value):
                    out.setdefault(operand_key(x), x)
                    if cond.op.startswith("crosses"):
                        prev = x.model_copy(update={"days_ago": (x.days_ago or 0) + 1})
                        out.setdefault(operand_key(prev), prev)
    return out


def _trade(c: ClosedPosition) -> Trade:
    return Trade(c.ticker, c.buy_date, c.shares, _round(c.buy_price, 4), c.sell_date, _round(c.sell_price, 4),
                 _round(c.shares * (c.sell_price - c.buy_price), 2), " and ".join(map(_describe, c.reason)),
                 _round((c.sell_price / c.buy_price - 1) * 100, 2))


def run_backtest(spec: StrategySpec, bars: Mapping[str, Sequence[Bar]], spy: Sequence[Bar],
                 start: date, end: date, benchmarks: Mapping[str, Sequence[Bar]] = {},
                 risk_free: Mapping[date, Decimal] | None = None, baselines: bool = False) -> BacktestResult:
    """One continuous run from $100,000 over the SPY dates from start to end. Bars before start
    only warm up indicators; bars after end are never read for any day up to end.
    benchmarks (e.g. {"QQQ": bars}) are bought and held like SPY; one without a bar on the first
    day is left out, never guessed, with the warning benchmark_left_out.
    risk_free: annual yields in percent by date (see daily_risk_free); Sharpe is then of r - rf.
    baselines=True also runs backtest/baselines.py; it costs about one more run per baseline."""
    if isinstance(spec, CorePositionSpec):
        from backtest.core_position import run_core_position  # imports this module, so imported here
        if set(bars) != {spec.ticker}:
            raise ValueError("bars must have exactly one entry, for the spec's ticker.")
        r = run_core_position(spec, bars[spec.ticker], spy, start, end, risk_free=risk_free)  # shortcut: benchmarks ignored; the fund held is the comparison
        if baselines:
            from backtest.baselines import run_baselines
            rows, left_out = run_baselines([spec.ticker], bars, spy, start, end, risk_free, 2 * spec.fraction("base"))
            r = replace(r, baselines=rows, warnings=r.warnings + left_out)
        return r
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
    bench_cols = {name: Columns(b) for name, b in benchmarks.items()}
    bench = {name: _hold(c, days) for name, c in bench_cols.items() if days[0] in c.index}

    account = Account(cash=START_CASH, log=Log())
    spy_price = spy_cols.cols["open"][spy_cols.index[days[0]]] * BUY_SLIPPAGE
    spy_shares = floor(START_CASH / spy_price)
    spy_cash = START_CASH - spy_shares * spy_price
    values, spy_values, closed = [], [], []
    same_day = spec.schedule != "daily_after_close"
    # The daily record (M1-23): engine state after each day's decisions, nothing recomputed later.
    di = {d: i for i, d in enumerate(days)}
    ui = {t: i for i, t in enumerate(spec.universe)}
    operands = recorded_operands(spec)
    cash_rec, held_rec = [], []
    per_ticker = {t: {"close": [], "values": {key: [] for key in operands}, "mask": []} for t in spec.universe}
    for day in days:
        today = {t: bars[t][s.index[day]] for t, s in signals.items() if day in s.index}
        closed += (fill_same_day(spec, account, day, today) if same_day
                   else fill_orders(account, day, today, spec.max_positions))
        value = mark(account, today)
        values.append(value)
        spy_values.append(spy_cash + spy_shares * spy_cols.cols["close"][spy_cols.index[day]])
        (decide_same_day if same_day else decide_orders)(spec, account, day, signals, value)

        cash_rec.append(_f(account.cash, 2))
        held_rec.append([[ui[tk], p.shares, _f(p.buy_price, 4), di[p.buy_date],
                          signals[tk].index[day] - signals[tk].index[p.buy_date] if day in signals[tk].index else None,
                          _f(p.shares * account.last_close[tk], 2)] for tk, p in account.positions.items()])
        for tk, s in signals.items():
            rec, t = per_ticker[tk], s.index.get(day)
            pos = account.positions.get(tk)
            rec["close"].append(None if t is None else _f(s.c.cols["close"][t], 4))
            rec["mask"].append(None if t is None else
                               s.mask(t, *((t - s.index[pos.buy_date], pos.buy_price) if pos else ())))
            for key, op in operands.items():
                rec["values"][key].append(None if t is None else _f(s.c.at(op, t), 4))
    # Orders decided on the last day are never filled; open positions stay open.

    k = n - held
    split = days[k]
    rf = None if risk_free is None else daily_risk_free(days, risk_free)
    in_sample, in_work = _period(days[:k], values[:k], START_CASH, spy_values[:k], START_CASH,
                                 [c for c in closed if c.sell_date < split], rf and rf[:k])
    held_out, out_work = _period(days[k:], values[k:], values[k - 1], spy_values[k:], spy_values[k - 1],
                                 [c for c in closed if c.sell_date >= split], rf and rf[k:])
    log = account.log
    record = {
        "format": 1,
        "days": {"dates": [d.isoformat() for d in days], "tickers": list(spec.universe),
                 "split_date": split.isoformat(), "start_cash": float(START_CASH),
                 "value": [_f(v, 2) for v in values], "spy": [_f(v, 2) for v in spy_values],
                 "cash": cash_rec, "held": held_rec,
                 "fills": [[di[d], ui[tk], side, at, shares, _f(raw, 4), _f(price, 4), di[decided],
                            " and ".join(map(_describe, reason)) if side == "sell" else None, _f(slip, 2)]
                           for d, tk, side, at, shares, raw, price, decided, reason, slip in log.fills],
                 "decisions": [[di[d], ui[tk], side, outcome, rank] for d, tk, side, outcome, rank in log.decisions]},
        "tickers": per_ticker,
        "workings": {"in_sample": in_work, "held_out": out_work,
                     "run": {"return": float(values[-1] / START_CASH - 1),
                             "spy_return": float(spy_values[-1] / START_CASH - 1)},
                     "spy_buy": {"date": days[0].isoformat(), "shares": spy_shares, "raw_price": _f(spy_cols.cols["open"][spy_cols.index[days[0]]], 4),
                                 "price": _f(spy_price, 4), "cash_left": _f(spy_cash, 2)},
                     "slippage": {"paid": _f(account.slippage, 2), "fills": len(log.fills),
                                  "buy_pct": float((BUY_SLIPPAGE - 1) * 100), "sell_pct": float((1 - SELL_SLIPPAGE) * 100)}},
    }
    if bench:
        record["days"]["benchmarks"] = {name: [_f(v, 2) for v in h["values"]] for name, h in bench.items()}
        record["workings"]["benchmark_buys"] = {
            name: {"date": days[0].isoformat(), "shares": h["shares"], "raw_price": _f(h["raw"], 4),
                   "price": _f(h["price"], 4), "cash_left": _f(h["cash"], 2)} for name, h in bench.items()}
    curve = tuple((days[i], _round(values[i], 2), _round(spy_values[i], 2),
                   *(_round(h["values"][i], 2) for h in bench.values())) for i in range(n)
                  if i in (0, n - 1) or days[i].isocalendar()[:2] != days[i + 1].isocalendar()[:2])
    comparison = (_row("Strategy", days, values), _row("SPY", days, spy_values),
                  *(_row(name, days, h["values"]) for name, h in bench.items()))
    warnings = (("too_few_trades",) if len(closed) < MIN_TRADES else ()) + \
               (("open_positions",) if account.positions else ()) + \
               (("daily_trading_costs",) if same_day else ()) + \
               (("benchmark_left_out",) if len(bench) < len(benchmarks) else ())
    base_rows = None
    if baselines:
        from backtest.baselines import baseline_rows  # imports this module, so imported here
        base_rows, left_out = baseline_rows(spec.universe, bars, {t: s.c for t, s in signals.items()}, days, rf,
                                         START_CASH)
        warnings += left_out
    return BacktestResult(in_sample, held_out, split, curve, tuple(map(_trade, closed)), warnings,
                          _vs_spy(START_CASH, values, START_CASH, spy_values), _return_pct(START_CASH, spy_values),
                          tuple(OpenTrade(t, p.buy_date, p.shares, _round(p.buy_price, 4),
                                          _round(account.last_close[t], 4),
                                          _round((account.last_close[t] / p.buy_price - 1) * 100, 2))
                                for t, p in account.positions.items()),
                          _round(account.slippage, 2), record, comparison, baselines=base_rows)
