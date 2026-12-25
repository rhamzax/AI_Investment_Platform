"""CW-1: the faster stretch score gives exactly the old Fraction result, to the last digit."""
import random
from fractions import Fraction

import pytest

from backtest.stretches import _score


def _old_score(values):
    """The pre-CW-1 _score, verbatim: every value parsed as a Fraction."""
    vs = [Fraction(str(v)) for v in values]
    peak, dd = vs[0], Fraction(0)
    for v in vs:
        peak = max(peak, v)
        dd = max(dd, (peak - v) / peak)
    return (vs[-1] / vs[0] - 1 - dd) * 100


def test_fast_score_equals_old_exactly():
    rng = random.Random(1)
    cases = [[100], [100, 100, 100], [100, 120, 90], [81, 72.9, 89.1], [5, 4, 5, 4], [3, 1, 2, 0.5, 9]]
    for _ in range(2000):
        vals = [100000.0]
        for _ in range(rng.randint(1, 40)):
            vals.append(round(vals[-1] * (1 + rng.gauss(0, 0.03)), rng.choice([0, 2, 6])))
        cases.append(vals)
    for vs in cases:
        new, old = _score(vs), _old_score(vs)
        assert type(new) is Fraction and new == old, vs


def test_fast_score_refuses_a_start_at_or_below_zero():
    with pytest.raises(ValueError):
        _score([0, 1])
