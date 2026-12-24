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
            pos = account.positions.pop(o.ticker)
            price = Fraction(bar.open) * SELL_SLIPPAGE
            account.cash += pos.shares * price
            closed.append(ClosedPosition(o.ticker, pos.buy_date, pos.shares, pos.buy_price, day, price, o.reason))
        else:
            price = Fraction(bar.open) * BUY_SLIPPAGE
            shares = floor(min(o.target, account.cash) / price)  # whole shares; zero means no trade
            if shares > 0:
                account.cash -= shares * price
                account.positions[o.ticker] = Position(shares, day, price)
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
