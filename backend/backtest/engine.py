"""One trading day in the order docs/design/M1-2.md gives: fill at the open, value at the close,
decide after the close. Plain functions on an Account, so paper trading (M2) can call them one
day at a time and get the same answers as a backtest. Money is exact (Fraction) throughout."""
from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction
from math import floor
from typing import Mapping

from market.base import Bar
from strategy.signals import Signals, rank_tickers
from strategy.spec import StrategySpec

BUY_SLIPPAGE = Fraction(10005, 10000)  # 0.05% worse on both sides
SELL_SLIPPAGE = Fraction(9995, 10000)


@dataclass
class Position:
    shares: int
    buy_date: date
    buy_price: Fraction  # slippage included


@dataclass(frozen=True)
class Order:
    ticker: str
    side: str  # "buy" or "sell"
    decided: date
    target: Fraction | None = None  # buy: money to spend, fixed at the close it was decided
    reason: tuple = ()  # sell: the exit conditions that held


@dataclass(frozen=True)
class ClosedPosition:
    ticker: str
    buy_date: date
    shares: int
    buy_price: Fraction
    sell_date: date
    sell_price: Fraction
    reason: tuple


@dataclass
class Account:
    cash: Fraction
    positions: dict[str, Position] = field(default_factory=dict)
    orders: list[Order] = field(default_factory=list)  # waiting, in the order they were decided
    last_close: dict[str, Fraction] = field(default_factory=dict)
    slippage: Fraction = Fraction(0)  # dollars lost versus filling the same shares at raw prices


def _sell(account: Account, ticker: str, day: date, raw: Fraction, reason: tuple) -> ClosedPosition:
    pos = account.positions.pop(ticker)
    price = raw * SELL_SLIPPAGE
    account.cash += pos.shares * price
    account.slippage += pos.shares * (raw - price)
    return ClosedPosition(ticker, pos.buy_date, pos.shares, pos.buy_price, day, price, reason)


def _buy(account: Account, ticker: str, day: date, raw: Fraction, target: Fraction) -> None:
    price = raw * BUY_SLIPPAGE
    shares = floor(min(target, account.cash) / price)  # whole shares; zero means no trade
    if shares > 0:
        account.cash -= shares * price
        account.slippage += shares * (price - raw)
        account.positions[ticker] = Position(shares, day, price)


def fill_orders(account: Account, day: date, today: Mapping[str, Bar], max_positions: int) -> list[ClosedPosition]:
    """At the open of `day`: sells first, then buys in the order decided. `today` holds the bars
    that exist on `day`; an order for a ticker without one waits, never filled at a guessed price.
    A buy fills only if a slot is free after today's sells; otherwise it waits in its place."""
    closed, waiting = [], []
    for o in [o for o in account.orders if o.side == "sell"] + [o for o in account.orders if o.side == "buy"]:
        if o.decided >= day:
            raise ValueError("An order can only fill on a day after it was decided.")
        bar = today.get(o.ticker)
        if bar is None or (o.side == "buy" and len(account.positions) >= max_positions):
            waiting.append(o)
            continue
        if o.side == "sell":
            closed.append(_sell(account, o.ticker, day, Fraction(bar.open), o.reason))
        else:
            _buy(account, o.ticker, day, Fraction(bar.open), o.target)
    account.orders = [o for o in account.orders if o in waiting]  # keeps the decided order
    if account.cash < 0:
        raise AssertionError("cash went below zero")  # cannot happen: each buy spends at most the cash
    return closed


def mark(account: Account, today: Mapping[str, Bar]) -> Fraction:
    """At the close: account value. A ticker without a bar today keeps its last known close."""
    for ticker, bar in today.items():
        account.last_close[ticker] = Fraction(bar.close)
    return account.cash + sum((p.shares * account.last_close[t] for t, p in account.positions.items()), Fraction(0))


def decide_orders(spec: StrategySpec, account: Account, day: date, signals: Mapping[str, Signals],
                  value: Fraction) -> None:
    """After the close of `day`, add orders for the next open. Uses only bars up to `day`.
    No decision for a ticker that has no bar on `day`."""
    waiting = {o.ticker for o in account.orders}
    for ticker, pos in account.positions.items():
        s = signals[ticker]
        t = s.index.get(day)
        if t is None or ticker in waiting:
            continue
        reason = s.exit_reason(t, t - s.index[pos.buy_date], pos.buy_price)
        if reason:
            account.orders.append(Order(ticker, "sell", day, reason=reason))
    selling = sum(o.side == "sell" for o in account.orders)
    buying = sum(o.side == "buy" for o in account.orders)
    room = spec.max_positions - (len(account.positions) - selling) - buying
    candidates = {}
    for ticker in spec.universe:
        s = signals[ticker]
        t = s.index.get(day)
        if t is not None and ticker not in account.positions and ticker not in waiting and s.entry(t):
            candidates[ticker] = s.rank(t)
    target = value * Fraction(str(spec.sizing.value)) / 100
    for ticker in rank_tickers(spec, candidates)[:max(room, 0)]:
        account.orders.append(Order(ticker, "buy", day, target=target))


# overnight and open_to_close: decided after the close of day t, traded on day t+1, and the schedule
# is the exit. Waiting sells (a missing bar) fill at that ticker's next open; buys never wait.

def fill_same_day(spec: StrategySpec, account: Account, day: date, today: Mapping[str, Bar]) -> list[ClosedPosition]:
    """Day t+1 for overnight (sell all at the open, buy at the close) or open_to_close (buy at the
    open, sell all at the close). Call mark() after this: overnight values after buying."""
    if any(o.decided >= day for o in account.orders):
        raise ValueError("An order can only fill on a day after it was decided.")
    closed, waiting = [], []
    for o in account.orders:
        if o.side == "sell":
            if o.ticker in today:
                closed.append(_sell(account, o.ticker, day, Fraction(today[o.ticker].open), o.reason))
            else:
                waiting.append(o)
    buy_at = "open" if spec.schedule == "open_to_close" else "close"
    for o in account.orders:
        # Dropped, never waiting: that night or day is gone. A held ticker (sell waiting) is skipped.
        if (o.side == "buy" and o.ticker in today and o.ticker not in account.positions
                and len(account.positions) < spec.max_positions):
            _buy(account, o.ticker, day, Fraction(getattr(today[o.ticker], buy_at)), o.target)
    account.orders = waiting
    if spec.schedule == "open_to_close":
        for ticker in [t for t, p in account.positions.items() if p.buy_date == day]:
            closed.append(_sell(account, ticker, day, Fraction(today[ticker].close), ("same_close",)))
    if account.cash < 0:
        raise AssertionError("cash went below zero")  # cannot happen: each buy spends at most the cash
    return closed


def decide_same_day(spec: StrategySpec, account: Account, day: date, signals: Mapping[str, Signals],
                    value: Fraction) -> None:
    """After the close of `day`, orders for the next trading day, from bars up to `day` only."""
    waiting = {o.ticker for o in account.orders}  # sells still waiting for a bar
    for ticker in account.positions:  # overnight only: open_to_close holds nothing now
        if ticker not in waiting:
            account.orders.append(Order(ticker, "sell", day, reason=("next_open",)))
    candidates = {}
    for ticker in spec.universe:
        s = signals[ticker]
        t = s.index.get(day)
        if t is not None and ticker not in waiting and s.entry(t):
            candidates[ticker] = s.rank(t)
    target = value * Fraction(str(spec.sizing.value)) / 100
    for ticker in rank_tickers(spec, candidates)[:max(spec.max_positions - len(waiting), 0)]:
        account.orders.append(Order(ticker, "buy", day, target=target))
