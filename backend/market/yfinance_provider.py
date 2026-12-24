import logging
import math
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Callable
from zoneinfo import ZoneInfo

import yfinance as yf
from yfinance.exceptions import YFPricesMissingError, YFTickerMissingError

from market.base import (
    TICKER_PATTERN,
    BadDataError,
    Bar,
    Details,
    SearchHit,
    NoDataError,
    ProviderUnavailableError,
    UnknownTickerError,
    check_range,
    check_ticker,
    normalize,
)

log = logging.getLogger(__name__)
NEW_YORK = ZoneInfo("America/New_York")
MARKET_CLOSE = time(16, 0)
TIMEOUT_SECONDS = 10
ROUNDING = Decimal("0.005")  # adjusting for dividends can push open or close just past high or low


def _number(value) -> Decimal | None:
    """Untrusted number from Yahoo: finite and positive, or None."""
    try:
        d = Decimal(str(value))
    except Exception:
        return None
    return d if d.is_finite() and d > 0 else None


def _text(value, limit: int = 100) -> str | None:
    return value.strip()[:limit] or None if isinstance(value, str) else None


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class YFinanceProvider:
    """Daily bars from Yahoo. Prices are adjusted for splits and dividends (auto_adjust=True)."""

    def __init__(self, now: Callable[[], datetime] = _utc_now):
        self._now = now

    def _last_finished_day(self) -> date:
        # Holidays and weekends need no special case: they have no bar.
        local = self._now().astimezone(NEW_YORK)
        return local.date() if local.time() >= MARKET_CLOSE else local.date() - timedelta(days=1)

    def get_bars(self, ticker: str, start: date, end: date) -> tuple[Bar, ...]:
        check_ticker(ticker)
        check_range(start, end)
        try:
            # yfinance's end date is exclusive.
            frame = yf.Ticker(ticker).history(
                start=start.isoformat(),
                end=(end + timedelta(days=1)).isoformat(),
                auto_adjust=True,
                timeout=TIMEOUT_SECONDS,
                raise_errors=True,  # otherwise yfinance turns an outage into an empty result
            )
        except YFPricesMissingError:  # a known ticker with nothing in this range
            raise NoDataError(f"No price data for {ticker} between {start} and {end}.") from None
        except YFTickerMissingError:
            raise UnknownTickerError(f"Unknown ticker {ticker}.") from None
        except Exception:  # yfinance and requests raise many types; never leak their text
            raise ProviderUnavailableError(f"Could not get prices for {ticker}. Try again later.") from None

        last = min(end, self._last_finished_day())
        bars = []
        for stamp, row in frame.iterrows():
            values = [row.get(c) for c in ("Open", "High", "Low", "Close")]
            if all(v is None or math.isnan(v) for v in values):
                continue  # a missing day stays missing
            day = stamp.date()
            if not start <= day <= last:
                continue
            bars.append(self._bar(ticker, day, values, row.get("Volume")))
        if not bars:
            raise NoDataError(f"No price data for {ticker} between {start} and {end}.")
        return normalize(ticker, bars)

    def get_details(self, ticker: str) -> Details:
        check_ticker(ticker)
        try:
            info = yf.Ticker(ticker).get_info()
        except Exception:
            raise ProviderUnavailableError(f"Could not get details for {ticker}. Try again later.") from None
        if not isinstance(info, dict) or info.get("quoteType") not in ("EQUITY", "ETF"):
            raise UnknownTickerError(f"Unknown ticker {ticker}.")
        name = info.get("longName") or info.get("shortName") or ticker
        about = info.get("longBusinessSummary") or info.get("longBusinessDescription")
        # Percent for both: Yahoo's dividendYield is already a percent, a fund's yield is a fraction.
        fund = _number(info.get("yield"))
        return Details(
            str(name)[:200], _text(info.get("fullExchangeName") or info.get("exchange")),
            "etf" if info["quoteType"] == "ETF" else "stock",
            _number(info.get("marketCap")), _number(info.get("trailingPE")),
            _number(info.get("dividendYield")) if info["quoteType"] == "EQUITY" else fund and fund * 100,
            _text(about, 1500))

    def search(self, query: str) -> tuple[SearchHit, ...]:
        try:
            quotes = yf.Search(query, max_results=8).quotes
        except Exception:
            log.exception("Ticker search failed")
            return ()
        hits = []
        for q in quotes if isinstance(quotes, list) else ():
            if not isinstance(q, dict):
                continue
            symbol = q.get("symbol")
            if q.get("quoteType") in ("EQUITY", "ETF") and isinstance(symbol, str) and TICKER_PATTERN.fullmatch(symbol):
                hits.append(SearchHit(symbol, _text(q.get("longname") or q.get("shortname"), 200) or symbol,
                                      _text(q.get("exchDisp")), "etf" if q["quoteType"] == "ETF" else "stock"))
        return tuple(hits)

    def get_intraday(self, ticker: str) -> tuple[tuple[datetime, Decimal], ...]:
        check_ticker(ticker)
        try:
            frame = yf.Ticker(ticker).history(period="1d", interval="1m", prepost=False, auto_adjust=False,
                                              timeout=TIMEOUT_SECONDS, raise_errors=True)
        except (YFPricesMissingError, YFTickerMissingError):
            raise NoDataError(f"No latest price for {ticker}.") from None
        except Exception:
            raise ProviderUnavailableError(f"Could not get the latest price for {ticker}. Try again later.") from None
        points = []
        for stamp, row in frame.iterrows():
            price = _number(row.get("Close"))
            if price is not None and stamp.tzinfo is not None:  # a bad or naive row is skipped, never guessed
                points.append((stamp.astimezone(timezone.utc), price))
        if not points:
            raise NoDataError(f"No latest price for {ticker}.")
        return tuple(sorted(points))

    def get_quote(self, ticker: str) -> tuple[Decimal, datetime]:
        time_, price = self.get_intraday(ticker)[-1]
        return price, time_

    @staticmethod
    def _bar(ticker: str, day: date, values: list, volume) -> Bar:
        try:
            if any(v is None or not math.isfinite(v) for v in values) or not math.isfinite(volume):
                raise ValueError
            o, h, l, c = (Decimal(str(v)) for v in values)
            vol = int(volume)
        except (ValueError, TypeError):
            raise BadDataError(f"Bad price values for {ticker} on {day}.") from None
        top, bottom = max(o, c), min(o, c)
        # Close a rounding gap only. Anything wider is left as is, and normalize() refuses it.
        if h < top <= h * (1 + ROUNDING):
            h = top
        if l > bottom >= l * (1 - ROUNDING):
            l = bottom
        return Bar(day, o, h, l, c, vol)
