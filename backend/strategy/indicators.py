"""Daily indicators. Value i uses xs[0..i] only; None until there is enough history.

Number type: fractions.Fraction. It is exact, so results are identical on every run and
machine, equality in crosses_above/below is real equality, and it matches the Lean model's Rat.
Decimal inputs convert to Fraction without loss.

ema seeding: the first value (index period-1) is the sma of the first `period` values,
then ema = prev + 2/(period+1) * (x - prev).
rsi seeding: the first value (index period, needing `period` changes) uses the simple mean of
the first `period` gains and losses, then Wilder: avg = (prev*(period-1) + now) / period.
rsi is 100 when prices never fall in the averaging window, 50 when they never move.
"""
from decimal import Decimal, localcontext
from fractions import Fraction
from math import isqrt, lcm
from typing import Sequence

Series = list[Fraction | None]


def _check(xs: Sequence, period: int) -> list[Fraction]:
    if isinstance(period, bool) or not isinstance(period, int) or period < 1:
        raise ValueError("period must be a whole number of at least 1.")
    return [Fraction(x) for x in xs]  # exact for int, Decimal and Fraction


def sma(xs: Sequence[Fraction], period: int) -> Series:
    xs = _check(xs, period)
    out: Series = []
    total = Fraction(0)
    for i, x in enumerate(xs):
        total += x
        if i >= period:
            total -= xs[i - period]
        out.append(total / period if i >= period - 1 else None)
    return out


def ema(xs: Sequence[Fraction], period: int) -> Series:
    xs = _check(xs, period)
    alpha = Fraction(2, period + 1)
    out: Series = []
    prev = None
    for i, x in enumerate(xs):
        if i == period - 1:
            prev = Fraction(sum(xs[:period], Fraction(0))) / period
        elif prev is not None:
            prev = prev + alpha * (x - prev)
        out.append(prev)
    return out


def rsi(xs: Sequence[Fraction], period: int) -> Series:
    xs = _check(xs, period)
    out: Series = [None] * min(len(xs), period)
    if len(xs) <= period:
        return out
    changes = [Fraction(xs[i]) - xs[i - 1] for i in range(1, len(xs))]
    # Same exact numbers as Fraction arithmetic, without its gcd on every step: on day i,
    # avg gain = g / (q * p^(i-period+1)) with g a whole number (avg loss likewise), so
    # 100 - 100 / (1 + gain/loss) = 100 * g / (g + l), reduced once.
    q = lcm(*(c.denominator for c in changes))
    ints = [c.numerator * (q // c.denominator) for c in changes]
    g = sum(max(c, 0) for c in ints[:period])
    l = sum(max(-c, 0) for c in ints[:period])
    pw = period
    for i in range(period, len(xs)):
        if i > period:
            c = ints[i - 1]
            g = g * (period - 1) + max(c, 0) * pw
            l = l * (period - 1) + max(-c, 0) * pw
            pw *= period
        if l == 0:
            out.append(Fraction(50) if g == 0 else Fraction(100))
        else:
            out.append(Fraction(100 * g, g + l))
    return out


def highest(xs: Sequence[Fraction], period: int) -> Series:
    xs = _check(xs, period)
    return [Fraction(max(xs[i - period + 1:i + 1])) if i >= period - 1 else None for i in range(len(xs))]


def lowest(xs: Sequence[Fraction], period: int) -> Series:
    xs = _check(xs, period)
    return [Fraction(min(xs[i - period + 1:i + 1])) if i >= period - 1 else None for i in range(len(xs))]


BY_NAME = {"sma": sma, "ema": ema, "rsi": rsi, "highest": highest, "lowest": lowest}


# ---- M1-27 A1: indicators the TradingAgents paper names. Not in BY_NAME, so not in the StrategySpec
# (that would change SPEC §5). They feed the baselines. Same rules: value i reads inputs[0..i] only,
# None until there is enough history.

def _sqrt(x: Fraction) -> Fraction:
    """Exact when x is a square of a fraction (so sd = 2 stays 2); otherwise 60 significant digits."""
    n, d = isqrt(x.numerator), isqrt(x.denominator)
    if n * n == x.numerator and d * d == x.denominator:
        return Fraction(n, d)
    with localcontext(prec=60):  # shortcut: irrational roots rounded at 1e-60; deterministic on every machine
        return Fraction((Decimal(x.numerator) / x.denominator).sqrt())


def _sub(a: Series, b: Series) -> Series:
    return [None if x is None or y is None else x - y for x, y in zip(a, b)]


def _wilder(xs: Series, period: int) -> Series:
    """Wilder smoothing: the first value is the mean of the first `period` real values, then
    avg = (prev*(period-1) + x) / period. Same seeding as rsi above."""
    out: Series = []
    seen, prev = [], None
    for x in xs:
        if x is None:
            out.append(None)
            continue
        if prev is None:
            seen.append(x)
            if len(seen) == period:
                prev = sum(seen, Fraction(0)) / period
        else:
            prev = (prev * (period - 1) + x) / period
        out.append(prev)
    return out


# shortcut: macd, kdj and adx chain smoothers whose exact Fractions grow without bound (adx took
# 300 s for one ticker over 10 years, macd 4 s). They run in 60-digit Decimal instead, rounded once
# per step, deterministic on every machine, like backtest._sharpe. A cross is then wrong only when
# the two lines are within about 1e-55 of each other. Use exact Fractions if one ever goes into the spec.
def _dec(x: Fraction | None) -> Decimal | None:
    return None if x is None else Decimal(x.numerator) / x.denominator  # call inside localcontext(prec=60)


def _frac(xs: list) -> Series:
    return [None if x is None else Fraction(x) for x in xs]


def _smooth60(xs: list, period: int, a: int, b: int, c: int, start=None) -> list:
    """y = (a*prev + b*x) / c over the real values of xs (leading Nones kept). prev starts at `start`,
    or when None, at the mean of the first `period` real values, which is then the first output."""
    out, seen, prev = [], [], start
    for x in xs:
        if x is None:
            out.append(None)
            continue
        if prev is None:
            seen.append(x)
            if len(seen) == period:
                prev = sum(seen) / period
        else:
            prev = (a * prev + b * x) / c
        out.append(prev)
    return out


def macd(xs: Sequence, fast: int = 12, slow: int = 26, signal: int = 9) -> tuple[Series, Series, Series]:
    """Appel: macd = ema(fast) - ema(slow); signal = ema(signal) of macd, seeded at its first `signal`
    values; histogram = macd - signal. Every ema seeded with an sma, as ema() is."""
    xs = _check(xs, fast)
    _check((), slow), _check((), signal)
    with localcontext(prec=60):
        d = [_dec(x) for x in xs]
        f, s = (_smooth60(d, p, p - 1, 2, p + 1) for p in (fast, slow))
        line = [None if y is None or z is None else y - z for y, z in zip(f, s)]
        sig = _smooth60(line, signal, signal - 1, 2, signal + 1)
    line, sig = _frac(line), _frac(sig)
    return line, sig, _sub(line, sig)


def _mean_sd(xs: Sequence, period: int) -> tuple[Series, Series]:
    """Rolling mean and population sd (divide by period, as Bollinger did), from running sums."""
    xs = _check(xs, period)
    means: Series = []
    sds: Series = []
    s = s2 = Fraction(0)
    for i, x in enumerate(xs):
        s += x
        s2 += x * x
        if i >= period:
            s, s2 = s - xs[i - period], s2 - xs[i - period] ** 2
        if i < period - 1:
            means.append(None)
            sds.append(None)
        else:
            m = s / period
            means.append(m)
            sds.append(_sqrt(s2 / period - m * m))
    return means, sds


def bollinger(xs: Sequence, period: int = 20, k=2) -> tuple[Series, Series, Series]:
    """(mid, upper, lower): mid = sma(period), bands = mid +- k * population sd over the same days."""
    means, sds = _mean_sd(xs, period)
    k = Fraction(k)
    up = [None if m is None else m + k * s for m, s in zip(means, sds)]
    lo = [None if m is None else m - k * s for m, s in zip(means, sds)]
    return means, up, lo


def zscore(xs: Sequence, period: int = 20) -> Series:
    """(x - mean) / population sd over the last `period` values, x included. 0 when every value is
    equal (x is then the mean)."""
    xs = _check(xs, period)
    means, sds = _mean_sd(xs, period)
    return [None if m is None else Fraction(0) if s == 0 else (x - m) / s for x, m, s in zip(xs, means, sds)]


def true_range(high: Sequence, low: Sequence, close: Sequence) -> Series:
    """max(high - low, |high - prev close|, |low - prev close|). None on bar 0, which has no prev close."""
    h, l, c = (_check(v, 1) for v in (high, low, close))
    return [None] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, len(c))]


def atr(high: Sequence, low: Sequence, close: Sequence, period: int = 14) -> Series:
    """Wilder's ATR: first value at bar `period` = mean of true ranges 1..period, then Wilder smoothing.
    Not the same as backtest/core_position.atr, which is a plain 14-day mean ending the bar before, and
    is left alone because Core Position's worked examples depend on it."""
    _check((), period)
    return _wilder(true_range(high, low, close), period)


def adx(high: Sequence, low: Sequence, close: Sequence, period: int = 14) -> Series:
    """Wilder's ADX. +DM = up move if it beats the down move and is positive, else 0 (-DM mirrors it).
    TR, +DM and -DM are Wilder-smoothed (averages: the ratios equal Wilder's running sums);
    DI = 100 * DM / TR; DX = 100 * |DI+ - DI-| / (DI+ + DI-), 0 when both are 0; ADX = Wilder(DX).
    First value at bar 2*period - 1."""
    h, l = _check(high, period), _check(low, period)
    tr = _wilder(true_range(high, low, close), period)
    up: Series = [None]
    dn: Series = [None]
    for i in range(1, len(h)):
        u, d = h[i] - h[i - 1], l[i - 1] - l[i]
        up.append(u if u > d and u > 0 else Fraction(0))
        dn.append(d if d > u and d > 0 else Fraction(0))
    pdm, mdm = _wilder(up, period), _wilder(dn, period)
    dx = []
    with localcontext(prec=60):
        for t, p, m in zip(tr, pdm, mdm):
            if t is None:
                dx.append(None)
            elif t == 0 or p + m == 0:
                dx.append(Decimal(0))  # no range or no directional move: no trend
            else:
                dx.append(100 * abs(_dec(p) - _dec(m)) / _dec(p + m))  # the 100/TR in each DI cancels
        return _frac(_smooth60(dx, period, period - 1, 1, period))


def supertrend(high: Sequence, low: Sequence, close: Sequence, period: int = 10, mult=3) -> Series:
    """The common (Olivier Seban / TradingView) form on Wilder's ATR. mid = (high+low)/2, basic bands
    mid +- mult*ATR. The upper band only falls (resets when the prev close was above it), the lower band
    only rises (resets when the prev close was below it). The line is the upper band while the close
    stays at or below it, and flips to the lower band when the close goes above it (and back likewise).
    On the first bar with an ATR it is the upper band if the close is at or below it, else the lower."""
    h, l, c = _check(high, period), _check(low, period), _check(close, period)
    a, mult = atr(h, l, c, period), Fraction(mult)
    out: Series = []
    ub = lb = st = None
    for i, x in enumerate(a):
        if x is None:
            out.append(None)
            continue
        mid = (h[i] + l[i]) / 2
        bu, bl = mid + mult * x, mid - mult * x
        if st is None:
            ub, lb = bu, bl
            st_upper = c[i] <= ub
        else:
            was_upper = st == ub
            ub = bu if bu < ub or c[i - 1] > ub else ub
            lb = bl if bl > lb or c[i - 1] < lb else lb
            st_upper = c[i] <= ub if was_upper else c[i] < lb
        st = ub if st_upper else lb
        out.append(st)
    return out


def cci(high: Sequence, low: Sequence, close: Sequence, period: int = 20) -> Series:
    """Lambert: tp = (high+low+close)/3; (tp - sma(tp)) / (0.015 * mean absolute deviation of tp
    from that sma). 0 when every tp in the window is equal."""
    h, l, c = _check(high, period), _check(low, period), _check(close, period)
    tp = [(x + y + z) / 3 for x, y, z in zip(h, l, c)]
    out: Series = []
    for i, m in enumerate(sma(tp, period)):
        if m is None:
            out.append(None)
            continue
        mad = sum((abs(v - m) for v in tp[i - period + 1:i + 1]), Fraction(0)) / period
        out.append(Fraction(0) if mad == 0 else (tp[i] - m) / (Fraction(15, 1000) * mad))
    return out


def vwma(close: Sequence, volume: Sequence, period: int = 20) -> Series:
    """sum(close * volume) / sum(volume) over the last `period` bars. None when that volume is 0."""
    c, v = _check(close, period), _check(volume, period)
    num, den = sma([x * y for x, y in zip(c, v)], period), sma(v, period)
    return [None if n is None or d == 0 else n / d for n, d in zip(num, den)]


def vr(close: Sequence, volume: Sequence, period: int = 26) -> Series:
    """Volume ratio as in stockstats: over the last `period` bars, AV = volume on days the close rose,
    BV fell, CV unchanged; VR = (AV + CV/2) / (BV + CV/2) * 100. Each day needs the previous close,
    so the first value is at bar `period`. None when BV + CV/2 is 0 (every day rose: no ratio)."""
    c, v = _check(close, period), _check(volume, period)
    out: Series = [None] * min(len(c), period)
    for i in range(period, len(c)):
        av = bv = cv = Fraction(0)
        for j in range(i - period + 1, i + 1):
            if c[j] > c[j - 1]:
                av += v[j]
            elif c[j] < c[j - 1]:
                bv += v[j]
            else:
                cv += v[j]
        out.append(None if bv + cv / 2 == 0 else (av + cv / 2) / (bv + cv / 2) * 100)
    return out


def kdj(high: Sequence, low: Sequence, close: Sequence, n: int = 9, k: int = 3, d: int = 3) -> tuple[Series, Series, Series]:
    """The Chinese-market KDJ (as stockstats): RSV = (close - lowest low(n)) / (highest high(n) -
    lowest low(n)) * 100, 50 when that range is 0. K = ((k-1)*K_prev + RSV)/k and D = ((d-1)*D_prev + K)/d,
    both starting from 50 the day before bar n-1. J = 3K - 2D."""
    h, l, c = _check(high, n), _check(low, n), _check(close, n)
    _check((), k), _check((), d)
    hh, ll = highest(h, n), lowest(l, n)
    with localcontext(prec=60):
        rsv = [None if hi is None else Decimal(50) if hi == lo else _dec((x - lo) / (hi - lo) * 100)
               for hi, lo, x in zip(hh, ll, c)]
        ks = _smooth60(rsv, 1, k - 1, 1, k, Decimal(50))
        ds = _smooth60(ks, 1, d - 1, 1, d, Decimal(50))
    ks, ds = _frac(ks), _frac(ds)
    return ks, ds, [None if x is None else 3 * x - 2 * y for x, y in zip(ks, ds)]
