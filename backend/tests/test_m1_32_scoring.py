"""M1-32 (I1): A/B/C parts, stretch scores, the keep rule, neighbours, and the bar that rises with tries.
Every expected number is worked out by hand in the comments."""
import random
from datetime import date, timedelta
from fractions import Fraction

import pytest

from backtest.explain import details
from backtest.stretches import fragile, keep, luck_chance, neighbours, parts, stretch_scores
from backtest import run_backtest
from test_backtest_by_hand import bars
from test_m1_26 import AAA, DS, NEVER, QQQ, SPY


def rec(values, split=4):
    """A record shaped like run_backtest's: only the keys stretches.py reads."""
    dates = [(date(2024, 1, 1) + timedelta(i)).isoformat() for i in range(len(values))]
    return {"days": {"dates": dates, "split_date": dates[split], "value": values, "spy": values}}


def test_parts_by_hand():
    # 20 days: k = 20 - 20*30//100 = 14, so C = days[14:] (6). j = 14 - 14*30//100 = 14 - 4 = 10: A 10, B 4.
    a, b, c = parts(list(range(20)))
    assert (a, b, c) == (list(range(10)), list(range(10, 14)), list(range(14, 20)))
    # 10 days: k = 7, j = 7 - 2 = 5, B has 2 < 4 days.
    with pytest.raises(ValueError):
        parts(list(range(10)))


def test_parts_match_run_backtests_own_split():
    # run_backtest over A+B must put its split exactly on B's first day.
    ds = [date(2020, 1, 1) + timedelta(i) for i in range(20)]
    flat = [50] * 20
    a, b, _ = parts(ds)
    r = run_backtest(NEVER, {"AAA": bars(ds, flat, flat)}, bars(ds, flat, flat), a[0], b[-1])
    assert r.record["days"]["split_date"] == b[0].isoformat()


def test_stretch_scores_by_hand():
    # Split at index 4 of 12: B = 8 days, 4 stretches of 2. Each is measured from the close before it.
    v = [100, 100, 100, 100, 120, 90, 99, 108, 108, 81, 72.9, 89.1]
    s = stretch_scores(rec(v))
    # 1: 100 -> 120 -> 90: return -10%, fall 120 -> 90 = 25%: -35.
    # 2: 90 -> 99 -> 108: +20%, no fall: 20.
    # 3: 108 -> 108 -> 81: -25%, fall 25%: -50.
    # 4: 81 -> 72.9 -> 89.1: 89.1/81 = 1.1 so +10%, fall 72.9/81 = 0.9 so 10%: 0.
    assert s["strategy"] == [-35, 20, -50, 0]
    assert s["dates"][0] == ["2024-01-05", "2024-01-06"] and s["dates"][3] == ["2024-01-11", "2024-01-12"]


# One-day stretches (split 4 of 8). Current: +1% a day from 100, scores [1, 1, 1, 1] (no falls).
CUR = rec([100, 100, 100, 100, 101, 102.01, 103.0301, 104.060401])
# Candidate: +3%, +3%, +1.2%, +3%: scores [3, 3, 1.2, 3]. Wins (> 1 + 0.5) on 3 of 4; worst 1.2 >= 1.
# Daily leads 2%, 2%, 0.2%, 2%: mean 1.55%, sd 0.9%, z = 1.55 / (0.9/2) = 3.44, luck chance about 0.0003.
CAND = rec([100, 100, 100, 100, 103, 106.09, 107.36308, 110.5839724])


def test_keep_rule_by_hand():
    assert luck_chance(CAND, CUR) == pytest.approx(0.000286, abs=0.00002)
    assert keep(CAND, CUR, adds_rule=False, tried=1) == "kept"
    # Adding a rule needs 4 of 4.
    assert keep(CAND, CUR, adds_rule=True, tried=1) == "too_few_stretches"
    # Try 100 needs luck under 5%/(100 x 101) = 0.0000050: 0.0003 is not.
    assert keep(CAND, CUR, adds_rule=False, tried=100) == "could_be_luck"
    with pytest.raises(ValueError):
        keep(CAND, CUR, adds_rule=False, tried=0)


def test_margin_and_worst_stretch():
    # Exactly +0.5% a day against flat: 0.5 is not more than 0 + 0.5, so no stretch is won.
    flat = rec([100] * 8)
    half = rec([100, 100, 100, 100, 100.5, 101.0025, 101.5075125, 102.0150500625])
    assert stretch_scores(half)["strategy"] == [Fraction(1, 2)] * 4
    assert keep(half, flat, adds_rule=False, tried=1) == "too_few_stretches"
    # +3% three days then -1%: scores [3, 3, 3, -2] (a -1% day is also a 1% fall). Current [1, 1, 1, 1].
    # Wins 3, but worst -2 < 1.
    bad = rec([100, 100, 100, 100, 103, 106.09, 109.2727, 108.18])
    assert keep(bad, CUR, adds_rule=False, tried=1) == "worse_worst"


def test_neighbours_by_hand():
    assert neighbours(20) == [18, 22]
    assert neighbours(30) == [27, 33]
    assert neighbours(5) == [4, 6]  # 4.5 and 5.5 round to even, then at least 1 each way
    assert neighbours(1) == [0, 2]
    assert neighbours(0.5) == [0.45, 0.55]


def test_fragile_fixture_rejected():
    # Against CUR [1, 1, 1, 1]: wins 3 of 4 -> fine; wins only 2 -> fragile.
    three = rec([100, 100, 100, 100, 102, 104.04, 104.04, 106.1208])   # [2, 2, 0, 2]
    two = rec([100, 100, 100, 100, 102, 104.04, 104.04, 104.04])       # [2, 2, 0, 0]
    assert not fragile([three], CUR)
    assert fragile([three, two], CUR)
    assert not fragile([], CUR)


def _walk(rng, n, rets=None):
    """A zero-edge daily value curve: either fresh random returns or a copy with ~30% of days re-drawn
    (one changed rule on a random-price stock changes some days, not all)."""
    out = [rng.gauss(0, 0.01) if rets is None or rng.random() < 0.3 else r for r in (rets or [None] * n)]
    vals = [100000.0]
    for r in out:
        vals.append(round(vals[-1] * (1 + r), 2))
    return out, vals


def _improve(seed, rising, tries=200, n=120):
    """One improvement loop on pure noise. True when anything at all was kept."""
    rng = random.Random(seed)
    rets, vals = _walk(rng, n)
    cur, any_kept = rec(vals, split=1), False
    for t in range(1, tries + 1):
        c_rets, c_vals = _walk(rng, n, rets)
        cand = rec(c_vals, split=1)
        if keep(cand, cur, adds_rule=False, tried=t if rising else 1) == "kept":
            any_kept, cur, rets = True, cand, c_rets
    return any_kept


def test_rising_bar_on_pure_noise():
    seeds = range(100)
    fixed = sum(_improve(s, rising=False) for s in seeds) / len(seeds)
    rising = sum(_improve(s, rising=True) for s in seeds) / len(seeds)
    print(f"\nfalse improvement over 200 tries, 100 seeds: fixed bar {fixed:.0%}, rising bar {rising:.0%}")
    assert rising <= 0.10 < fixed
    assert _improve(7, rising=True) == _improve(7, rising=True)  # same inputs, same answer


def test_details_sends_qqq_only_when_the_run_had_it():
    withq = run_backtest(NEVER, {"AAA": AAA}, SPY, DS[0], DS[-1], benchmarks={"QQQ": QQQ})
    plain = run_backtest(NEVER, {"AAA": AAA}, SPY, DS[0], DS[-1])
    d = details(withq.record, NEVER)
    assert d["qqq"] == [100000.02, 80000.02, 80000.02, 200000.02] and len(d["qqq"]) == len(d["dates"])
    assert "qqq" not in details(plain.record, NEVER)
    old = {**plain.record, "days": {k: v for k, v in withq.record["days"].items() if k != "benchmarks"}}
    assert "qqq" not in details(old, NEVER)  # a saved record from before benchmarks
