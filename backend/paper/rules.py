"""The practice brokerage rules as plain functions on Decimal. No database, no network (docs/design/M2-1.md)."""
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Sequence
from zoneinfo import ZoneInfo

from backtest.engine import BUY_SLIPPAGE, SELL_SLIPPAGE
from market.base import Bar
from market.hours import is_open

NEW_YORK = ZoneInfo("America/New_York")
MARKET_OPEN = time(9, 30)
STARTING_CASH = Decimal("50000")
QUOTE_MAX_AGE = timedelta(minutes=20)  # an older latest price never fills an order
BUY_SLIP = Decimal(BUY_SLIPPAGE.numerator) / Decimal(BUY_SLIPPAGE.denominator)  # 1.0005, the backtester's value
SELL_SLIP = Decimal(SELL_SLIPPAGE.numerator) / Decimal(SELL_SLIPPAGE.denominator)
SHARE_STEP, CENT, PRICE_STEP = Decimal("0.0001"), Decimal("0.01"), Decimal("0.0001")


def shares_down(x: Decimal) -> Decimal:
    return x.quantize(SHARE_STEP, rounding=ROUND_DOWN)


def cents(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def money(x: Decimal) -> str:
    return str(cents(x))


def usd(x: Decimal) -> str:
    return f"${cents(x):,.2f}"


def first_day(placed_at: datetime) -> date:
    """The first trading-day date whose open the order can use: today's before 9:30 New York, else the next day.
    Weekends and holidays need no case: there is no bar for them, so the first bar on or after this date is used."""
    local = placed_at.astimezone(NEW_YORK)
    return local.date() if local.time() < MARKET_OPEN else local.date() + timedelta(days=1)


def decide_fill(order: dict, bars: Sequence[Bar]) -> tuple[date, Decimal] | None:
    """(day, price) of the first fill, or None: it waits. Bars are real closed days, so a missing day never fills."""
    start = first_day(order["placed_at"])
    buy = order["side"] == "buy"
    for bar in sorted(bars, key=lambda b: b.date):
        if bar.date < start:
            continue
        if order["type"] == "market":
            price = bar.open * (BUY_SLIP if buy else SELL_SLIP)
            return bar.date, price.quantize(PRICE_STEP, rounding=ROUND_HALF_UP)
        limit = order["limit_price"]
        if buy and bar.low <= limit:
            return bar.date, min(bar.open, limit)
        if not buy and bar.high >= limit:
            return bar.date, max(bar.open, limit)
    return None


def usable_quote(quote: tuple[Decimal, datetime] | None, now: datetime) -> tuple[Decimal, datetime] | None:
    """The quote only if it may fill an order now: the market is open, the price is a real number, it was made
    during today's session, is not from the future and is at most 20 minutes old. Anything else: None, the order waits."""
    try:
        price, at = quote
        if not (isinstance(price, Decimal) and price.is_finite() and price > 0 and at.tzinfo is not None):
            return None
    except (TypeError, ValueError, AttributeError):  # a missing or malformed quote
        return None
    if not is_open(now) or not is_open(at) or at.astimezone(NEW_YORK).date() != now.astimezone(NEW_YORK).date():
        return None
    return quote if timedelta(0) <= now - at <= QUOTE_MAX_AGE else None


def decide_quote_fill(order: dict, quote: tuple[Decimal, datetime] | None, now: datetime) -> Decimal | None:
    """Price a waiting order fills at from the latest price, or None. A market order pays 0.05% slippage;
    a limit order fills at the latest price once it is at or better than the limit, with no slippage."""
    usable = usable_quote(quote, now)
    if usable is None:
        return None
    price, buy = usable[0], order["side"] == "buy"
    if order["type"] == "market":
        price *= BUY_SLIP if buy else SELL_SLIP
    elif (price > order["limit_price"]) if buy else (price < order["limit_price"]):
        return None
    return price.quantize(PRICE_STEP, rounding=ROUND_HALF_UP)


def reserve(order: dict, price: Decimal | None) -> Decimal:
    """Dollars a waiting or new order is expected to move: cash set aside for a buy, value of a sell. `price` is the last close."""
    if order["dollars"] is not None:
        return order["dollars"]
    if order["type"] == "limit":
        return order["shares"] * order["limit_price"]
    return order["shares"] * (price or Decimal(0)) * (BUY_SLIP if order["side"] == "buy" else Decimal(1))


def order_shares(order: dict, price: Decimal) -> Decimal:
    """Shares an order asks for; a dollar order is rounded down at `price`."""
    return order["shares"] if order["shares"] is not None else shares_down(order["dollars"] / price)


@dataclass
class Ledger:
    """Cash and holdings worked out from filled orders only. Sells leave the average cost as it was."""
    cash: Decimal
    shares: dict[str, Decimal] = field(default_factory=dict)
    average_cost: dict[str, Decimal] = field(default_factory=dict)

    def apply(self, side: str, ticker: str, shares: Decimal, price: Decimal) -> None:
        value = cents(shares * price)
        held = self.shares.get(ticker, Decimal(0))
        if side == "buy":
            self.cash -= value
            total = held * self.average_cost.get(ticker, Decimal(0)) + shares * price
            self.shares[ticker] = held + shares
            self.average_cost[ticker] = total / (held + shares)
        else:
            self.cash += value
            self.shares[ticker] = held - shares
            if self.shares[ticker] == 0:
                del self.shares[ticker], self.average_cost[ticker]


def build_ledger(starting_cash: Decimal, orders: Sequence[dict]) -> Ledger:
    ledger = Ledger(starting_cash)
    filled = [o for o in orders if o["status"] == "filled"]
    for o in sorted(filled, key=lambda o: (o["filled_on"], o["placed_at"])):
        ledger.apply(o["side"], o["ticker"], o["fill_shares"], o["fill_price"])
    return ledger


def check_new_order(order: dict, price: Decimal, ledger: Ledger, waiting: Sequence[dict],
                    prices: dict[str, Decimal]) -> str | None:
    """A plain sentence when the order can't be placed, else None. `price` is the ticker's latest known price,
    `waiting` the user's waiting orders, `prices` the latest known prices by ticker."""
    ticker = order["ticker"]
    mine = [w for w in waiting if w["ticker"] == ticker]
    if order["side"] == "sell":
        held = ledger.shares.get(ticker, Decimal(0))
        set_aside = sum((order_shares(w, prices.get(ticker, price)) for w in mine if w["side"] == "sell"), Decimal(0))
        free = held - set_aside
        if free <= 0:
            return f"You have no shares of {ticker} available to sell."
        if order_shares(order, price) > free:
            return f"You can sell up to {free.normalize():f} shares of {ticker}."
        return None
    need = reserve(order, price)
    set_aside = sum((reserve(w, prices.get(w["ticker"])) for w in waiting if w["side"] == "buy"), Decimal(0))
    available = ledger.cash - set_aside
    if need > available:
        return f"You have {usd(max(available, Decimal(0)))} available."
    if order["dollars"] is not None and order_shares(order, price) <= 0:
        return "That amount is too small to buy any shares."
    return None  # cash is the only limit on size for orders people place themselves (SPEC section 4)


def fill_shares(order: dict, price: Decimal, ledger: Ledger) -> tuple[Decimal, str | None]:
    """(shares to fill, reason it must be rejected). A dollar buy shrinks to what cash allows; a share order never does."""
    shares = order_shares(order, price)
    if order["side"] == "sell":
        held = ledger.shares.get(order["ticker"], Decimal(0))
        if order["dollars"] is not None:
            shares = min(shares, held)  # a dollar sell can ask for more than is held: sell what is there
        if shares > held:
            return shares, "Not enough shares when it filled."
    elif cents(shares * price) > ledger.cash:
        if order["dollars"] is None:
            return shares, "Not enough cash when it filled."
        shares = shares_down(ledger.cash / price)
    if shares <= 0:
        return shares, "Nothing to fill at that price."
    return shares, None


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def last_close_day(now: datetime | None = None) -> date:
    """The last day whose close (16:00 New York) has passed. Used as the end of every price window,
    so the same window repeats all day and the provider's memory cache is hit."""
    local = (now or utc_now()).astimezone(NEW_YORK)
    return local.date() if local.time() >= time(16, 0) else local.date() - timedelta(days=1)
