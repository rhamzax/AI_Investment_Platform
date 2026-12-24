import math
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Callable
from zoneinfo import ZoneInfo

import yfinance as yf
from yfinance.exceptions import YFPricesMissingError, YFTickerMissingError

from market.base import (
    BadDataError,
    Bar,
    NoDataError,
    ProviderUnavailableError,
    UnknownTickerError,
    check_range,
    check_ticker,
    normalize,
)

NEW_YORK = ZoneInfo("America/New_York")
MARKET_CLOSE = time(16, 0)
TIMEOUT_SECONDS = 10
ROUNDING = Decimal("0.005")  # adjusting for dividends can push open or close just past high or low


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
