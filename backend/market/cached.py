import logging
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from threading import Lock
from time import monotonic
from typing import Callable

from market.base import Bar, Details, PriceProvider, SearchHit, check_range, check_ticker, normalize

log = logging.getLogger(__name__)

PAGE = 1000  # Supabase returns at most 1,000 rows per request
QUOTE_SECONDS = 5  # how long a latest price or a day's minute chart is reused
EDGE_DAYS = 7 # a stored history may start or end this far inside the request (weekends, holidays, young tickers)


class CachedProvider:
    """Cache around any provider: in memory, and in the prices_daily table when `table` is given.

    `table` returns the prices_daily table of a client that uses the secret key (the table has no user_id).
    Stored rows are fresh only if `fetched_on` is today (UTC). A refresh replaces the ticker's whole history:
    adjusted prices change on a split or dividend, so two downloads are never mixed.
    A database error never fails a test: the cache is skipped and the prices come from the provider.

    shortcut: the in-memory part is per process and not shared between workers; the table is shared.
    """

    def __init__(self, inner: PriceProvider, max_entries: int = 256, table: Callable[[], object] | None = None,
                 clock: Callable[[], float] = monotonic):
        self._inner = inner
        self._clock = clock
        self._live_cache: dict[tuple[str, str], tuple[float, object]] = {}
        self._max = max_entries
        self._table = table
        self._source = type(inner).__name__.removesuffix("Provider").lower() or "unknown"
        self._cache: OrderedDict[tuple[str, date, date, date], tuple[Bar, ...]] = OrderedDict()
        self._refreshed: set[tuple[str, date, date]] = set()  # (ticker, end, today) already downloaded again for a late end
        self._details: dict[str, tuple[date, Details]] = {}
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
        bars = self._read(ticker, start, end, today)
        if bars is None:
            bars = self._inner.get_bars(ticker, start, end)  # a failure here goes to the caller, as before
            self._write(ticker, bars, today)
            with self._lock:
                self._refreshed.add((ticker, end, today))  # just downloaded: a short end is a holiday, not a reason to ask again
        if end >= today:
            return bars  # today's bar may still be missing, so ask again next time
        with self._lock:
            self._cache[key] = bars
            if len(self._cache) > self._max:
                self._cache.popitem(last=False)
        return bars

    def get_details(self, ticker: str) -> Details:
        """Kept in memory for the rest of the UTC day. A failure is not kept."""
        check_ticker(ticker)
        today = datetime.now(timezone.utc).date()
        with self._lock:
            hit = self._details.get(ticker)
            if hit and hit[0] == today:
                return hit[1]
        details = self._inner.get_details(ticker)
        with self._lock:
            if len(self._details) >= self._max:
                self._details.clear()  # shortcut: forgets everything at once, costing one download each
            self._details[ticker] = (today, details)
        return details

    def search(self, query: str) -> tuple[SearchHit, ...]:
        return self._inner.search(query)

    def get_quote(self, ticker: str):
        return self._live("quote", ticker, self._inner.get_quote)

    def get_intraday(self, ticker: str):
        return self._live("intraday", ticker, self._inner.get_intraday)

    def _live(self, kind: str, ticker: str, fetch: Callable):
        """Kept QUOTE_SECONDS. A failure is not kept, and a slow download does not hold the lock."""
        check_ticker(ticker)
        now = self._clock()
        with self._lock:
            hit = self._live_cache.get((kind, ticker))
            if hit and 0 <= now - hit[0] < QUOTE_SECONDS:
                return hit[1]
        value = fetch(ticker)
        with self._lock:
            if len(self._live_cache) >= self._max:
                self._live_cache.clear()  # shortcut: forgets everything at once, costing one download each
            self._live_cache[(kind, ticker)] = (now, value)
        return value

    def _read(self, ticker: str, start: date, end: date, today: date) -> tuple[Bar, ...] | None:
        """The stored bars, or None for "download again": nothing stored, any row not from today, or a gap at an end."""
        if self._table is None:
            return None
        try:
            rows, first = [], 0
            while True:  # until an empty page, so a server that sends fewer than PAGE rows is still read to the end
                page = self._table().select("*").eq("ticker", ticker).gte("date", start.isoformat()) \
                    .lte("date", end.isoformat()).order("date").range(first, first + PAGE - 1).execute().data
                if not page:
                    break
                rows, first = rows + page, first + len(page)
            if not rows or any(r["fetched_on"] != today.isoformat() for r in rows):
                return None
            # Stored numbers are untrusted too: normalize checks every bar before it is used.
            bars = normalize(ticker, [Bar(date.fromisoformat(r["date"]), Decimal(str(r["open"])), Decimal(str(r["high"])),
                                          Decimal(str(r["low"])), Decimal(str(r["close"])), int(r["volume"]))
                                      for r in rows])
        except Exception:
            log.warning("Could not read stored prices for %s", ticker, exc_info=True)
            return None
        if bars[0].date > start + timedelta(days=EDGE_DAYS):
            return None
        # A hole in the middle (two downloads of different ranges on one day) is downloaded again.
        if any((b.date - a.date).days > EDGE_DAYS for a, b in zip(bars, bars[1:])):
            return None
        # A weekday after the last stored bar may be a missing bar. Download once per ticker, end and day:
        # after that the gap is a holiday, so what came back is used.
        late = any((bars[-1].date + timedelta(days=i)).weekday() < 5 for i in range(1, (end - bars[-1].date).days + 1))
        if late:
            with self._lock:
                if (ticker, end, today) not in self._refreshed:
                    if len(self._refreshed) > 4096:
                        self._refreshed.clear()  # shortcut: forgets old days all at once, costing one extra download each
                    self._refreshed.add((ticker, end, today))
                    return None
        return bars

    def _write(self, ticker: str, bars: tuple[Bar, ...], today: date) -> None:
        """New rows first, then the ticker's older rows go, so a reader never sees an empty history."""
        if self._table is None or not bars:
            return
        rows = [{"ticker": ticker, "date": b.date.isoformat(), "open": str(b.open), "high": str(b.high),
                 "low": str(b.low), "close": str(b.close), "volume": b.volume, "source": self._source,
                 "fetched_on": today.isoformat()} for b in bars]
        try:
            for i in range(0, len(rows), 500):
                self._table().upsert(rows[i:i + 500], on_conflict="ticker,date").execute()
            self._table().delete().eq("ticker", ticker).lt("fetched_on", today.isoformat()).execute()
        except Exception:
            log.warning("Could not store prices for %s", ticker, exc_info=True)  # the prices are fine, only uncached
