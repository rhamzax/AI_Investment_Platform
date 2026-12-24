"""Stock pages, charts and Explore (docs/design/M2-1.md). Prices come only from the PriceProvider cache:
last closing prices with their date. No yfinance here."""
import logging
from datetime import timedelta, timezone
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from auth import CurrentUser, get_current_user
from market import InvalidTickerError, MarketDataError, NoDataError, ProviderUnavailableError, UnknownTickerError
from market.base import check_ticker
from market.hours import NEW_YORK, is_open
from paper import service
from paper.rules import last_close_day, money, usable_quote
from paper.universe import GROUPS, NAMES

log = logging.getLogger(__name__)
router = APIRouter()
User = Annotated[CurrentUser, Depends(get_current_user)]

RANGE_DAYS = {"1W": 7, "1M": 31, "3M": 92, "1Y": 366, "5Y": 1827}
SPARK_POINTS, MOVERS = 30, 5
_explore: tuple | None = None  # (day, response): prices only change after a close


def _num(x: Decimal | None) -> str | None:
    return None if x is None else f"{x:f}"


def _pct(change: Decimal, base: Decimal) -> str:
    return money(change / base * 100) if base else "0.00"


def _bars(ticker: str, days: int):
    end = last_close_day()
    return _load(ticker, lambda t: service.provider.get_bars(t, end - timedelta(days=days), end))


def _load(ticker: str, fetch):
    """(ticker, fetch(ticker)) with every provider failure turned into a plain error."""
    try:
        ticker = check_ticker(ticker.upper())
        bars = fetch(ticker)
    except InvalidTickerError as e:
        raise HTTPException(422, str(e)) from None
    except (UnknownTickerError, NoDataError):
        raise HTTPException(404, f"We couldn't find prices for {ticker.upper()}.") from None
    except ProviderUnavailableError:
        raise HTTPException(503, "Prices are unavailable right now, try again.") from None
    except MarketDataError:
        raise HTTPException(502, f"The prices for {ticker.upper()} look wrong, so we aren't showing them.") from None
    return ticker, bars


@router.get("/market/stocks/{ticker}")
def stock(ticker: str, user: User):
    ticker, bars = _bars(ticker, RANGE_DAYS["1Y"])
    last, prev = bars[-1], (bars[-2] if len(bars) > 1 else bars[-1])
    try:
        d = service.provider.get_details(ticker)
        name, exchange, kind, cap, pe, dy, about = d.company_name, d.exchange, d.kind, d.market_cap, d.pe_ratio, \
            d.dividend_yield, d.about
    except MarketDataError:  # the page still works from prices alone
        name, exchange, kind, cap, pe, dy, about = NAMES.get(ticker, ticker), None, "stock", None, None, None, None
    now, live = service.utc_now(), None
    if is_open(now):  # the latest price, if it is good enough to trade at; otherwise the page shows the last close
        try:
            live = usable_quote(service.provider.get_quote(ticker), now)
        except Exception:
            log.warning("No latest price for %s", ticker, exc_info=True)
    if live:  # bars end at the last close, so that close is the day before: the change is against it
        price, prev = live[0], last
    else:
        price = last.close
    change = price - prev.close
    return {"ticker": ticker, "company_name": name, "exchange": exchange, "kind": kind, "price": money(price),
            "price_time": live[1].astimezone(timezone.utc).isoformat() if live else None, "market_open": is_open(now),
            "as_of": last.date.isoformat(), "day_change": money(change), "day_change_pct": _pct(change, prev.close),
            "open": money(last.open), "high": money(last.high), "low": money(last.low), "volume": last.volume,
            "high_52w": money(max(b.high for b in bars)), "low_52w": money(min(b.low for b in bars)),
            "market_cap": _num(cap), "pe_ratio": _num(pe), "dividend_yield": _num(dy), "about": about}


@router.get("/market/stocks/{ticker}/chart")
def chart(ticker: str, user: User, range: Annotated[Literal["1D", "1W", "1M", "3M", "1Y", "5Y"], Query()] = "1M"):
    if range == "1D":
        return _day_chart(ticker)
    _, bars = _bars(ticker, RANGE_DAYS[range])
    change = bars[-1].close - bars[0].close
    return {"range": range, "points": [{"date": b.date.isoformat(), "close": money(b.close)} for b in bars],
            "change": money(change), "change_pct": _pct(change, bars[0].close)}


def _day_chart(ticker: str):
    """One point a minute for the latest session; `date` is a UTC time here, a date in the other ranges.
    The change is against the close before that session (the first point when that close is unknown)."""
    ticker, points = _load(ticker, service.provider.get_intraday)
    session = points[-1][0].astimezone(NEW_YORK).date()
    points = [p for p in points if p[0].astimezone(NEW_YORK).date() == session]
    base = points[0][1]
    try:
        earlier = [b for b in service.provider.get_bars(ticker, session - timedelta(days=10), session) if b.date < session]
        base = earlier[-1].close if earlier else base
    except MarketDataError:
        log.warning("No earlier close for %s", ticker, exc_info=True)
    change = points[-1][1] - base
    return {"range": "1D", "points": [{"date": t.astimezone(timezone.utc).isoformat(), "close": money(p)} for t, p in points],
            "change": money(change), "change_pct": _pct(change, base)}


@router.get("/market/explore")
def explore(user: User):
    global _explore
    end = last_close_day()
    if _explore and _explore[0] == end:
        return _explore[1]
    bars = service.load_bars(list(NAMES), end - timedelta(days=60), end)  # a stock that fails is left out
    groups, flat = [], []
    for gid, title, members in GROUPS:
        stocks = []
        for t, name in members:
            b = bars.get(t)
            if not b:
                continue
            prev = b[-2].close if len(b) > 1 else b[-1].close
            pct = (b[-1].close - prev) / prev * 100
            stocks.append({"ticker": t, "company_name": name, "price": money(b[-1].close),
                           "day_change_pct": money(pct), "spark": [money(x.close) for x in b[-SPARK_POINTS:]]})
            flat.append((pct, stocks[-1]))
        if stocks:
            groups.append({"id": gid, "title": title, "stocks": stocks})
    flat.sort(key=lambda p: p[0])
    result = {"movers_up": [s for p, s in reversed(flat[-MOVERS:]) if p > 0],
              "movers_down": [s for p, s in flat[:MOVERS] if p < 0], "groups": groups}
    if len(flat) == len(NAMES):  # a partial page is not kept for the day
        _explore = (end, result)
    return result


@router.get("/tickers/search")
def search_tickers(q: Annotated[str, Query(max_length=50)], user: User):
    q = q.strip()
    if not q:
        return {"results": []}
    return {"results": [{"ticker": h.ticker, "company_name": h.company_name, "exchange": h.exchange, "kind": h.kind}
                        for h in service.provider.search(q)]}
