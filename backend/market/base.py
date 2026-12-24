import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol, Sequence

# One safe ticker shape everywhere: uppercase letters, digits, dot, dash; at most 10 characters.
TICKER_PATTERN = re.compile(r"[A-Z0-9.\-]{1,10}")


class MarketDataError(Exception):
    """Base error. Messages name the ticker and nothing internal."""


class InvalidTickerError(MarketDataError):
    pass


class UnknownTickerError(MarketDataError):
    pass


class NoDataError(MarketDataError):
    pass


class BadDataError(MarketDataError):
    pass


class ProviderUnavailableError(MarketDataError):
    pass


@dataclass(frozen=True)
class Bar:
    date: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


@dataclass(frozen=True)
class Details:
    """About one listed company or fund. Numbers the source does not give are None."""
    company_name: str
    exchange: str | None
    kind: str  # "stock" or "etf"
    market_cap: Decimal | None
    pe_ratio: Decimal | None
    dividend_yield: Decimal | None  # percent, 0.44 means 0.44%
    about: str | None


@dataclass(frozen=True)
class SearchHit:
    ticker: str
    company_name: str
    exchange: str | None
    kind: str


class PriceProvider(Protocol):
    def get_bars(self, ticker: str, start: date, end: date) -> tuple[Bar, ...]:
        """Daily bars for `ticker`, start and end both included, oldest first, one per date."""
        ...

    def get_details(self, ticker: str) -> Details:
        """Company details. Raises a MarketDataError subclass when there are none."""
        ...

    def search(self, query: str) -> tuple[SearchHit, ...]:
        """Stocks and ETFs matching the text, at most 8. An outage gives an empty tuple."""
        ...

    def get_quote(self, ticker: str) -> tuple[Decimal, datetime]:
        """(latest price, its time with a time zone). May be delayed, so callers check the time.
        Raises a MarketDataError subclass when there is none."""
        ...

    def get_intraday(self, ticker: str) -> tuple[tuple[datetime, Decimal], ...]:
        """(time, price) once a minute for the latest session, oldest first. Raises a MarketDataError subclass when there is none."""
        ...


def check_ticker(ticker: str) -> str:
    if not isinstance(ticker, str) or not TICKER_PATTERN.fullmatch(ticker):
        raise InvalidTickerError(
            "Ticker must be 1-10 characters: uppercase letters, digits, dot or dash."
        )
    return ticker


def check_range(start: date, end: date) -> None:
    if start > end:
        raise ValueError("start date must not be after end date")


def check_bar(ticker: str, bar: Bar) -> None:
    """Raise BadDataError unless the bar's numbers are finite, positive and consistent."""
    prices = (bar.open, bar.high, bar.low, bar.close)
    if not all(p.is_finite() and p > 0 for p in prices) or bar.volume < 0:
        raise BadDataError(f"Bad price values for {ticker} on {bar.date}.")
    if bar.high < max(prices) or bar.low > min(prices):
        raise BadDataError(f"Inconsistent open/high/low/close for {ticker} on {bar.date}.")


def normalize(ticker: str, bars: Sequence[Bar]) -> tuple[Bar, ...]:
    """Validate, sort by date and drop duplicate dates (last one wins). Gaps stay gaps."""
    for bar in bars:
        check_bar(ticker, bar)
    return tuple(sorted({b.date: b for b in bars}.values(), key=lambda b: b.date))
