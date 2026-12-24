"""Backtester tests. Expected numbers are worked out by hand in the comments, not taken from the code."""
import datetime
import random
import time
from decimal import Decimal as D
from fractions import Fraction

import pytest

import backtest
from backtest import run_backtest
from backtest.engine import Account, Order, Position, fill_orders, mark
from market import Bar
from strategy import indicators
from strategy.spec import parse_spec

MON = datetime.date(2024, 1, 1)  # a Monday


def day(i, d0=MON):
    return d0 + datetime.timedelta(days=i)


def bar(d, o, c):
    o, c = D(str(o)), D(str(c))
    return Bar(d, o, max(o, c), min(o, c), c, 1000)


def series(oc, d0=MON, skip=()):
    return [bar(day(i, d0), o, c) for i, (o, c) in enumerate(oc) if i not in skip]


def flat_spy(n, d0=MON):
    return series([(100, 100)] * n, d0)


def make_spec(universe, entry, exit, sizing=100, max_positions=1, rank_by=None):
    d = {"version": 1, "name": "t", "universe": list(universe), "schedule": "daily_after_close",
         "entry": {"all": entry}, "exit": {"any": exit},
         "sizing": {"type": "percent_of_equity", "value": sizing}, "max_positions": max_positions}
    if rank_by:
        d["rank_by"] = rank_by
    return parse_spec(d)


CLOSE_ABOVE_10 = [{"left": {"field": "close"}, "op": ">", "right": {"value": 10}}]
HOLD_2 = [{"rule": "max_holding_days", "value": 2}]


def test_one_ticker_by_hand():
    # AAA (open, close) by day. Entry: close > 10. Exit: held 2 bars. 100% sizing.
    aaa = series([(10, 10), (10, 11), (12, 12), (12, 13), (13, 14), (15, 15), (16, 16), (16, 17), (17, 18), (19, 19)])
    r = run_backtest(make_spec(["AAA"], CLOSE_ABOVE_10, HOLD_2), {"AAA": aaa}, flat_spy(10), day(0), day(9))
    # d1 close 11 > 10 -> buy decided d1, filled d2 (never d1) at 12 * 1.0005 = 12.006.
    #   shares floor(100000 / 12.006) = 8329, cost 99997.974, cash 2.026.
    # held 0,1,2 on d2,d3,d4 -> sell decided d4, filled d5 at 15 * 0.9995 = 14.9925.
    #   proceeds 124872.5325, cash 124874.5585, profit 8329 * 2.9865 = 24874.5585.
    # d5 close 15 > 10 -> buy d6 at 16.008: floor(124874.5585 / 16.008) = 7800, cost 124862.4, cash 12.1585.
    # held 2 on d8 -> sell d9 at 18.9905: proceeds 148125.9, cash 148138.0585, profit 7800 * 2.9825 = 23263.5.
    # d9's buy order is never filled.
    t1, t2 = r.trades
    assert (t1.ticker, t1.buy_date, t1.shares, t1.buy_price, t1.sell_date, t1.sell_price, t1.profit, t1.condition) == \
        ("AAA", day(2), 8329, D("12.0060"), day(5), D("14.9925"), D("24874.56"), "max_holding_days 2")
    assert (t2.buy_date, t2.shares, t2.buy_price, t2.sell_date, t2.sell_price, t2.profit) == \
        (day(6), 7800, D("16.0080"), day(9), D("18.9905"), D("23263.50"))

    # 10 days: last 10 * 30 // 100 = 3 held out, so the split is d7.
    assert r.split_date == day(7)
    ins, out = r.in_sample, r.held_out
    assert (ins.start, ins.end, out.start, out.end) == (day(0), day(6), day(7), day(9))
    # in-sample values: 100000, 100000, 99950.026, 108279.026, 116608.026, 124874.5585, 124812.1585
    assert ins.return_pct == D("24.81")  # 124812.1585 / 100000 - 1
    assert ins.max_drawdown_pct == D("0.05")  # 100000 -> 99950.026 is 0.049974%
    assert (ins.trades, ins.win_rate_pct) == (1, D("100.00"))
    # held out starts from 124812.1585, ends at 148138.0585: +18.6888%, only rises
    assert (out.return_pct, out.max_drawdown_pct, out.trades, out.win_rate_pct) == (D("18.69"), D("0.00"), 1, D("100.00"))
    assert ins.sharpe is not None and out.sharpe is not None

    # SPY: floor(100000 / 100.05) = 999 shares, cash 50.05, worth 99950.05 every close.
    # in-sample returns: -0.0004995 then six zeros. mean a/7, sample var a^2/7,
    # so Sharpe = (a/7) / (|a|/sqrt 7) * sqrt 252 = -sqrt(36) = -6.
    assert ins.spy == backtest.SpyStats(D("-0.05"), D("0.05"), D("-6.00"))
    assert out.spy == backtest.SpyStats(D("0.00"), D("0.00"), None)  # no variation

    # Weekly curve: Sunday d6 ends the first ISO week.
    assert r.curve == ((day(0), D("100000.00"), D("99950.05")), (day(6), D("124812.16"), D("99950.05")),
                       (day(9), D("148138.06"), D("99950.05")))
    assert r.warnings == ("too_few_trades",)
    # vs SPY in points: in-sample 24.8121585 - (-0.04995) = 24.8621085; held out 18.6888 - 0;
    # whole run 48.1380585 - (-0.04995) = 48.1880085.
    assert (ins.vs_spy_points, out.vs_spy_points, r.vs_spy_points) == (D("24.86"), D("18.69"), D("48.19"))


def test_vs_spy_is_taken_before_rounding():
    # +0.004% vs -0.004%: rounding each first gives 0.00 - 0.00 = 0.00; the true gap 0.008 rounds to 0.01.
    assert backtest._vs_spy(Fraction(100), [Fraction("100.004")], Fraction(100), [Fraction("99.996")]) == D("0.01")


def test_reason_prints_the_spec_number_exactly():
    spec = make_spec(["AAA"], CLOSE_ABOVE_10,
                     [{"left": {"field": "close"}, "op": ">", "right": {"value": 1234.5678}},
                      {"rule": "stop_loss_pct", "value": 8.5}, {"rule": "max_holding_days", "value": 20}])
    assert [backtest._describe(c) for c in spec.exit.conditions] == \
        ["close > 1234.5678", "stop_loss_pct 8.5", "max_holding_days 20"]
    assert backtest._describe(spec.entry.conditions[0]) == "close > 10"


def test_missing_bar_waits_and_values_at_last_close():
    d0 = datetime.date(2024, 1, 2)  # Tuesday, so d5 is a Sunday and lands on the curve
    aaa = series([(10, 10), (10, 11), (0, 0), (20, 20), (20, 20), (0, 0), (21, 21), (22, 22), (22, 22)], d0, skip=(2, 5))
    r = run_backtest(make_spec(["AAA"], CLOSE_ABOVE_10, HOLD_2), {"AAA": aaa}, flat_spy(9, d0), d0, day(8, d0))
    # buy decided d1; no AAA bar on d2, so it fills d3 at 20.01: 4997 shares, cash 10.03.
    # held counts bars: d3=0, d4=1, d6=2 -> sell d7 at 21.989, profit 4997 * 1.979 = 9889.063.
    # d7 buys again, filled d8 at 22.011: cash 109889.063 -> 4992 shares, cash 10.151, still open.
    (t,) = r.trades
    assert (t.buy_date, t.shares, t.buy_price, t.sell_date, t.sell_price, t.profit) == \
        (day(3, d0), 4997, D("20.0100"), day(7, d0), D("21.9890"), D("9889.06"))
    # d5 has no AAA bar: valued at d4's close, 10.03 + 4997 * 20 = 99950.03. d8: 10.151 + 4992 * 22.
    assert r.curve[1] == (day(5, d0), D("99950.03"), D("99950.05"))
    assert r.curve[2][1] == D("109834.15")
    assert r.warnings == ("too_few_trades", "open_positions")


def test_tickers_compete_by_rank():
    # A, B, C flat at 10, 20, 30. Entry sma(2) > 0 (true from d1). Rank sma(2) highest first.
    # 10% each, at most 2 positions.
    spec = make_spec(["A", "B", "C"], [{"left": {"indicator": "sma", "period": 2}, "op": ">", "right": {"value": 0}}],
                     HOLD_2, sizing=10, max_positions=2,
                     rank_by={"indicator": "sma", "period": 2, "order": "highest_first"})
    bars = {t: series([(p, p)] * 9) for t, p in (("A", 10), ("B", 20), ("C", 30))}
    r = run_backtest(spec, bars, flat_spy(9), day(0), day(8))
    # d1: C, B beat A. d2: C floor(10000/30.015) = 333, B floor(10000/20.01) = 499. cash 80020.015.
    # d4: both exit; room for 2, but only A is not held: d5 A at 10.005, target 10% of 99990.015 -> 999.
    # d5: room 1, C beats B -> d6 C floor(9997.5035 / 30.015) = 333. d7: A exits, room 1 -> B buys d8. C's d8 exit never fills.
    got = [(t.ticker, t.buy_date, t.shares, t.buy_price, t.sell_date, t.sell_price, t.profit) for t in r.trades]
    assert got == [("C", day(2), 333, D("30.0150"), day(5), D("29.9850"), D("-9.99")),
                   ("B", day(2), 499, D("20.0100"), day(5), D("19.9900"), D("-9.98")),
                   ("A", day(5), 999, D("10.0050"), day(8), D("9.9950"), D("-9.99"))]
    # 9 days -> 2 held out, split d7. Trades count in the period of the sell.
    assert (r.in_sample.trades, r.in_sample.win_rate_pct, r.held_out.trades, r.held_out.win_rate_pct) == \
        (2, D("0.00"), 1, D("0.00"))
    # d5 cash: 80020.015 + 333*29.985 (9985.005) + 499*19.99 (9975.01) - 999*10.005 (9994.995) = 89985.035
    # d6 cash 89985.035 - 9994.995 = 79990.04, + A 9990 + C 9990 = 99970.04.
    # d8 cash 79990.04 + 999*9.995 - 499*20.01 = 79990.055, + C 9990 + B 9980 = 99960.055 -> half to even .06
    assert [c[1] for c in r.curve] == [D("100000.00"), D("99970.04"), D("99960.06")]
    assert backtest._round(Fraction("0.045"), 2) == D("0.04") and backtest._round(Fraction("-0.015"), 2) == D("-0.02")
    assert r.warnings == ("too_few_trades", "open_positions")


def test_split_and_days_come_from_spy():
    spec = make_spec(["AAA"], CLOSE_ABOVE_10, HOLD_2)
    aaa = series([(10, 10)] * 30)
    # SPY dates d5..d24 only -> 20 days, 6 held out, split = 15th day = d19. AAA's earlier bars only warm up.
    r = run_backtest(spec, {"AAA": aaa}, flat_spy(30)[5:25], day(0), day(29))
    assert (r.in_sample.start, r.in_sample.end, r.split_date, r.held_out.end) == (day(5), day(18), day(19), day(24))
    r4 = run_backtest(spec, {"AAA": aaa}, flat_spy(4), day(0), day(3))
    assert r4.split_date == day(3)  # 4 * 30 // 100 = 1
    with pytest.raises(ValueError):
        run_backtest(spec, {"AAA": aaa}, flat_spy(3), day(0), day(2))  # no held-out day
    with pytest.raises(ValueError):
        run_backtest(spec, {"AAA": aaa, "BBB": aaa}, flat_spy(10), day(0), day(9))
    with pytest.raises(ValueError):
        run_backtest(spec, {}, flat_spy(10), day(0), day(9))


def test_never_fills_on_the_day_it_was_decided():
    a = Account(cash=Fraction(1000), orders=[Order("AAA", "buy", day(1), target=Fraction(1000))])
    with pytest.raises(ValueError):
        fill_orders(a, day(1), {"AAA": bar(day(1), 10, 10)}, 1)
    assert fill_orders(a, day(2), {}, 1) == [] and len(a.orders) == 1  # no bar: waits
    fill_orders(a, day(3), {"AAA": bar(day(3), 10, 12)}, 1)
    assert a.positions["AAA"].shares == 99 and a.cash == 1000 - 99 * Fraction("10.005") and a.orders == []
    assert mark(a, {"AAA": bar(day(3), 10, 12)}) == a.cash + 99 * 12
    assert mark(a, {}) == a.cash + 99 * 12  # day 4, no bar: last known close


def test_buy_waits_for_a_real_slot():
    # max_positions 1, A held. Sell A and buy B decided d1. No A bar on d2: the sell waits, so
    # the buy must wait too, even though B has a bar. d3: A sells first, then B fills.
    a = Account(cash=Fraction(0), positions={"A": Position(10, day(0), Fraction(10))},
                orders=[Order("A", "sell", day(1), reason=()), Order("B", "buy", day(1), target=Fraction(100))])
    assert fill_orders(a, day(2), {"B": bar(day(2), 10, 10)}, 1) == []
    assert list(a.positions) == ["A"] and [o.ticker for o in a.orders] == ["A", "B"] and a.cash == 0
    (sold,) = fill_orders(a, day(3), {"A": bar(day(3), 10, 10), "B": bar(day(3), 10, 10)}, 1)
    # A: 10 * 9.995 = 99.95 cash. B: floor(min(100, 99.95) / 10.005) = 9 shares.
    assert sold.ticker == "A" and list(a.positions) == ["B"] and a.positions["B"].shares == 9 and a.orders == []
    # Two waiting buys, one slot: the first decided fills, the second keeps its place.
    a = Account(cash=Fraction(1000), orders=[Order("C", "buy", day(1), target=Fraction(100)),
                                             Order("D", "buy", day(1), target=Fraction(100))])
    fill_orders(a, day(2), {"C": bar(day(2), 10, 10), "D": bar(day(2), 10, 10)}, 1)
    assert list(a.positions) == ["C"] and [o.ticker for o in a.orders] == ["D"]


# ---- seeded random runs: cash, look-ahead, determinism ----

def random_bars(rng, n, d0=MON, gaps=True):
    out, price = [], D(rng.randint(20, 200))
    for i in range(n):
        o = price
        price = max(D("1.00"), (price * D(1 + rng.uniform(-0.05, 0.05))).quantize(D("0.01")))
        if gaps and rng.random() < 0.05:
            continue
        out.append(Bar(day(i, d0), o, max(o, price) + 1, min(o, price), price, rng.randint(0, 10**6)))
    return out


def random_operand(rng):
    k = rng.choice(["indicator", "field", "value"])
    if k == "indicator":
        return {"indicator": rng.choice(["sma", "ema", "rsi", "highest", "lowest"]), "period": rng.randint(2, 10)}
    if k == "field":
        return {"field": rng.choice(["open", "high", "low", "close"])}
    return {"value": rng.choice([30, 50, 70, 100])}


def random_spec(rng):
    universe = ["T%d" % i for i in range(rng.randint(1, 4))]
    cond = lambda: {"left": {"indicator": rng.choice(["sma", "ema", "rsi"]), "period": rng.randint(2, 10)},
                    "op": rng.choice(["<", ">", "crosses_above", "crosses_below"]), "right": random_operand(rng)}
    exit = [cond()] + [{"rule": "max_holding_days", "value": rng.randint(2, 8)},
                       {"rule": "stop_loss_pct", "value": rng.choice([3, 8.5])}][:rng.randint(1, 2)]
    return make_spec(universe, [cond() for _ in range(rng.randint(1, 2))], exit,
                     sizing=rng.choice([100, 60]) if len(universe) == 1 else rng.choice([5, 10]),
                     max_positions=rng.randint(1, 3),
                     rank_by={"indicator": "rsi", "period": rng.randint(2, 10), "order": "lowest_first"})


def test_random_runs_cash_lookahead_determinism(monkeypatch):
    min_cash = []
    real_fill = backtest.fill_orders

    blocked = []  # days a buy had its bar but a full account, because a sell had no bar

    def checked_fill(account, d, today, max_positions):
        if len(account.positions) == max_positions and \
                any(o.side == "buy" and o.ticker in today for o in account.orders) and \
                any(o.side == "sell" and o.ticker not in today for o in account.orders):
            blocked.append(d)
        out = real_fill(account, d, today, max_positions)
        min_cash.append(account.cash)
        assert len(account.positions) <= max_positions
        return out

    monkeypatch.setattr(backtest, "fill_orders", checked_fill)
    trades = compared = 0
    for seed in range(60):
        rng = random.Random(seed)
        spec = random_spec(rng)
        n = rng.randint(20, 120)
        bars = {t: random_bars(rng, n) for t in spec.universe}
        spy = random_bars(rng, n, gaps=False)
        start, end = day(rng.randint(0, 10)), day(n - 1)
        r = run_backtest(spec, bars, spy, start, end)
        assert r == run_backtest(spec, bars, spy, start, end), seed  # same input, same result
        trades += len(r.trades)

        # Change every price after day c, for every ticker and SPY. Nothing up to c may change.
        c = day(rng.randint(rng.randint(0, 10), n - 2))
        rng2 = random.Random(seed + 1000)

        def change(bs):
            return [b if b.date <= c else Bar(b.date, *[D(rng2.randint(1, 500))] * 4, 7) for b in bs]
        r2 = run_backtest(spec, {t: change(b) for t, b in bars.items()}, change(spy), start, end)
        early = lambda res: [t for t in res.trades if t.sell_date <= c]
        assert early(r2) == early(r), seed
        assert [p for p in r2.curve if p[0] <= c] == [p for p in r.curve if p[0] <= c], seed
        if c >= r.in_sample.end:
            assert r2.in_sample == r.in_sample, seed  # in_sample holds nothing from the held-out period
        compared += len(early(r))
    assert min(min_cash) >= 0
    assert trades > 300 and compared > 100 and blocked  # the checks are not vacuous


# ---- speed: SPEC says under 10 seconds for one ticker ----

SLOW_SPEC = dict(
    entry=[{"left": {"indicator": "rsi", "period": 250}, "op": "<", "right": {"value": 50}},
           {"left": {"field": "close"}, "op": ">", "right": {"indicator": "ema", "period": 250}}],
    exit=[{"left": {"indicator": "rsi", "period": 250}, "op": ">", "right": {"value": 51}},
          {"left": {"field": "close"}, "op": "crosses_below", "right": {"indicator": "ema", "period": 250}},
          {"rule": "max_holding_days", "value": 20}, {"rule": "stop_loss_pct", "value": 8}],
    rank_by={"indicator": "ema", "period": 250, "order": "lowest_first"})


def _timed_run(tickers, years=10):
    rng = random.Random(7)
    n = 365 * years + 400  # calendar days plus warm-up, about 260 bars a year each
    universe = ["T%d" % i for i in range(tickers)]
    spec = make_spec(universe, SLOW_SPEC["entry"], SLOW_SPEC["exit"], sizing=100 if tickers == 1 else 10,
                     max_positions=min(tickers, 10), rank_by=SLOW_SPEC["rank_by"])
    bars = {t: [b for b in random_bars(rng, n, gaps=False) if b.date.weekday() < 5] for t in universe}
    spy = [b for b in random_bars(rng, n, gaps=False) if b.date.weekday() < 5]
    t0 = time.perf_counter()
    r = run_backtest(spec, bars, spy, day(400), day(n - 1))
    return time.perf_counter() - t0, r


def test_one_ticker_ten_years_under_10_seconds():
    seconds, r = _timed_run(1)
    print(f"\n1 ticker, 10 years: {seconds:.2f}s, {len(r.trades)} trades")
    assert len(r.trades) > 0
    assert seconds < 10


def test_25_tickers_compute_each_indicator_once(monkeypatch):
    # Counts work instead of timing it, so a slow machine cannot fail this but a
    # per-day or per-trade recompute (the real slowdown) does.
    calls = {}
    for name, f in list(indicators.BY_NAME.items()):
        def counted(closes, period, name=name, f=f):
            calls[name, period] = calls.get((name, period), 0) + 1
            return f(closes, period)
        monkeypatch.setitem(indicators.BY_NAME, name, counted)
    seconds, r = _timed_run(25, years=1)
    print(f"\n25 tickers, 1 year: {seconds:.2f}s, {len(r.trades)} trades")
    assert len(r.trades) > 0
    assert calls == {("rsi", 250): 25, ("ema", 250): 25}  # once per ticker, never per day
