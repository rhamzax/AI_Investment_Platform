"""When the US stock market is open: weekends, NYSE holidays and the 13:00 early closes. No network.

shortcut: only the yearly holidays are known. A one-off closure (a national day of mourning, a storm) is not,
so add it to EXTRA_CLOSED when it happens. Juneteenth is counted from 2022, when the market started to close for it.
"""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")
OPEN, CLOSE, EARLY_CLOSE = time(9, 30), time(16, 0), time(13, 0)
EXTRA_CLOSED: set[date] = set()


def _nth(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta((weekday - first.weekday()) % 7 + 7 * (n - 1))


def _easter(y: int) -> date:  # the usual Gregorian calculation
    a, b, c = y % 19, y // 100, y % 100
    d, e = divmod(b, 4)
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    m = (a + 11 * h + 22 * ((32 + 2 * e + 2 * i - h - k) % 7)) // 451
    month, day = divmod(h + (32 + 2 * e + 2 * i - h - k) % 7 - 7 * m + 114, 31)
    return date(y, month, day + 1)


def _observed(d: date) -> date:
    """A holiday on Saturday is taken on Friday, on Sunday on Monday."""
    return d - timedelta(1) if d.weekday() == 5 else d + timedelta(1) if d.weekday() == 6 else d


def holidays(y: int) -> set[date]:
    out = {_nth(y, 1, 0, 3), _nth(y, 2, 0, 3), _easter(y) - timedelta(2), date(y, 5, 31) - timedelta(date(y, 5, 31).weekday()),
           _observed(date(y, 7, 4)), _nth(y, 9, 0, 1), _nth(y, 11, 3, 4), _observed(date(y, 12, 25))}
    if date(y, 1, 1).weekday() != 5:  # New Year's Day on a Saturday is not moved to Friday 31 December
        out.add(_observed(date(y, 1, 1)))
    if y >= 2022:
        out.add(_observed(date(y, 6, 19)))
    return out


def _closed(d: date) -> bool:
    return d.weekday() > 4 or d in holidays(d.year) or d in EXTRA_CLOSED


def close_time(d: date) -> time | None:
    """16:00, or 13:00 on an early close; None when the market is shut all day."""
    if _closed(d):
        return None
    thanksgiving = _nth(d.year, 11, 3, 4)
    early = d == thanksgiving + timedelta(1) or (d.month, d.day) == (12, 24) \
        or ((d.month, d.day) == (7, 3) and date(d.year, 7, 4).weekday() < 5)  # 4 July itself is a weekday
    return EARLY_CLOSE if early else CLOSE


def is_open(at: datetime) -> bool:
    """True from 9:30 up to, not including, the close, New York time. `at` must have a time zone."""
    local = at.astimezone(NEW_YORK)
    close = close_time(local.date())
    return close is not None and OPEN <= local.time() < close
