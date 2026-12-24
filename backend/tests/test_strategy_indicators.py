"""Each indicator against small examples worked out by hand (working in the comments)."""
from decimal import Decimal
from fractions import Fraction as F

import pytest

from strategy.indicators import ema, highest, lowest, rsi, sma


def test_sma_by_hand():
    # period 3 over [1, 2, 3, 4, 5]: idx2 (1+2+3)/3 = 2, idx3 (2+3+4)/3 = 3, idx4 (3+4+5)/3 = 4
    assert sma([1, 2, 3, 4, 5], 3) == [None, None, 2, 3, 4]
    # period 2 over [1, 2, 4]: (1+2)/2 = 3/2, (2+4)/2 = 3
    assert sma([1, 2, 4], 2) == [None, F(3, 2), 3]


def test_sma_is_exact_on_decimals():
    # (0.1 + 0.2) / 2 = 0.15 = 3/20 exactly, no float rounding
    assert sma([Decimal("0.1"), Decimal("0.2")], 2) == [None, F(3, 20)]


def test_ema_by_hand():
    # period 3, alpha = 2/(3+1) = 1/2, xs = [2, 4, 6, 8, 4]
    # idx2 seed = sma(2, 4, 6) = 4
    # idx3 = 4 + 1/2 * (8 - 4) = 6
    # idx4 = 6 + 1/2 * (4 - 6) = 5
    assert ema([2, 4, 6, 8, 4], 3) == [None, None, 4, 6, 5]
    # period 2, alpha = 2/3, xs = [3, 5, 2]: seed idx1 = 4, idx2 = 4 + 2/3 * (2 - 4) = 8/3
    assert ema([3, 5, 2], 2) == [None, 4, F(8, 3)]


def test_rsi_by_hand_wilder():
    # period 2, xs = [10, 12, 11, 13, 13, 12], changes +2, -1, +2, 0, -1
    # idx2 seed: gain = (2 + 0)/2 = 1, loss = (0 + 1)/2 = 1/2, RS = 2, RSI = 100 - 100/3 = 200/3
    # idx3 (+2): gain = (1*1 + 2)/2 = 3/2, loss = (1/2*1 + 0)/2 = 1/4, RS = 6, RSI = 100 - 100/7 = 600/7
    # idx4 (0):  gain = 3/4, loss = 1/8, RS = 6, RSI = 600/7
    # idx5 (-1): gain = 3/8, loss = (1/8 + 1)/2 = 9/16, RS = 2/3, RSI = 100 - 100/(5/3) = 40
    assert rsi([10, 12, 11, 13, 13, 12], 2) == [None, None, F(200, 3), F(600, 7), F(600, 7), 40]


def test_rsi_edges():
    assert rsi([1, 2, 3, 4], 2) == [None, None, 100, 100]  # never falls: loss 0
    assert rsi([5, 5, 5, 5], 2) == [None, None, 50, 50]  # never moves
    assert rsi([4, 3, 2, 1], 2) == [None, None, 0, 0]  # never rises: RS = 0
    assert rsi([1, 2], 2) == [None, None]  # needs `period` changes, so period + 1 prices


def test_highest_lowest_by_hand():
    # period 2 over [5, 3, 4, 6, 2]: windows (5,3) (3,4) (4,6) (6,2)
    assert highest([5, 3, 4, 6, 2], 2) == [None, 5, 4, 6, 6]
    assert lowest([5, 3, 4, 6, 2], 2) == [None, 3, 3, 4, 2]


def test_too_little_history_is_none():
    for f in (sma, ema, highest, lowest, rsi):
        assert f([1, 2], 5) == [None, None]
        assert f([], 3) == []


def test_ten_years_is_fast_enough():
    # Exact fractions grow in ema/rsi; check 10 years of bars stays well inside section 6's 10 s budget.
    import time
    xs = [Decimal(100 + (i * 37) % 23) / 7 for i in range(2520)]
    t0 = time.perf_counter()
    for f in (sma, ema, rsi, highest, lowest):
        for p in (2, 14, 250):
            f(xs, p)
    assert time.perf_counter() - t0 < 3


@pytest.mark.parametrize("period", [0, -1, True, 2.0])
def test_bad_period(period):
    with pytest.raises(ValueError):
        sma([1, 2, 3], period)
