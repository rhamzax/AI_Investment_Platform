"""M1-26: the opening comparison table (Strategy, SPY, benchmarks) and the faster exact rsi.
Every expected number is worked out by hand in the comments."""
import random
from dataclasses import replace
from datetime import date
from decimal import Decimal as D
from fractions import Fraction

from backtest import run_backtest
from strategy.indicators import rsi
from test_backtest_by_hand import F, V, bars, cmp, days, flat_spy, run, spec

# 2020-01-02 to 2024-01-02 is 366 + 365 + 365 + 365 = 1461 calendar days, so CAGR = ratio ^ (1/4) - 1.
DS = [date(2020, 1, 2), date(2021, 6, 1), date(2022, 6, 1), date(2024, 1, 2)]
NEVER = spec(["AAA"], [cmp(F("close"), "<", V(0))], [{"rule": "stop_loss_pct", "value": 10.0}], 100, 1)
AAA = bars(DS, [50] * 4, [50] * 4)
# SPY: buy at 100 x 1.0005 = 100.05; floor(100000 / 100.05) = 999 shares (99,949.95), cash 50.05.
# Values: 50.05 + 999 x [100, 90, 110, 121] = 99,950.05, 89,960.05, 109,940.05, 120,929.05.
SPY = bars(DS, [100, 90, 110, 121], [100, 90, 110, 121])
# QQQ: buy at 99.95 x 1.0005 = 99.999975; 1000 shares (99,999.975), cash 0.025. No bar on DS[2]: keeps 80.
# Values: 0.025 + 1000 x [100, 80, 80, 200] = 100,000.025, 80,000.025, 80,000.025, 200,000.025.
QQQ = bars(DS, [99.95, 80, None, 200], [100, 80, None, 200])


def test_comparison_by_hand():
    r = run_backtest(NEVER, {"AAA": AAA}, SPY, DS[0], DS[-1], benchmarks={"QQQ": QQQ})
    rows = {c.name: c for c in r.comparison}
    assert [c.name for c in r.comparison] == ["Strategy", "SPY", "QQQ"]
    assert all(c.start_value == D("100000.00") for c in r.comparison)
    # Strategy never trades: 100,000 throughout. 1^(1/4) - 1 = 0.
    s = rows["Strategy"]
    assert (s.end_value, s.return_pct, s.cagr_pct, s.max_drawdown_pct) == (D("100000.00"), 0, 0, 0)
    # SPY: 120,929.05 / 100,000 = 1.2092905 -> 20.93%. ln = 0.1900339, /4 = 0.0475085, exp = 1.0486551 -> 4.87%.
    # Biggest fall: from the 100,000 start to 89,960.05 = 10.03995% -> 10.04.
    y = rows["SPY"]
    assert (y.end_value, y.return_pct, y.cagr_pct, y.max_drawdown_pct) == (D("120929.05"), D("20.93"), D("4.87"), D("10.04"))
    # QQQ: 200,000.025 rounds half to even to 200,000.02; return 100.000025% -> 100.00.
    # CAGR 2.00000025 ^ (1/4) = 1.1892071 -> 18.92. Fall from the 100,000.025 peak to 80,000.025:
    # 20,000 / 100,000.025 = 19.999995% -> 20.00.
    q = rows["QQQ"]
    assert (q.end_value, q.return_pct, q.cagr_pct, q.max_drawdown_pct) == (D("200000.02"), D("100.00"), D("18.92"), D("20.00"))
    # Every curve point carries QQQ after SPY; the missing day shows the last known close, never a guess.
    assert r.curve == ((DS[0], D("100000.00"), D("99950.05"), D("100000.02")),
                       (DS[1], D("100000.00"), D("89960.05"), D("80000.02")),
                       (DS[2], D("100000.00"), D("109940.05"), D("80000.02")),
                       (DS[3], D("100000.00"), D("120929.05"), D("200000.02")))
    assert r.record["days"]["benchmarks"] == {"QQQ": [100000.02, 80000.02, 80000.02, 200000.02]}
    assert r.record["workings"]["benchmark_buys"]["QQQ"] == {
        "date": "2020-01-02", "shares": 1000, "raw_price": 99.95, "price": 100.0, "cash_left": 0.02}
    assert "benchmark_left_out" not in r.warnings


def test_benchmark_without_a_first_day_price_is_left_out():
    late = bars(DS, [None, 80, 90, 200], [None, 80, 90, 200])
    r = run_backtest(NEVER, {"AAA": AAA}, SPY, DS[0], DS[-1], benchmarks={"QQQ": QQQ, "LATE": late})
    assert [c.name for c in r.comparison] == ["Strategy", "SPY", "QQQ"]
    assert all(len(p) == 4 for p in r.curve) and set(r.record["days"]["benchmarks"]) == {"QQQ"}
    assert "benchmark_left_out" in r.warnings


def test_no_benchmarks_changes_nothing_else():
    plain = run_backtest(NEVER, {"AAA": AAA}, SPY, DS[0], DS[-1])
    withq = run_backtest(NEVER, {"AAA": AAA}, SPY, DS[0], DS[-1], benchmarks={"QQQ": QQQ})
    assert all(len(p) == 3 for p in plain.curve) and [p[:3] for p in withq.curve] == list(plain.curve)
    assert "benchmarks" not in plain.record["days"] and "benchmark_buys" not in plain.record["workings"]
    assert withq.comparison[:2] == plain.comparison
    same = replace(withq, curve=plain.curve, record=plain.record, comparison=plain.comparison)
    assert same == plain


def test_cagr_is_none_under_a_year():
    ds = days(6)  # 2024-01-01 to 2024-01-08
    r = run(NEVER, {"AAA": bars(ds, [50] * 6, [50] * 6)}, flat_spy(ds), ds)
    assert [c.cagr_pct for c in r.comparison] == [None, None]


def _rsi_textbook(xs, p):
    """Wilder rsi in plain Fractions, written from the indicators.py docstring."""
    ch = [xs[i] - xs[i - 1] for i in range(1, len(xs))]
    gain = sum(max(c, 0) for c in ch[:p]) / Fraction(p)
    loss = sum(max(-c, 0) for c in ch[:p]) / Fraction(p)
    out = [None] * p
    for i in range(p, len(xs)):
        if i > p:
            gain = (gain * (p - 1) + max(ch[i - 1], 0)) / p
            loss = (loss * (p - 1) + max(-ch[i - 1], 0)) / p
        out.append((Fraction(50) if gain == 0 else Fraction(100)) if loss == 0 else 100 - 100 / (1 + gain / loss))
    return out


def test_rsi_matches_textbook_exactly():
    rng = random.Random(7)
    for p in (2, 3, 14):
        xs = [Fraction(rng.randint(9000, 11000), rng.choice((1, 4, 100))) for _ in range(300)]
        assert rsi(xs, p) == _rsi_textbook(xs, p)
        flat = [Fraction(10)] * 30  # never moves: 50; only rises: 100
        assert rsi(flat, p)[p:] == [50] * (30 - p)
        assert rsi([Fraction(i) for i in range(1, 31)], p)[p:] == [100] * (30 - p)
