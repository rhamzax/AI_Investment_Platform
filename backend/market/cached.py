from collections import OrderedDict
from datetime import date, datetime, timezone
from threading import Lock

from market.base import Bar, PriceProvider, check_range, check_ticker


class CachedProvider:
    """In-memory cache around any provider.

    shortcut: lives only as long as the process and is not shared between workers;
    replace with the prices_daily database cache when that lands.
    """

    def __init__(self, inner: PriceProvider, max_entries: int = 256):
        self._inner = inner
        self._max = max_entries
        self._cache: OrderedDict[tuple[str, date, date, date], tuple[Bar, ...]] = OrderedDict()
        self._lock = Lock()  # FastAPI serves requests from several threads

    def get_bars(self, ticker: str, start: date, end: date) -> tuple[Bar, ...]:
        check_ticker(ticker)
        check_range(start, end)
        # Exact range, so a hit never returns fewer days than asked for. Today's date is in the key
        # because a split or dividend restates every past price, so nothing is kept past the day.
        today = datetime.now(timezone.utc).date()
        key = (ticker, start, end, today)
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]
        bars = self._inner.get_bars(ticker, start, end)
        if end >= today:
            return bars  # today's bar may still be missing, so ask again next time
        with self._lock:
            self._cache[key] = bars
            if len(self._cache) > self._max:
                self._cache.popitem(last=False)
        return bars
