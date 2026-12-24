"""M1-27 A2: the TradingAgents paper's baselines, as fixed rule sets (docs/design/M1-27.md part A).

Each one runs through the same engine as a strategy (backtest/engine.py: decide after the close,
fill at the next open with the same slippage) on the same tickers, SPY dates and start money.
Long only. With k tickers there are k slots of 100/k % of the account value each. The paper gives
no parameters, so these are ours and are shown with each row. Rules read day t's close and before
only, exactly as strategy conditions do: a cross is yesterday a <= b and today a > b.
"""
from datetime import date
from fractions import Fraction
from types import SimpleNamespace
from typing import Mapping, Sequence

from backtest import BaselineRow, START_CASH, _row, _sharpe, daily_risk_free
from backtest.engine import Account, decide_orders, fill_orders, mark
from market.base import Bar
from strategy import indicators as ind
from strategy.signals import Columns


def _below(a, b) -> bool:
    return a is not None and b is not None and a < b


def _cross(a: list, b: list, t: int) -> bool:
    """a crosses above b on day t (swap the arguments for below)."""
    return t >= 1 and not any(x is None for x in (a[t - 1], b[t - 1], a[t], b[t])) and a[t - 1] <= b[t - 1] and a[t] > b[t]


def _rules(name: str, c: Columns) -> tuple[list[bool], list[bool]]:
    """(buy, sell) for every bar of one ticker. Day t reads bars 0..t only."""
    close, n = c.cols["close"], len(c.dates)
    if name == "Buy and hold":
        return [True] * n, [False] * n
    if name == "MACD":
        line, sig, _ = ind.macd(close, 12, 26, 9)
        return [_cross(line, sig, t) for t in range(n)], [_cross(sig, line, t) for t in range(n)]
    if name == "KDJ & RSI":
        _, _, j = ind.kdj(c.cols["high"], c.cols["low"], close, 9, 3, 3)
        r = ind.rsi(close, 14)
        return ([_below(j[t], 0) and _below(r[t], 30) for t in range(n)],
                [_below(100, j[t]) or _below(70, r[t]) for t in range(n)])
    if name == "ZMR":
        z = ind.zscore(close, 20)
        zero = [Fraction(0)] * n
        return [_below(z[t], -2) for t in range(n)], [_cross(z, zero, t) for t in range(n)]
    if name == "SMA":
        fast, slow = ind.sma(close, 50), ind.sma(close, 200)
        return [_cross(fast, slow, t) for t in range(n)], [_cross(slow, fast, t) for t in range(n)]
    raise ValueError(f"Unknown baseline {name}.")


PARAMS = {
    "Buy and hold": "Equal weight: every ticker bought at the first open after the first close, then held",
    "MACD": "MACD(12,26,9): buy when MACD crosses above its signal line, sell when it crosses below",
    "KDJ & RSI": "KDJ(9,3,3), RSI(14): buy when J < 0 and RSI < 30, sell when J > 100 or RSI > 70",
    "ZMR": "Z-score of the close against its 20-day mean and sd: buy below -2, sell when it crosses above 0",
    "SMA": "SMA(50/200): buy when SMA50 crosses above SMA200, sell when it crosses below",
}


class _Signals:
    """What decide_orders asks of strategy.signals.Signals, from fixed buy and sell lists."""

    def __init__(self, c: Columns, buy: list[bool], sell: list[bool], name: str):
        self.index, self._buy, self._sell, self._why = c.index, buy, sell, (name,)

    def entry(self, t: int) -> bool:
        return self._buy[t]

    def exit_reason(self, t: int, held: int, entry_price) -> tuple | None:
        return self._why if self._sell[t] else None

    def rank(self, t: int):
        return None


def baseline_rows(universe: Sequence[str], bars: Mapping[str, Sequence[Bar]], cols: Mapping[str, Columns],
                  days: Sequence[date], rf: Sequence | None = None,
                  start: Fraction = START_CASH) -> tuple[tuple[BaselineRow, ...], tuple[str, ...]]:
    """(rows, warnings). cols are Columns(bars[t]), already checked; days the run's SPY dates.
    Buy and hold is left out (warning baseline_left_out) when a ticker has no bar on the first day,
    as M1-26 leaves out such a benchmark: buying it later would be a different test."""
    k = len(universe)
    # Only the fields decide_orders and rank_tickers read: k equal slots, universe order, no rank.
    spec = SimpleNamespace(universe=list(universe), max_positions=k, sizing=SimpleNamespace(value=Fraction(100, k)),
                           rank_by=None)
    rows, warnings = [], ()
    for name, params in PARAMS.items():
        if name == "Buy and hold" and any(days[0] not in cols[t].index for t in universe):
            warnings = ("baseline_left_out",)
            continue
        sigs = {t: _Signals(cols[t], *_rules(name, cols[t]), name) for t in universe}
        account, values, closed = Account(cash=start), [], []
        for day in days:
            today = {t: bars[t][c.index[day]] for t, c in cols.items() if day in c.index}
            closed += fill_orders(account, day, today, k)
            values.append(mark(account, today))
            decide_orders(spec, account, day, sigs, values[-1])
        r = _row(name, days, values, start)
        rows.append(BaselineRow(r.name, r.start_value, r.end_value, r.return_pct, r.cagr_pct, r.max_drawdown_pct,
                                _sharpe(start, values, rf)[0], len(closed), params))
    return tuple(rows), warnings


def run_baselines(universe: Sequence[str], bars: Mapping[str, Sequence[Bar]], spy: Sequence[Bar], start: date,
                  end: date, risk_free: Mapping[date, object] | None = None, start_cash: Fraction = START_CASH):
    """The baselines alone, on the same SPY dates run_backtest uses, so a job can run them after
    the strategy's result is saved."""
    days = [d for d in Columns(spy).dates if start <= d <= end]
    if not days:
        raise ValueError("No SPY trading days between start and end.")
    cols = {t: Columns(bars[t]) for t in universe}
    return baseline_rows(universe, bars, cols, days, None if risk_free is None else daily_risk_free(days, risk_free),
                         start_cash)
