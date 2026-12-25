"""M1-28 I1: the A/B/C date parts, stretch scores, the keep rule and the neighbour check.
Code decides what is kept; agents only propose. Every number is read from a record that
run_backtest wrote over A and B only (C is never passed in during a loop)."""
from decimal import MAX_EMAX, MAX_PREC, MIN_EMIN, Context, Decimal, localcontext
from fractions import Fraction
from math import sqrt
from statistics import NormalDist, fmean, stdev

from backtest import HELD_OUT_PCT

STRETCHES = 4
MARGIN = Fraction(1, 2)  # points a stretch must be beaten by (design §2.5)
ALPHA = 0.05  # chance of keeping a pure-luck change, shared out over every version tried


def _cut(n: int) -> int:
    return n - n * HELD_OUT_PCT // 100  # the same split run_backtest makes


def parts(days: list) -> tuple[list, list, list]:
    """A, B, C from the SPY trading days of the whole test. run_backtest(spec, bars, spy, A[0], B[-1])
    splits its own days into exactly A | B."""
    k = _cut(len(days))
    j = _cut(k)
    if j < 1 or k - j < STRETCHES or k == len(days):
        raise ValueError(f"Need at least {STRETCHES} days in B and one day in A and in C.")
    return days[:j], days[j:k], days[k:]


def _b(record: dict) -> tuple[list, int]:
    d = record["days"]
    j = d["dates"].index(d["split_date"])
    if j < 1 or len(d["dates"]) - j < STRETCHES:
        raise ValueError(f"The record has fewer than {STRETCHES} days after its split.")
    n = len(d["dates"]) - j
    return [j + n * s // STRETCHES for s in range(STRETCHES + 1)], j


_EXACT = Context(prec=MAX_PREC, Emax=MAX_EMAX, Emin=MIN_EMIN)  # Decimal products never round here


def _score(values: list) -> Fraction:
    """Return % minus max drawdown %, both from values[0], the close before the stretch's first day.
    Exact: the deepest fall is found by comparing low/peak ratios as exact Decimal cross products, and
    only that pair goes through Fraction (parsing every value as a Fraction was the slow part)."""
    with localcontext(_EXACT):
        vs = [Decimal(str(v)) for v in values]
        if not vs[0] > 0:
            raise ValueError("A stretch must start from a value above zero.")
        peak = low = low_peak = vs[0]  # low / low_peak is the smallest value / running peak so far
        for v in vs:
            if v > peak:
                peak = v
            elif v * low_peak < low * peak:  # v/peak < low/low_peak; both peaks are > 0
                low, low_peak = v, peak
    first, last, low, low_peak = (Fraction(x) for x in (vs[0], vs[-1], low, low_peak))
    return (last / first - 1 - (low_peak - low) / low_peak) * 100


def _scores(record: dict, key: str) -> list:
    bounds, _ = _b(record)
    return [_score(record["days"][key][lo - 1:hi]) for lo, hi in zip(bounds, bounds[1:])]


def stretch_scores(record: dict) -> dict:
    """B (the record's own held-out days) cut into 4 equal stretches. Each is measured from the value at
    the close before it, as the engine measures held_out. SPY gets the same measure, for display only."""
    bounds, _ = _b(record)
    d = record["days"]
    return {"dates": [[d["dates"][lo], d["dates"][hi - 1]] for lo, hi in zip(bounds, bounds[1:])],
            "strategy": _scores(record, "value"), "spy": _scores(record, "spy")}


def luck_chance(candidate: dict, current: dict) -> float:
    """One-sided paired test on B's daily returns: how likely chance alone gives a lead this big.
    shortcut: normal approximation, fine for B's ~500 days; use Student's t if B ever gets short."""
    _, j = _b(current)
    if candidate["days"]["dates"] != current["days"]["dates"]:
        raise ValueError("Both records must cover the same dates.")
    a, b = candidate["days"]["value"][j - 1:], current["days"]["value"][j - 1:]
    diffs = [a[i] / a[i - 1] - b[i] / b[i - 1] for i in range(1, len(a))]
    sd = stdev(diffs)
    if sd == 0:
        return 0.0 if fmean(diffs) > 0 else 1.0
    return 1 - NormalDist().cdf(fmean(diffs) / (sd / sqrt(len(diffs))))


def keep(candidate: dict, current: dict, adds_rule: bool, tried: int) -> str:
    """The reason_code for one candidate record against the current version's record (design §2.5).
    tried counts every version tried on this strategy across all loops, this one included: the Nth try
    is kept only if luck would explain its lead less than 5%/(N(N+1)) of the time. Those bars add up to
    5% x (1/2 + 1/6 + 1/12 + ...) < 5%, so all tries together keep a pure-luck change under 5% (alpha spending)."""
    if tried < 1:
        raise ValueError("tried counts this candidate, so it is at least 1.")
    cand, cur = _scores(candidate, "value"), _scores(current, "value")
    wins = sum(c > u + MARGIN for c, u in zip(cand, cur))
    if wins < (STRETCHES if adds_rule else STRETCHES - 1):
        return "too_few_stretches"
    if min(cand) < min(cur):
        return "worse_worst"
    if luck_chance(candidate, current) > ALPHA / (tried * (tried + 1)):
        return "could_be_luck"
    return "kept"


def neighbours(x: int | float) -> list:
    """The two nudges of a changed number: x0.9 and x1.1. Integers move at least 1 each way."""
    if isinstance(x, int):
        return [min(x - 1, round(Fraction(x * 9, 10))), max(x + 1, round(Fraction(x * 11, 10)))]
    return [float(Fraction(str(x)) * Fraction(9, 10)), float(Fraction(str(x)) * Fraction(11, 10))]


def fragile(neighbour_records: list, current: dict) -> bool:
    """True when any neighbour fails to beat the current version in 3 of 4 stretches (no margin).
    Neighbours that parse_spec or problems refused are skipped by the caller, not passed here."""
    cur = _scores(current, "value")
    return any(sum(c > u for c, u in zip(_scores(r, "value"), cur)) < STRETCHES - 1
               for r in neighbour_records)
