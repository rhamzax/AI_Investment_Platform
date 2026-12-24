"""Core Position Trading (docs/design/M1-24.md). Pure and exact (Fraction): no network, clock or randomness.

Each morning's orders come from bars before that day only (core_orders reads bars[:t]). They are
day limit orders that fill during the day; a price that opens past a limit fills at the open."""
from bisect import bisect_right
from dataclasses import dataclass, replace
from fractions import Fraction
from math import floor
from typing import Sequence

from backtest import (HELD_OUT_PCT, MIN_TRADES, BacktestResult, _f, _hold, _period, _return_pct, _round, _row,
                      _vs_spy, daily_risk_free)
from backtest.engine import BUY_SLIPPAGE, SELL_SLIPPAGE
from market.base import Bar
from strategy.describe import _num
from strategy.signals import Columns
from strategy.spec import CorePositionSpec

# Fixed by the method, not the spec: changing them makes a different method.
ATR_DAYS = 14
HEALTH_FLOOR = Fraction(35, 100)  # buys shrink below this health
INCOME_SHARE = Fraction(1, 2)  # of each sale, times health
INCOME_MIN_H = Fraction(1, 2)  # no income below this health


def atr(bars: Sequence[Bar], t: int) -> Fraction | None:
    """Simple mean of the 14 true ranges ending at bar t-1, or None with fewer than 15 bars before t."""
    if t < ATR_DAYS + 1:
        return None
    total = Fraction(0)
    for i in range(t - ATR_DAYS, t):
        hi, lo, prev = Fraction(bars[i].high), Fraction(bars[i].low), Fraction(bars[i - 1].close)
        total += max(hi - lo, abs(hi - prev), abs(lo - prev))
    return total / ATR_DAYS


@dataclass
class CoreAccount:
    shares: int
    reserve: Fraction  # OCR: the cash reserve
    income: Fraction = Fraction(0)  # taken out of the method, still the user's money
    slippage: Fraction = Fraction(0)


@dataclass(frozen=True)
class CoreOrders:
    buy_shares: int
    buy_limit: Fraction | None
    sell_shares: int
    sell_limit: Fraction | None
    atr: Fraction | None
    h: Fraction  # health: min(1, reserve / base)
    e: Fraction  # balance price: base / shares held. Not an average cost.
    why: str  # "ok" or "not_enough_history"


@dataclass(frozen=True)
class CoreFill:
    side: str
    shares: int
    limit: Fraction
    raw: Fraction  # the open or the limit, before slippage
    price: Fraction  # slippage included
    at: str  # "open" (gapped past the limit) or "limit"
    h: Fraction  # health before this fill
    income: Fraction
    slippage: Fraction
    held: int  # after this fill
    reserve: Fraction
    income_total: Fraction


def _health(spec: CorePositionSpec, reserve: Fraction) -> Fraction:
    return min(Fraction(1), reserve / spec.fraction("base"))


def core_orders(spec: CorePositionSpec, acct: CoreAccount, bars: Sequence[Bar], t: int,
                fixed_atr: tuple[Fraction, Fraction] | None = None) -> CoreOrders:
    """The day orders for bar t, from bars[:t] only. Paper trading (M2) calls this each morning.
    fixed_atr = (dollars, fraction of price) replaces the measured ATR, for the author's worked examples."""
    seen = bars[:t]  # nothing from day t on is reachable below
    base = spec.fraction("base")
    h, e = _health(spec, acct.reserve), base / acct.shares
    if fixed_atr is None:
        a = atr(seen, len(seen))
        if a is None:
            return CoreOrders(0, None, 0, None, None, h, e, "not_enough_history")
        pct = a / Fraction(seen[-1].close)
    else:
        a, pct = fixed_atr
    size = base * pct * spec.fraction("m")  # T
    buy_limit = round(e - spec.fraction("buy_atr") * a, 2)  # limit orders are priced in whole cents
    sell_limit = round(e + spec.fraction("sell_atr") * a, 2)
    budget = min(size * min(Fraction(1), h / HEALTH_FLOOR), acct.reserve)
    buy = floor(budget / buy_limit) if buy_limit > 0 else 0
    sell = max(0, min(floor(size / sell_limit), acct.shares - 1)) if sell_limit > 0 else 0
    return CoreOrders(buy, buy_limit, sell, sell_limit, a, h, e, "ok")


def both_limits(orders: CoreOrders, bar: Bar) -> bool:
    """Both orders fill and the open is between the limits, so daily bars cannot show which came first."""
    o = Fraction(bar.open)
    return (orders.buy_shares > 0 and orders.sell_shares > 0 and orders.buy_limit < o < orders.sell_limit
            and Fraction(bar.low) <= orders.buy_limit and Fraction(bar.high) >= orders.sell_limit)


def _buy(spec, acct: CoreAccount, orders: CoreOrders, o: Fraction) -> CoreFill | None:
    raw = min(o, orders.buy_limit)
    price = raw * BUY_SLIPPAGE
    shares = min(orders.buy_shares, floor(acct.reserve / price))  # slippage can leave the budget a little short
    if shares <= 0:
        return None
    h = _health(spec, acct.reserve)
    slip = shares * (price - raw)
    acct.reserve -= shares * price
    acct.shares += shares
    acct.slippage += slip
    return CoreFill("buy", shares, orders.buy_limit, raw, price, "open" if o < orders.buy_limit else "limit", h,
                    Fraction(0), slip, acct.shares, acct.reserve, acct.income)


def _sell(spec, acct: CoreAccount, orders: CoreOrders, o: Fraction) -> CoreFill | None:
    raw = max(o, orders.sell_limit)
    price = raw * SELL_SLIPPAGE
    shares = min(orders.sell_shares, acct.shares - 1)
    if shares <= 0:
        return None
    h = _health(spec, acct.reserve)  # H before the sale
    proceeds = shares * price
    income = proceeds * INCOME_SHARE * h if h >= INCOME_MIN_H else Fraction(0)
    slip = shares * (raw - price)
    acct.shares -= shares
    acct.reserve += proceeds - income
    acct.income += income
    acct.slippage += slip
    return CoreFill("sell", shares, orders.sell_limit, raw, price, "open" if o > orders.sell_limit else "limit", h,
                    income, slip, acct.shares, acct.reserve, acct.income)


def fill_core(spec: CorePositionSpec, acct: CoreAccount, orders: CoreOrders, bar: Bar,
              both_first: str = "sell") -> list[CoreFill]:
    """Day `bar`: a buy fills when low <= limit at min(open, limit), a sell when high >= limit at
    max(open, limit). A gap past a limit fills first, at the open. both_first decides the rest."""
    if both_first not in ("sell", "buy"):
        raise ValueError("both_first must be sell or buy.")
    o = Fraction(bar.open)
    can_buy = orders.buy_shares > 0 and Fraction(bar.low) <= orders.buy_limit
    can_sell = orders.sell_shares > 0 and Fraction(bar.high) >= orders.sell_limit
    sell_first = can_sell and (o >= orders.sell_limit or (both_first == "sell" and both_limits(orders, bar)))
    fills = []
    for side in ("sell", "buy") if sell_first else ("buy", "sell"):
        if side == "buy" and can_buy:
            fills.append(_buy(spec, acct, orders, o))
        elif side == "sell" and can_sell:
            fills.append(_sell(spec, acct, orders, o))
    if acct.reserve < 0:
        raise AssertionError("cash went below zero")  # cannot happen: each buy is capped at the reserve
    if acct.shares < 1:
        raise AssertionError("the last share was sold")  # cannot happen: each sell keeps one
    return [f for f in fills if f is not None]


def _orders_json(o: CoreOrders, spec: CorePositionSpec) -> dict:
    def why(word, k):
        return (None if o.atr is None else
                f"Balance price ${_f(o.e, 2):.2f} {word} {_num(getattr(spec, k))} × ATR ${_f(o.atr, 2):.2f}")
    return {"buy": {"shares": o.buy_shares, "limit": _f(o.buy_limit, 2), "why": why("minus", "buy_atr")},
            "sell": {"shares": o.sell_shares, "limit": _f(o.sell_limit, 2), "why": why("plus", "sell_atr")},
            "atr": _f(o.atr, 4), "health": _f(o.h, 4), "e": _f(o.e, 2), "status": o.why}


def run_core_position(spec: CorePositionSpec, bars: Sequence[Bar], spy: Sequence[Bar], start, end,
                      both_first: str = "sell", risk_free=None) -> BacktestResult:
    """One run over the SPY dates from start to end, starting with 2 × base: base in shares bought at
    the first open, the rest as the reserve. Value = shares × close + reserve + income taken.
    SPY and the fund bought and held start with the same money on the same dates."""
    if not isinstance(spec, CorePositionSpec):
        raise TypeError("spec must be a CorePositionSpec.")
    if start > end:
        raise ValueError("start must not be after end.")
    cols, spy_cols = Columns(bars), Columns(spy)  # checks every bar
    bars = tuple(bars)
    days = [d for d in spy_cols.dates if start <= d <= end]
    n = len(days)
    held_n = n * HELD_OUT_PCT // 100
    if held_n < 1:
        raise ValueError("Need at least 4 SPY trading days between start and end, so both periods have days.")
    if days[0] not in cols.index:
        raise ValueError(f"{spec.ticker} has no price on {days[0]}, the first day, so the test cannot start.")
    base = spec.fraction("base")
    start_cash = 2 * base
    i0 = cols.index[days[0]]
    raw0 = cols.cols["open"][i0]
    price0 = raw0 * BUY_SLIPPAGE
    shares0 = floor(base / price0)
    if shares0 < 1:
        raise ValueError(f"The base amount buys no share of {spec.ticker}.")
    acct = CoreAccount(shares0, start_cash - shares0 * price0, slippage=shares0 * (price0 - raw0))
    flow = acct.reserve  # cash in minus cash out, kept separately to check the money adds up
    spy_h, fund = _hold(spy_cols, days, start_cash), _hold(cols, days, start_cash)

    ledger = [{"date": days[0].isoformat(), "side": "buy", "shares": shares0, "limit": None, "price": _f(price0, 4),
               "at": "open", "held": shares0, "reserve": _f(acct.reserve, 2), "health": _f(_health(spec, acct.reserve), 4),
               "income": 0.0, "income_total": 0.0, "e": _f(base / shares0, 2), "both": False}]
    values, reserves, held_rec, income_rec, fill_days = [], [], [], [], []
    both_days, missing, short = [], 0, 0
    lowest = (acct.reserve, days[0])
    close = cols.cols["close"][i0]
    for k, d in enumerate(days):
        i = cols.index.get(d)
        today = [ledger[0]] if k == 0 else []
        if i is None:
            missing += 1  # no bar: no orders today, value keeps the last close
        else:
            if k > 0:
                orders = core_orders(spec, acct, bars, i)
                short += orders.why != "ok"
                both = both_limits(orders, bars[i])
                if both:
                    both_days.append(d.isoformat())
                for f in fill_core(spec, acct, orders, bars[i], both_first):
                    flow += f.shares * f.price if f.side == "sell" else -f.shares * f.price
                    fill_days.append(d)
                    lowest = min(lowest, (f.reserve, d))
                    today.append({"date": d.isoformat(), "side": f.side, "shares": f.shares, "limit": _f(f.limit, 2),
                                  "price": _f(f.price, 4), "at": f.at, "held": f.held, "reserve": _f(f.reserve, 2),
                                  "health": _f(_health(spec, f.reserve), 4), "income": _f(f.income, 2),
                                  "income_total": _f(f.income_total, 2), "e": _f(base / f.held, 2), "both": both})
            close = cols.cols["close"][i]
        if acct.reserve + acct.income != flow:
            raise AssertionError("money does not add up")  # cannot happen: every fill moves cash one way
        value = acct.shares * close + acct.reserve + acct.income
        values.append(value)
        reserves.append(_f(acct.reserve, 2))
        held_rec.append(acct.shares)
        income_rec.append(_f(acct.income, 2))
        if today and i is not None:
            nxt = _orders_json(core_orders(spec, acct, bars, i + 1), spec)  # bars up to today's close only
            for row in today:
                row.update(value=_f(value, 2), next_buy={x: nxt["buy"][x] for x in ("shares", "limit")},
                           next_sell={x: nxt["sell"][x] for x in ("shares", "limit")})
        if k > 0:
            ledger += today

    t_end = bisect_right(cols.dates, days[-1])
    next_orders = _orders_json(core_orders(spec, acct, bars, t_end), spec)
    next_orders["for_after"] = cols.dates[t_end - 1].isoformat()

    k = n - held_n
    split = days[k]
    spy_v, fund_v = spy_h["values"], fund["values"]
    n_in = sum(d < split for d in fill_days)
    rf = None if risk_free is None else daily_risk_free(days, risk_free)
    in_s, in_w = _period(days[:k], values[:k], start_cash, spy_v[:k], start_cash, [], rf and rf[:k])
    out, out_w = _period(days[k:], values[k:], values[k - 1], spy_v[k:], spy_v[k - 1], [], rf and rf[k:])
    in_s = replace(in_s, trades=n_in, hold_return_pct=_return_pct(start_cash, fund_v[:k]))
    out = replace(out, trades=len(fill_days) - n_in, hold_return_pct=_return_pct(fund_v[k - 1], fund_v[k:]))
    in_w.update(trades=n_in, hold_return_pct=float(in_s.hold_return_pct))
    out_w.update(trades=out.trades, hold_return_pct=float(out.hold_return_pct))

    def buy_json(h):
        return {"date": days[0].isoformat(), "shares": h["shares"], "raw_price": _f(h["raw"], 4),
                "price": _f(h["price"], 4), "cash_left": _f(h["cash"], 2)}
    buys = sum(r["side"] == "buy" for r in ledger) - 1
    record = {
        "format": 2,
        "days": {"dates": [d.isoformat() for d in days], "ticker": spec.ticker, "split_date": split.isoformat(),
                 "start_cash": float(start_cash), "value": [_f(v, 2) for v in values], "spy": [_f(v, 2) for v in spy_v],
                 "hold": [_f(v, 2) for v in fund_v], "reserve": reserves, "held": held_rec, "income": income_rec,
                 "ledger": ledger},
        "workings": {"in_sample": in_w, "held_out": out_w,
                     "run": {"return": float(values[-1] / start_cash - 1), "spy_return": float(spy_v[-1] / start_cash - 1),
                             "hold_return": float(fund_v[-1] / start_cash - 1)},
                     "spy_buy": buy_json(spy_h), "hold_buy": buy_json(fund),
                     "slippage": {"paid": _f(acct.slippage, 2), "fills": len(fill_days) + 1,
                                  "buy_pct": float((BUY_SLIPPAGE - 1) * 100), "sell_pct": float((1 - SELL_SLIPPAGE) * 100)},
                     "core": {"next_orders": next_orders, "both_first": both_first, "both_limit_days": len(both_days),
                              "both_limit_dates": both_days, "income_taken": _f(acct.income, 2),
                              "lowest_reserve": {"date": lowest[1].isoformat(), "value": _f(lowest[0], 2)},
                              "buys": buys, "sells": len(fill_days) - buys, "days_without_bar": missing,
                              "days_short_history": short}},
    }
    curve = tuple((days[i], _round(values[i], 2), _round(spy_v[i], 2), _round(fund_v[i], 2)) for i in range(n)
                  if i in (0, n - 1) or days[i].isocalendar()[:2] != days[i + 1].isocalendar()[:2])
    comparison = (_row("Strategy", days, values, start_cash), _row("SPY", days, spy_v, start_cash),
                  _row(spec.ticker, days, fund_v, start_cash))
    warnings = (("too_few_trades",) if len(fill_days) < MIN_TRADES else ()) + \
               (("both_limits",) if both_days else ()) + \
               (("missing_bars",) if missing else ()) + \
               (("short_history",) if short else ())
    return BacktestResult(in_s, out, split, curve, (), warnings, _vs_spy(start_cash, values, start_cash, spy_v),
                          _return_pct(start_cash, spy_v), (), _round(acct.slippage, 2), record, comparison,
                          spec.ticker, _return_pct(start_cash, fund_v), next_orders)
