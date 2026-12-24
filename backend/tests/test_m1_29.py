"""M1-29 (docs/design/M1-27.md part A): paper indicators, Sharpe with a risk-free rate, baselines.
Expected numbers are worked out by hand in the comments, not taken from the code."""
import datetime
import math
import random
import statistics
import time
from dataclasses import replace
from decimal import Decimal as D, localcontext
from fractions import Fraction as F

import pytest

from backtest import _sharpe, daily_risk_free, run_backtest
from backtest.baselines import PARAMS, _rules, run_baselines
from market import Bar
from strategy import indicators as ind
from strategy.signals import Columns
from strategy.spec import parse_spec
from test_m1_23_size import DAYS, WARMUP, weekday_bars

# (high, low, close) used by the ATR, ADX, Supertrend, CCI and KDJ examples.
HLC = [(10, 8, 9), (11, 9, 10), (12, 10, 12), (15, 11, 11), (11, 7, 8), (20, 19, F(39, 2)), (21, 19, 20)]
H, L, C = ([F(x[i]) for x in HLC] for i in range(3))
N = None


def near(got, want):
    """Equal None places, and within 1e-50: macd, kdj and adx run at 60 digits (see indicators.py)."""
    return len(got) == len(want) and all(
        (g is None) == (w is None) and (g is None or abs(g - w) < F(1, 10 ** 50)) for g, w in zip(got, want))


def test_macd_by_hand():
    # fast 2, slow 3, signal 2 on 1 2 3 4 8.
    # ema2 (alpha 2/3): seed (1+2)/2 = 1.5, then 2.5, 3.5, 3.5 + 2/3*4.5 = 6.5
    # ema3 (alpha 1/2): seed (1+2+3)/3 = 2, then 3, 3 + 5/2 = 5.5
    # macd = 0.5, 0.5, 1 from bar 2; signal seeds (0.5+0.5)/2 at bar 3, then 0.5 + 2/3*0.5 = 5/6
    line, sig, hist = ind.macd([1, 2, 3, 4, 8], 2, 3, 2)
    assert near(line, [N, N, F(1, 2), F(1, 2), 1])
    assert near(sig, [N, N, N, F(1, 2), F(5, 6)])
    assert near(hist, [N, N, N, 0, F(1, 6)])
    assert hist[3] == 0  # exact where the numbers are short decimals


def test_bollinger_and_zscore_by_hand():
    # period 2 on 1 3 3 7: [1,3] mean 2 sd 1; [3,3] mean 3 sd 0; [3,7] mean 5 sd 2 (population sd)
    assert ind.bollinger([1, 3, 3, 7], 2, 2) == ([N, 2, 3, 5], [N, 4, 3, 9], [N, 0, 3, 1])
    # z on 3 1 3 7: (1-2)/1, (3-2)/1, then (7-5)/2
    assert ind.zscore([3, 1, 3, 7], 2) == [N, -1, 1, 1]
    assert ind.zscore([5, 5, 5], 2) == [N, 0, 0]  # no spread: the value is the mean
    # The textbook set 2 4 4 4 5 5 7 9: mean 5, population sd 2, so 9 is z = 2.
    assert ind.zscore([2, 4, 4, 4, 5, 5, 7, 9], 8)[-1] == 2
    # [1,2,3]: variance 2/3, an irrational sd, held to 60 digits
    sd = ind.bollinger([1, 2, 3], 3, 1)[1][2] - 2
    assert abs(sd * sd - F(2, 3)) < F(1, 10 ** 50)


def test_true_range_and_atr_by_hand():
    # TR: bar1 max(2, |11-9|, |9-9|) = 2; bar2 max(2, 2, 0) = 2; bar3 max(4, |15-12|, |11-12|) = 4;
    # bar4 max(4, |11-11|, |7-11|) = 4; bar5 a gap up: max(1, |20-8|, |19-8|) = 12; bar6 max(2, 1.5, 0.5) = 2
    assert ind.true_range(H, L, C) == [N, 2, 2, 4, 4, 12, 2]
    # Wilder, period 2: seed (2+2)/2 at bar 2, then (2+4)/2 = 3, (3+4)/2 = 3.5, (3.5+12)/2 = 7.75, (7.75+2)/2
    assert ind.atr(H, L, C, 2) == [N, N, 2, 3, F(7, 2), F(31, 4), F(39, 8)]


def test_adx_by_hand():
    # +DM/-DM: bar1 up 1 down -1 -> (1,0); bar2 (1,0); bar3 up 3 -> (3,0); bar4 up -4 down 4 -> (0,4);
    # bar5 up 9 down -12 -> (9,0). Wilder 2: TR 2,3,3.5,7.75; +DM 1,2,1,5; -DM 0,0,2,1 (bars 2..5)
    # DX = 100|p-m|/(p+m): 100, 100, 100/3, 400/6. ADX seeds (100+100)/2 at bar 3, then
    # (100 + 100/3)/2 = 200/3, (200/3 + 200/3)/2 = 200/3.
    assert near(ind.adx(H[:6], L[:6], C[:6], 2), [N, N, N, 100, F(200, 3), F(200, 3)])


def test_supertrend_by_hand():
    # period 2, mult 1. ATR from test_true_range_and_atr_by_hand.
    # bar2: mid 11, bands 13/9, close 12 <= 13 -> upper 13
    # bar3: mid 13, basic 16/10; upper stays 13 (16 is higher, prev close 12 not above 13); lower rises to 10;
    #       close 11 <= 13 -> 13
    # bar4: mid 9, basic 12.5/5.5; upper falls to 12.5; lower stays 10; close 8 -> 12.5
    # bar5: mid 19.5, basic 27.25/11.75; upper stays 12.5; lower rises to 11.75; close 19.5 > 12.5 -> flips to 11.75
    # bar6: mid 20, ATR 39/8, basic 24.875/15.125; upper resets (prev close 19.5 above 12.5); lower rises to
    #       15.125; on the lower line and close 20 is not below it -> 15.125
    assert ind.supertrend(H, L, C, 2, 1) == [N, N, 13, 13, F(25, 2), F(47, 4), F(121, 8)]


def test_cci_by_hand():
    # tp = (h+l+c)/3: 9, 10, 34/3, 37/3. Bar 2: mean 91/9, deviations 10/9 1/9 11/9, mad 22/27,
    # cci = (11/9) / (0.015 * 22/27) = 100. Bar 3: mean 101/9, deviations 11/9 1/9 10/9, mad 22/27,
    # cci = (10/9) / (0.015 * 22/27) = 1000/11.
    assert ind.cci(H[:4], L[:4], C[:4], 3) == [N, N, 100, F(1000, 11)]
    assert ind.cci([2, 2, 2], [1, 1, 1], [F(3, 2)] * 3, 2) == [N, 0, 0]


def test_vwma_by_hand():
    # (10*1 + 20*3) / 4 = 17.5; (20*3 + 30*0) / 3 = 20
    assert ind.vwma([10, 20, 30], [1, 3, 0], 2) == [N, F(35, 2), 20]
    assert ind.vwma([10, 20], [0, 0], 2) == [N, N]  # no volume: no average


def test_vr_by_hand():
    # Bar 3 looks at bars 1..3: up 1 (vol 1), flat (vol 2), down (vol 3): (1 + 1) / (3 + 1) * 100 = 50.
    # Bar 4 looks at bars 2..4: flat 2, down 3, up 4: (4 + 1) / (3 + 1) * 100 = 125.
    assert ind.vr([10, 11, 11, 10, 12], [5, 1, 2, 3, 4], 3) == [N, N, N, 50, 125]
    assert ind.vr([1, 2, 3, 4], [1, 1, 1, 1], 3) == [N, N, N, N]  # only rises: no ratio


def test_kdj_by_hand():
    # n 3: bar 2 range 8..12, RSV (12-8)/4 = 100; K = (2*50 + 100)/3 = 200/3; D = (2*50 + 200/3)/3 = 500/9;
    #   J = 200 - 1000/9 = 800/9.
    # bar 3 range 9..15, RSV (11-9)/6 = 100/3; K = (400/3 + 100/3)/3 = 500/9; D = (1000/9 + 500/9)/3 = 500/9;
    #   J = 500/9.
    k, d, j = ind.kdj(H[:4], L[:4], C[:4], 3, 3, 3)
    assert near(k, [N, N, F(200, 3), F(500, 9)]) and near(d, [N, N, F(500, 9), F(500, 9)])
    assert near(j, [N, N, F(800, 9), F(500, 9)])
    assert ind.kdj([5, 5], [5, 5], [5, 5], 2)[0] == [N, 50]  # no range: RSV 50, K stays 50


def _hlcv(rng, n):
    c = [F(rng.randint(50, 150)) for _ in range(n)]
    h = [x + rng.randint(0, 5) for x in c]
    return h, [x - rng.randint(0, 5) for x in c], c, [rng.randint(0, 1000) for _ in range(n)]


INDICATORS = {
    "macd": lambda h, l, c, v: ind.macd(c, 3, 6, 4),
    "bollinger": lambda h, l, c, v: ind.bollinger(c, 5),
    "zscore": lambda h, l, c, v: ind.zscore(c, 5),
    "true_range": lambda h, l, c, v: ind.true_range(h, l, c),
    "atr": lambda h, l, c, v: ind.atr(h, l, c, 4),
    "adx": lambda h, l, c, v: ind.adx(h, l, c, 4),
    "supertrend": lambda h, l, c, v: ind.supertrend(h, l, c, 4, 2),
    "cci": lambda h, l, c, v: ind.cci(h, l, c, 5),
    "vwma": lambda h, l, c, v: ind.vwma(c, v, 5),
    "vr": lambda h, l, c, v: ind.vr(c, v, 5),
    "kdj": lambda h, l, c, v: ind.kdj(h, l, c, 5, 3, 3),
}


@pytest.mark.parametrize("name", INDICATORS)
def test_indicator_never_looks_ahead(name):
    # Changing every bar after `cut` leaves every value up to `cut` the same, and so does dropping them.
    f = INDICATORS[name]
    rng = random.Random(name)
    h, l, c, v = _hlcv(rng, 60)
    full = f(h, l, c, v)
    full = full if isinstance(full, tuple) else (full,)
    for cut in (0, 9, 30, 58):
        h2, l2, c2, v2 = _hlcv(rng, 60)
        changed = f(*(a[:cut + 1] + b[cut + 1:] for a, b in ((h, h2), (l, l2), (c, c2), (v, v2))))
        short = f(h[:cut + 1], l[:cut + 1], c[:cut + 1], v[:cut + 1])
        for i, s in enumerate(changed if isinstance(changed, tuple) else (changed,)):
            assert s[:cut + 1] == full[i][:cut + 1]
        for i, s in enumerate(short if isinstance(short, tuple) else (short,)):
            assert s == full[i][:cut + 1]
    assert any(x is not None for x in full[0])  # not vacuous


# ---- Sharpe with a risk-free rate ----

def test_sharpe_minus_risk_free_by_hand():
    # 100 -> 110 -> 99: returns 0.1 and -0.1. rf 0.01 a day: excess 0.09, -0.11, mean -0.01,
    # sample sd sqrt(0.02) = 0.1414..., Sharpe -0.01 / 0.141421 * sqrt(252) = -1.1225 -> -1.12
    assert _sharpe(F(100), [F(110), F(99)], [D("0.01"), D("0.01")])[0] == D("-1.12")
    assert _sharpe(F(100), [F(110), F(99)])[0] == D("0.00")  # mean 0 without rf
    assert _sharpe(F(100), [F(110), F(99)], [D(0), D(0)]) == _sharpe(F(100), [F(110), F(99)])


def test_daily_risk_free_rate():
    d = datetime.date
    rates = {d(2024, 1, 2): D("5.25"), d(2024, 1, 5): D("0")}
    days = [d(2024, 1, 3), d(2024, 1, 5), d(2024, 1, 8), d(2024, 1, 12)]
    out = daily_risk_free(days, rates)
    # 1/3 and 1/5 use 1/2's 5.25% (the rate dated on 1/5 is not known before 1/5); 1/8 and 1/12 use 0%.
    with localcontext(prec=60):
        assert abs((1 + out[0]) ** 252 - D("1.0525")) < D("1e-50") and out[0] == out[1]
    assert out[2:] == [0, 0]
    with pytest.raises(ValueError):
        daily_risk_free([d(2024, 1, 13)], rates)  # 8 days since the last rate: a gap, not carried
    with pytest.raises(ValueError):
        daily_risk_free([d(2024, 1, 2)], rates)  # nothing known before the first day


# ---- baselines ----

MON = datetime.date(2024, 1, 1)


def _day(i):
    return MON + datetime.timedelta(days=i)


def _series(oc, skip=()):
    out = []
    for i, (o, c) in enumerate(oc):
        if i not in skip:
            o, c = D(str(o)), D(str(c))
            out.append(Bar(_day(i), o, max(o, c), min(o, c), c, 1000))
    return out


NEVER = parse_spec({"version": 1, "name": "t", "universe": ["AAA", "BBB"], "schedule": "daily_after_close",
                    "entry": {"all": [{"left": {"field": "close"}, "op": ">", "right": {"value": 1000}}]},
                    "exit": {"any": [{"rule": "max_holding_days", "value": 2}]},
                    "sizing": {"type": "percent_of_equity", "value": 10}, "max_positions": 2})
AAA = [(10, 10), (10, 11), (11, 12), (12, 12)]
BBB = [(20, 20), (20, 20), (20, 22), (22, 24)]
SPY = [(100, 100)] * 4


def test_buy_and_hold_by_hand():
    r = run_backtest(NEVER, {"AAA": _series(AAA), "BBB": _series(BBB)}, _series(SPY), _day(0), _day(3), baselines=True)
    row = r.baselines[0]
    # Decided after d0's close with value 100000: 50000 a ticker, filled at d1's open in universe order.
    #   AAA 10 * 1.0005 = 10.005: floor(50000 / 10.005) = 4997 shares, cost 49994.985, cash 50005.015
    #   BBB 20.01: floor(50000 / 20.01) = 2498 shares, cost 49984.98, cash 20.035
    # Values: d0 100000; d1 20.035 + 4997*11 + 2498*20 = 104947.035; d2 + 4997*12 + 2498*22 = 114940.035;
    #   d3 + 4997*12 + 2498*24 = 119936.035 (half-even to .04). Never fell. Nothing sold.
    assert (row.name, row.start_value, row.end_value, row.return_pct, row.cagr_pct, row.max_drawdown_pct,
            row.trades) == ("Buy and hold", D("100000.00"), D("119936.04"), D("19.94"), None, D("0.00"), 0)
    v = [100000, 100000, 104947.035, 114940.035, 119936.035]
    ret = [b / a - 1 for a, b in zip(v, v[1:])]
    assert float(row.sharpe) == round(statistics.mean(ret) / statistics.stdev(ret) * math.sqrt(252), 2)
    # 4 days is too short for any rule's indicators: nothing trades, the money sits still.
    assert [(x.name, x.return_pct, x.trades, x.sharpe) for x in r.baselines[1:]] == \
        [(n, D("0.00"), 0, None) for n in list(PARAMS)[1:]]
    assert all(x.params for x in r.baselines)
    assert r.warnings == ("too_few_trades",)


def test_baselines_are_optional_and_change_nothing_else():
    bars = {"AAA": _series(AAA), "BBB": _series(BBB)}
    plain = run_backtest(NEVER, bars, _series(SPY), _day(0), _day(3))
    assert plain.baselines is None
    assert replace(run_backtest(NEVER, bars, _series(SPY), _day(0), _day(3), baselines=True), baselines=None) == plain


def test_buy_and_hold_without_a_first_day_price_is_left_out():
    r = run_backtest(NEVER, {"AAA": _series(AAA), "BBB": _series(BBB, skip=(0,))}, _series(SPY), _day(0), _day(3),
                     baselines=True)
    assert [x.name for x in r.baselines] == list(PARAMS)[1:]
    assert "baseline_left_out" in r.warnings


def _random_bars(rng, n, skip=()):
    out, p = [], 100.0
    for i in range(n):
        p = max(1.0, p * (1 + rng.gauss(0, 0.03)))
        o, c = D(str(round(p * rng.uniform(0.98, 1.02), 2))), D(str(round(p, 2)))
        if i not in skip:
            out.append(Bar(_day(i), o, max(o, c) + 1, min(o, c) - D("0.5"), c, rng.randint(1, 10 ** 6)))
    return out


@pytest.mark.parametrize("name", PARAMS)
def test_baseline_rules_never_look_ahead(name):
    rng = random.Random(name)
    bars = _random_bars(rng, 700)
    full = _rules(name, Columns(bars))
    for cut in (50, 220, 500, 698):
        changed = _rules(name, Columns(bars[:cut + 1] + _random_bars(rng, 700)[cut + 1:]))
        assert changed[0][:cut + 1] == full[0][:cut + 1] and changed[1][:cut + 1] == full[1][:cut + 1]
    assert any(full[0]) and (name == "Buy and hold" or any(full[1]))  # not vacuous


def test_baselines_trade_and_are_deterministic():
    rng = random.Random(29)
    bars = {t: _random_bars(rng, 700, skip=(300, 301) if t == "BBB" else ()) for t in ("AAA", "BBB")}
    spy = _random_bars(rng, 700)
    a = run_baselines(["AAA", "BBB"], bars, spy, _day(250), _day(699))
    b = run_baselines(["AAA", "BBB"], bars, spy, _day(250), _day(699))
    assert a == b
    rows = {x.name: x for x in a[0]}
    assert all(rows[n].trades > 0 for n in ("MACD", "KDJ & RSI", "ZMR")), rows
    # A run's baselines are the same rows run_backtest gives, from the same dates and money.
    assert run_backtest(NEVER, bars, spy, _day(250), _day(699), baselines=True).baselines == a[0]


def test_25_tickers_ten_years_with_baselines_time():
    rng = random.Random(25)
    universe = [f"T{i}" for i in range(25)]
    bars = {t: weekday_bars(rng, WARMUP + DAYS) for t in universe}
    spy = weekday_bars(rng, WARMUP + DAYS)
    t0 = time.perf_counter()
    rows, _ = run_baselines(universe, bars, spy, spy[WARMUP].date, spy[-1].date)
    elapsed = time.perf_counter() - t0
    print(f"\n25 tickers, 10 years, 5 baselines alone: {elapsed:.2f}s")
    assert len(rows) == 5
