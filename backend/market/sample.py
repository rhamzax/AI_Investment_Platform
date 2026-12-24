import random
import zlib
from datetime import date, timedelta
from decimal import Decimal

from market.base import Bar, Details, NoDataError, SearchHit, check_range, check_ticker, normalize


class SampleProvider:
    """Made-up prices for tests and demos. Same ticker and dates always give the same bars."""

    def __init__(self, seed: int = 0):
        self.seed = seed

    def get_bars(self, ticker: str, start: date, end: date) -> tuple[Bar, ...]:
        check_ticker(ticker)
        check_range(start, end)
        # Each date's price depends only on (seed, ticker, date), so a sub-range matches the full range.
        base = zlib.crc32(ticker.encode()) % 100 + 50
        origin = date(2000, 1, 3)
        rng = random.Random(f"{self.seed}:{ticker}")
        level = Decimal(base)
        bars = []
        day = origin
        while day <= end:
            step = Decimal(rng.randint(-200, 200)) / 100  # always drawn so the walk is range-independent
            volume = 1_000_000 + rng.randint(0, 99_999)
            o = level
            level = max(Decimal("1"), level + step)
            if day >= start and day.weekday() < 5:
                hi = max(o, level) + Decimal("0.50")
                lo = max(Decimal("0.50"), min(o, level) - Decimal("0.50"))
                bars.append(Bar(day, o, hi, lo, level, volume))
            day += timedelta(days=1)
        return normalize(ticker, bars)

    def get_details(self, ticker: str) -> Details:
        check_ticker(ticker)
        return Details(f"{ticker} Inc.", "NASDAQ", "stock", None, None, None, None)

    def search(self, query: str) -> tuple[SearchHit, ...]:
        return ()

    def get_quote(self, ticker: str):
        raise NoDataError(f"No latest price for {ticker}: made-up prices have no live quotes.")  # never invent a live price

    get_intraday = get_quote
