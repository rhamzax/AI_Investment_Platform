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
from fractions import Fraction
from math import lcm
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
