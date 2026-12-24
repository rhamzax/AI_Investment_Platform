"""Practice accounts: settle, place, cancel and read. Every query filters by user_id (the secret key skips RLS).

Python decides what fills and at what price (paper/rules.py). The database only has the last word on
cash and shares, inside a row lock (paper_place_order, paper_fill_order in db/schema.sql).
"""
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Sequence

from postgrest.exceptions import APIError

from db.client import get_client
from market import Bar, MarketDataError
from market.hours import is_open
from market.shared import provider
from paper import rules
from paper.models import OrderIn
from paper.rules import BUY_SLIP, last_close_day, money, usd, utc_now
from paper.universe import NAMES

log = logging.getLogger(__name__)

HISTORY_DAYS = 14  # price window for last close and day change: covers a long weekend plus a holiday
PARALLEL = 4  # prices are loaded a few at a time, not all at once
ORDER_LIMIT = 200
PAGE = 1000  # the most rows Supabase returns in one call
ZERO = Decimal(0)


class PaperError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


# ---- reading rows ----

def _dec(x) -> Decimal | None:
    return None if x is None else Decimal(str(x))


def _order(r: dict) -> dict:
    """A table row with real types: the database sends numbers and text, the rules want Decimal and datetime."""
    placed = r["placed_at"]
    return {**r, "shares": _dec(r["shares"]), "dollars": _dec(r["dollars"]), "limit_price": _dec(r["limit_price"]),
            "fill_shares": _dec(r["fill_shares"]), "fill_price": _dec(r["fill_price"]),
            "placed_at": placed if isinstance(placed, datetime) else datetime.fromisoformat(placed),
            "filled_on": r["filled_on"] if r["filled_on"] is None or isinstance(r["filled_on"], date)
            else date.fromisoformat(r["filled_on"])}


def ensure_account(user_id: str) -> dict:
    db = get_client()
    db.table("paper_accounts").upsert({"user_id": user_id}, on_conflict="user_id", ignore_duplicates=True).execute()
    acct = db.table("paper_accounts").select("*").eq("user_id", user_id).execute().data[0]
    return {**acct, "starting_cash": _dec(acct["starting_cash"])}


def fetch_orders(user_id: str) -> list[dict]:
    """Every order, oldest first. Supabase sends at most 1,000 rows a call, so read page by page."""
    rows, start = [], 0
    while True:
        page = get_client().table("paper_orders").select("*").eq("user_id", user_id) \
            .order("placed_at").range(start, start + PAGE - 1).execute().data
        # shortcut: two orders with the same microsecond placed_at on a page edge could swap; add a sequence column if it matters
        rows += page
        if len(page) < PAGE:
            break
        start += PAGE
    return [_order(r) for r in rows]


# ---- prices ----

def load_bars(tickers: Sequence[str], start: date, end: date) -> dict[str, tuple[Bar, ...]]:
    """Bars for each ticker, a few at a time. A ticker that fails is left out: callers treat that as 'no price'."""
    def one(t: str):
        try:
            return t, provider.get_bars(t, start, end)
        except MarketDataError:
            log.warning("No prices for %s", t, exc_info=True)
        except Exception:
            log.exception("Price load failed for %s", t)
        return t, ()
    with ThreadPoolExecutor(PARALLEL) as pool:
        return {t: b for t, b in pool.map(one, sorted(set(tickers))) if b}


def load_quotes(tickers: Sequence[str]) -> dict[str, tuple[Decimal, datetime]]:
    """Latest price and its time for each ticker, a few at a time. A ticker that fails is left out: it has no quote."""
    def one(t: str):
        try:
            return t, provider.get_quote(t)
        except MarketDataError:
            log.warning("No latest price for %s", t, exc_info=True)
        except Exception:
            log.exception("Latest price failed for %s", t)
        return t, None
    with ThreadPoolExecutor(PARALLEL) as pool:
        return {t: q for t, q in pool.map(one, sorted(set(tickers))) if q}


def _window(orders: Sequence[dict]) -> tuple[date, date]:
    end = last_close_day()
    starts = [rules.first_day(o["placed_at"]) for o in orders if o["status"] == "waiting"]
    return min([end - timedelta(days=HISTORY_DAYS), *starts]), end


def _quote(bars: dict[str, tuple[Bar, ...]], ticker: str) -> tuple[Decimal, Decimal, date] | None:
    """(last close, the close before it, its date)."""
    b = bars.get(ticker)
    return (b[-1].close, b[-2].close if len(b) > 1 else b[-1].close, b[-1].date) if b else None


def company_name(ticker: str) -> str:
    if ticker in NAMES:
        return NAMES[ticker]
    try:
        return provider.get_details(ticker).company_name
    except Exception:
        return ticker


def _names(tickers: Sequence[str]) -> dict[str, str]:
    with ThreadPoolExecutor(PARALLEL) as pool:
        ts = sorted(set(tickers))
        return dict(zip(ts, pool.map(company_name, ts)))


# ---- settling ----

def settle(user_id: str, quote_times: dict[str, datetime] | None = None) -> tuple[dict, list[dict], dict[str, tuple[Bar, ...]]]:
    """Fill what can be filled, for this user only. Returns (account, orders as they are now, bars loaded).
    An order the closed days can't fill fills from the latest price while the market is open (SPEC section 4);
    `quote_times`, when given, gets order id -> time of the price each such order filled at."""
    acct = ensure_account(user_id)
    orders = fetch_orders(user_id)
    ledger = rules.build_ledger(acct["starting_cash"], orders)
    waiting = [o for o in orders if o["status"] == "waiting"]
    if not waiting and not ledger.shares:
        return acct, orders, {}
    start, end = _window(orders)
    bars = load_bars([o["ticker"] for o in waiting] + list(ledger.shares), start, end)
    hits = []
    for o in waiting:
        hit = rules.decide_fill(o, bars.get(o["ticker"], ()))  # no price: it waits
        if hit:
            hits.append((hit[0], o["placed_at"], o, hit[1]))
    now, left = utc_now(), [o for o in waiting if all(h[2] is not o for h in hits)]
    quotes = load_quotes([o["ticker"] for o in left]) if left and is_open(now) else {}
    quote_ids = set()
    for o in left:
        price = rules.decide_quote_fill(o, quotes.get(o["ticker"]), now)
        if price:
            quote_ids.add(o["id"])
            hits.append((now.astimezone(rules.NEW_YORK).date(), o["placed_at"], o, price))
    if not hits:
        return acct, orders, bars
    db = get_client()
    for day, _, o, price in sorted(hits, key=lambda h: h[:2]):  # in the order they happen, so cash carries forward
        shares, reason = rules.fill_shares(o, price, ledger)
        if reason:
            db.table("paper_orders").update({"status": "rejected", "reason": reason}) \
                .eq("id", o["id"]).eq("user_id", user_id).eq("status", "waiting").execute()
            continue
        result = db.rpc("paper_fill_order", {"p_user": user_id, "p_order": o["id"], "p_shares": str(shares),
                                             "p_price": str(price), "p_day": day.isoformat()}).execute().data
        if result == "filled":
            ledger.apply(o["side"], o["ticker"], shares, price)
            if quote_times is not None and o["id"] in quote_ids:
                quote_times[str(o["id"])] = quotes[o["ticker"]][1]
    return acct, fetch_orders(user_id), bars


# ---- placing and cancelling ----

def _q4(x: Decimal) -> str:
    return f"{x.quantize(rules.SHARE_STEP):f}"


def order_out(o: dict, name: str, price: Decimal | None, price_time: datetime | None = None) -> dict:
    """The Order the frontend reads: the row without user_id, plus company_name, estimated_value and price_time
    (UTC time of the latest price a just-filled order used; null otherwise, and always null in lists)."""
    if o["status"] == "filled":
        est = rules.cents(o["fill_shares"] * o["fill_price"])
    else:
        est = rules.cents(rules.reserve(o, price)) if price or o["dollars"] is not None or o["type"] == "limit" else None
    s = lambda x, f=str: None if x is None else f(x)  # noqa: E731
    return {"id": str(o["id"]), "ticker": o["ticker"], "side": o["side"], "type": o["type"],
            "shares": s(o["shares"], _q4), "dollars": s(o["dollars"], money),
            "limit_price": s(o["limit_price"], _q4), "status": o["status"], "reason": o["reason"],
            "client_id": str(o["client_id"]), "placed_at": o["placed_at"].isoformat(),
            "filled_on": None if o["filled_on"] is None else o["filled_on"].isoformat(),
            "fill_shares": s(o["fill_shares"], _q4), "fill_price": s(o["fill_price"], _q4),
            "company_name": name, "estimated_value": s(est, money),
            "price_time": None if price_time is None else price_time.astimezone(timezone.utc).isoformat()}


def _outs(orders: Sequence[dict], bars: dict[str, tuple[Bar, ...]]) -> list[dict]:
    names = _names([o["ticker"] for o in orders])
    return [order_out(o, names[o["ticker"]], (_quote(bars, o["ticker"]) or (None,))[0]) for o in orders]


def place_order(user_id: str, body: OrderIn) -> dict:
    acct, orders, bars = settle(user_id)
    for o in orders:  # the same client_id again is the same order
        if str(o["client_id"]) == str(body.client_id):
            return _outs([o], bars)[0]
    ticker = body.ticker
    if ticker not in bars:
        bars.update(load_bars([ticker], *_window(orders)))
    if ticker not in bars:
        raise PaperError(422, f"We couldn't get a price for {ticker}, so we can't place this order.")
    prices = {t: b[-1].close for t, b in bars.items()}
    live = is_open(utc_now()) and rules.usable_quote(load_quotes([ticker]).get(ticker), utc_now())
    if live:  # while the market is open the order is checked at the latest price, as it will fill
        prices[ticker] = live[0]
    ledger = rules.build_ledger(acct["starting_cash"], orders)
    new = {"ticker": ticker, "side": body.side, "type": body.type, "shares": body.shares,
           "dollars": body.dollars, "limit_price": body.limit_price}
    waiting = [o for o in orders if o["status"] == "waiting"]
    problem = rules.check_new_order(new, prices[ticker], ledger, waiting, prices)
    if problem:
        raise PaperError(422, problem)
    sell = body.side == "sell"
    args = {"p_user": user_id, "p_buy_slip": str(BUY_SLIP),
            "p_prices": {t: str(p) for t, p in prices.items()},
            "p_need": "0" if sell else str(rules.reserve(new, prices[ticker])),
            "p_sell_shares": str(rules.order_shares(new, prices[ticker])) if sell else "0",
            "p_order": {"client_id": str(body.client_id), "ticker": ticker, "side": body.side, "type": body.type,
                        "shares": None if body.shares is None else str(body.shares),
                        "dollars": None if body.dollars is None else str(body.dollars),
                        "limit_price": None if body.limit_price is None else str(body.limit_price),
                        "placed_at": utc_now().isoformat()}}
    try:
        row = get_client().rpc("paper_place_order", args).execute().data
    except APIError as e:
        if str(e.message).startswith("paper:"):  # the database's last word on cash or shares
            raise PaperError(422, str(e.message)[6:].strip()) from None
        raise
    times: dict[str, datetime] = {}  # fills at once when the market is open and the latest price is good
    _, after, _ = settle(user_id, times)
    mine = next((o for o in after if str(o["id"]) == str(row["id"])), _order(row))
    return order_out(mine, company_name(ticker), prices[ticker], times.get(str(mine["id"])))


def cancel_order(user_id: str, order_id: str) -> dict:
    db = get_client()
    hit = db.table("paper_orders").update({"status": "cancelled"}).eq("id", order_id).eq("user_id", user_id) \
        .eq("status", "waiting").execute().data
    if not hit:
        row = db.table("paper_orders").select("*").eq("id", order_id).eq("user_id", user_id).execute().data
        if not row:
            raise PaperError(404, "Order not found")
        raise PaperError(409, "That order already filled." if row[0]["status"] == "filled"
                         else f"That order is already {row[0]['status']}.")
    return order_out(_order(hit[0]), company_name(hit[0]["ticker"]), None)


# ---- reading ----

def _pct(change: Decimal, base: Decimal) -> str:
    return money(change / base * 100) if base else "0.00"


def list_orders(user_id: str) -> dict:
    _, _, bars = settle(user_id)
    rows = get_client().table("paper_orders").select("*").eq("user_id", user_id) \
        .order("placed_at", desc=True).limit(ORDER_LIMIT).execute().data
    return {"orders": _outs([_order(r) for r in rows], bars)}


def account_view(user_id: str) -> dict:
    acct, orders, bars = settle(user_id)
    ledger = rules.build_ledger(acct["starting_cash"], orders)
    waiting = [o for o in orders if o["status"] == "waiting"]
    holdings, value, change, dates = [], ZERO, ZERO, []
    names = _names(list(ledger.shares))
    for t, n in sorted(ledger.shares.items()):
        avg = ledger.average_cost[t]
        q = _quote(bars, t)
        missing = q is None  # no price: valued at cost, and the day change is unknown (null), not zero
        price, prev, day = q or (avg, avg, None)
        dates.append(day)
        v, d, cost = n * price, n * (price - prev), n * avg
        value, change = value + v, change + d
        holdings.append({"ticker": t, "company_name": names[t], "shares": _q4(n), "average_cost": money(avg),
                         "price": money(price), "price_missing": missing, "value": money(v),
                         "day_change": None if missing else money(d),
                         "day_change_pct": None if missing else _pct(d, v - d), "total_return": money(v - cost),
                         "total_return_pct": _pct(v - cost, cost)})
    prices = {t: b[-1].close for t, b in bars.items()}
    set_aside = sum((rules.reserve(o, prices.get(o["ticker"])) for o in waiting if o["side"] == "buy"), ZERO)
    total = ledger.cash + value
    dates = [d for d in dates if d]
    return {"starting_cash": money(acct["starting_cash"]), "cash": money(ledger.cash),
            "available_cash": money(ledger.cash - set_aside), "holdings_value": money(value),
            "total_value": money(total), "day_change": money(change), "day_change_pct": _pct(change, total - change),
            "total_return": money(total - acct["starting_cash"]),
            "total_return_pct": _pct(total - acct["starting_cash"], acct["starting_cash"]),
            "as_of": max(dates).isoformat() if dates else None, "holdings": holdings,
            "waiting": _outs(list(reversed(waiting)), bars)}


def history(user_id: str) -> dict:
    acct = ensure_account(user_id)
    orders = [o for o in fetch_orders(user_id) if o["status"] == "filled"]
    start = datetime.fromisoformat(acct["created_at"]).astimezone(rules.NEW_YORK).date() \
        if isinstance(acct["created_at"], str) else acct["created_at"].astimezone(rules.NEW_YORK).date()
    end = last_close_day()
    bars = load_bars(["SPY"] + [o["ticker"] for o in orders], start, end) if start <= end else {}
    spy = {b.date: b.close for b in bars.get("SPY", ())}
    days = sorted(d for d in spy if d >= start)
    if not days:
        return {"points": []}
    cash0 = acct["starting_cash"]
    spy_shares = cash0 / spy[days[0]]
    closes = {t: {b.date: b.close for b in bs} for t, bs in bars.items()}
    ledger, last, i, points = rules.Ledger(cash0), {}, 0, []
    todo = sorted(orders, key=lambda o: (o["filled_on"], o["placed_at"]))
    if days[0] > start:
        points.append({"date": start.isoformat(), "value": money(cash0), "spy": money(cash0)})
    for d in days:
        while i < len(todo) and todo[i]["filled_on"] <= d:
            o = todo[i]
            ledger.apply(o["side"], o["ticker"], o["fill_shares"], o["fill_price"])
            i += 1
        for t, c in closes.items():
            if d in c:
                last[t] = c[d]
        v = ledger.cash + sum((n * last.get(t, ledger.average_cost[t]) for t, n in ledger.shares.items()), ZERO)
        points.append({"date": d.isoformat(), "value": money(v), "spy": money(spy_shares * spy[d])})
    return {"points": points}
