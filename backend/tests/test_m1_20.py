"""M1-20: overnight and open_to_close schedules, days_ago / of / times, gain_target_pct, slippage_paid.
Expected numbers are worked out by hand in the comments, not taken from the code."""
import datetime
import random
import time
from decimal import Decimal as D
from fractions import Fraction

import pytest

from backtest import run_backtest
from backtest.engine import Account, decide_same_day, fill_same_day, mark
from market import Bar
from strategy.describe import describe
from strategy.signals import Signals, entry_signals, exit_signals
from strategy.spec import SpecError, parse_spec

MON = datetime.date(2024, 1, 1)


def day(i):
    return MON + datetime.timedelta(days=i)


def bar(i, o, c, h=None, lo=None, v=1000):
    o, c = D(str(o)), D(str(c))
    return Bar(day(i), o, D(str(h)) if h is not None else max(o, c), D(str(lo)) if lo is not None else min(o, c), c, v)


def series(oc, skip=()):
    return [bar(i, o, c) for i, (o, c) in enumerate(oc) if i not in skip]


def flat_spy(n):
    return series([(100, 100)] * n)


def spec(schedule="overnight", entry=None, exit=None, universe=("AAA",), sizing=100, max_positions=1, **extra):
    d = {"version": 1, "name": "t", "universe": list(universe), "schedule": schedule,
         "sizing": {"type": "percent_of_equity", "value": sizing}, "max_positions": max_positions, **extra}
    if entry is not None:
        d["entry"] = entry
    if exit is not None:
        d["exit"] = exit
    return parse_spec(d)


def cmp(left, op, right):
    return {"all": [{"left": left, "op": op, "right": right}]}


AAA = [(10, 10), (11, 12), (13, 12), (12, 14), (15, 16)]  # (open, close) on d0..d4


# ---------- overnight, by hand ----------

def test_overnight_four_days_by_hand():
    r = run_backtest(spec("overnight"), {"AAA": series(AAA)}, flat_spy(5), day(0), day(4))
    # d0: decide buy, target 100000.
    # d1 close: buy at 12*1.0005 = 12.006, floor(100000/12.006) = 8329, cost 99997.974, cash 2.026.
    #   value 2.026 + 8329*12 = 99950.026; decide sell next_open, buy target 99950.026.
    # d2 open: sell 8329 at 13*0.9995 = 12.9935 -> 108222.8615, cash 108224.8875.
    #   close: buy at 12.006, floor(99950.026/12.006) = 8325 (cost 99949.95), cash 8274.9375.
    # d3 open: sell 8325 at 11.994 -> 99850.05, cash 108124.9875. Value at d2 close was 108174.9375,
    #   but cash is lower, so close: buy at 14.007, floor(108124.9875/14.007) = 7719 (108120.033), cash 4.9545.
    # d4 open: sell 7719 at 14.9925 -> 115727.1075, cash 115732.062. d3 value 108070.9545.
    #   close: buy at 16.008, floor(108070.9545/16.008) = 6751 (108070.008), cash 7662.054.
    #   value 7662.054 + 6751*16 = 115678.054. That last position stays open.
    assert [(t.buy_date, t.shares, t.buy_price, t.sell_date, t.sell_price, t.condition) for t in r.trades] == [
        (day(1), 8329, D("12.0060"), day(2), D("12.9935"), "next_open"),
        (day(2), 8325, D("12.0060"), day(3), D("11.9940"), "next_open"),
        (day(3), 7719, D("14.0070"), day(4), D("14.9925"), "next_open")]
    assert [(p.buy_date, p.shares, p.buy_price) for p in r.open_positions] == [(day(4), 6751, D("16.0080"))]
    # SPY: 999 shares at 100*1.0005 = 99949.95, cash 50.05, worth 50.05 + 99900 on a flat close.
    assert r.curve[-1] == (day(4), D("115678.05"), D("99950.05"))
    # slippage: 8329*.006 + 8329*.0065 + 8325*.006 + 8325*.006 + 7719*.007 + 7719*.0075 + 6751*.008
    #   = 49.974 + 54.1385 + 49.95 + 49.95 + 54.033 + 57.8925 + 54.008 = 369.946
    assert r.slippage_paid == D("369.95")
    assert set(r.warnings) == {"too_few_trades", "open_positions", "daily_trading_costs"}


def test_overnight_missing_bar_by_hand():
    r = run_backtest(spec("overnight"), {"AAA": series(AAA, skip={2})}, flat_spy(5), day(0), day(4))
    # d1 close: buy 8329 at 12.006, cash 2.026; sell and buy orders for d2.
    # d2: no AAA bar. The sell waits, the buy is dropped, nothing is decided for AAA (no bar).
    # d3 open: the waiting sell fills at 12*0.9995 = 11.994 -> 99898.026, cash 99900.052. No buy (none decided).
    #   decide buy target 99900.052.
    # d4 close: buy at 16.008, floor(99900.052/16.008) = 6240 (99889.92), cash 10.132.
    assert [(t.buy_date, t.shares, t.sell_date, t.sell_price, t.condition) for t in r.trades] == [
        (day(1), 8329, day(3), D("11.9940"), "next_open")]
    assert [(p.buy_date, p.shares) for p in r.open_positions] == [(day(4), 6240)]
    assert r.curve[-1][1] == D("99850.13")  # 10.132 + 6240*16
    assert r.slippage_paid == D("149.87")  # 49.974 + 49.974 + 6240*0.008 = 149.868


# ---------- open_to_close, by hand ----------

def test_open_to_close_four_days_by_hand():
    r = run_backtest(spec("open_to_close"), {"AAA": series(AAA)}, flat_spy(5), day(0), day(4))
    # d1: buy at 11*1.0005 = 11.0055, floor(100000/11.0055) = 9086 (99995.973), cash 4.027.
    #     sell at 12*0.9995 = 11.994 -> 108977.484, cash 108981.511.
    # d2: buy at 13.0065, 8379 (108981.4635), cash 0.0475; sell at 11.994 -> 100497.726, cash 100497.7735.
    # d3: buy at 12.006, 8370 (100490.22), cash 7.5535; sell at 13.993 -> 117121.41, cash 117128.9635.
    # d4: buy at 15.0075, 7804 (117118.53), cash 10.4335; sell at 15.992 -> 124801.568, cash 124812.0015.
    assert [(t.buy_date, t.shares, t.buy_price, t.sell_date, t.sell_price, t.condition) for t in r.trades] == [
        (day(1), 9086, D("11.0055"), day(1), D("11.9940"), "same_close"),
        (day(2), 8379, D("13.0065"), day(2), D("11.9940"), "same_close"),
        (day(3), 8370, D("12.0060"), day(3), D("13.9930"), "same_close"),
        (day(4), 7804, D("15.0075"), day(4), D("15.9920"), "same_close")]
    assert r.open_positions == ()
    assert r.curve[-1][1] == D("124812.00")
    # 49.973 + 54.516 + 54.4635 + 50.274 + 50.22 + 58.59 + 58.53 + 62.432 = 438.9985
    assert r.slippage_paid == D("439.00")
    assert set(r.warnings) == {"too_few_trades", "daily_trading_costs"}


def test_open_to_close_missing_bar_by_hand():
    r = run_backtest(spec("open_to_close"), {"AAA": series(AAA, skip={2})}, flat_spy(5), day(0), day(4))
    # d1 as above: cash 108981.511. d2: no bar, the buy is dropped (never moved to d3).
    # d3: nothing to fill. Decide buy for d4.
    # d4: buy at 15.0075, floor(108981.511/15.0075) = 7261 (108969.4575), cash 12.0535;
    #     sell at 15.992 -> 116117.912, cash 116129.9655.
    assert [(t.buy_date, t.shares, t.sell_date) for t in r.trades] == [(day(1), 9086, day(1)), (day(4), 7261, day(4))]
    assert r.curve[-1][1] == D("116129.97")
    assert r.slippage_paid == D("217.03")  # 104.489 + 54.4575 + 58.088 = 217.0345


def test_entry_filters_and_slots_reused_every_day():
    # Entry close > 11 decided at each close. d1 close 12 -> trade d2; d2 close 12 -> d3; d3 14 -> d4.
    r = run_backtest(spec("open_to_close", entry=cmp({"field": "close"}, ">", {"value": 11})),
                     {"AAA": series(AAA)}, flat_spy(5), day(0), day(4))
    assert [t.buy_date for t in r.trades] == [day(2), day(3), day(4)]


def test_ranking_and_slots_with_two_tickers():
    # max_positions 1, rank by highest close first: BBB (20) beats AAA every day, so only BBB trades.
    bbb = series([(20, 20)] * 5)
    s = spec("overnight", universe=("AAA", "BBB"), sizing=10, max_positions=1,
             rank_by={"indicator": "highest", "period": 2, "order": "highest_first"})
    r = run_backtest(s, {"AAA": series(AAA), "BBB": bbb}, flat_spy(5), day(0), day(4))
    # d0: rank needs 2 bars -> both None, universe order -> AAA. From d1 on BBB ranks first.
    assert [(t.ticker, t.buy_date) for t in r.trades] == [("AAA", day(1)), ("BBB", day(2)), ("BBB", day(3))]


def test_daily_after_close_slippage_by_hand():
    # Same trades as test_backtest.test_one_ticker_by_hand: buys 8329 at 12 and 7800 at 16,
    # sells at 15 and 19. 8329*.006 + 8329*.0075 + 7800*.008 + 7800*.0095 = 248.9415.
    aaa = series([(10, 10), (10, 11), (12, 12), (12, 13), (13, 14), (15, 15), (16, 16), (16, 17), (17, 18), (19, 19)])
    s = spec("daily_after_close", entry=cmp({"field": "close"}, ">", {"value": 10}),
             exit={"any": [{"rule": "max_holding_days", "value": 2}]})
    r = run_backtest(s, {"AAA": aaa}, flat_spy(10), day(0), day(9))
    assert r.slippage_paid == D("248.94")
    assert "daily_trading_costs" not in r.warnings


# ---------- operands ----------

def flat_bars(n, **last):
    out = [bar(i, 9, 9, h=10, lo=8, v=1000) for i in range(n)]
    out.append(bar(n, last.get("o", 9), last["c"], h=last["h"], lo=last["lo"], v=last.get("v", 1000)))
    return out


def daily(entry):
    return spec("daily_after_close", entry=entry, exit={"any": [{"rule": "max_holding_days", "value": 2}]})


def test_breakout_above_resistance():
    # Bars 0..20 high 10, close 9. Bar 21 high 12, close 11. Highest high of bars 1..20 is 10, and 11 > 10.
    s = daily(cmp({"field": "close"}, ">", {"indicator": "highest", "of": "high", "period": 20, "days_ago": 1}))
    bars = flat_bars(21, c=11, h=12, lo=9)
    assert entry_signals(s, bars) == [False] * 21 + [True]
    # Without days_ago today's own high (12) is in the window, so it never breaks out.
    s0 = daily(cmp({"field": "close"}, ">", {"indicator": "highest", "of": "high", "period": 20}))
    assert entry_signals(s0, bars) == [False] * 22


def test_break_below_support():
    s = daily(cmp({"field": "close"}, "<", {"indicator": "lowest", "of": "low", "period": 20, "days_ago": 1}))
    assert entry_signals(s, flat_bars(21, c=7, h=9, lo=6)) == [False] * 21 + [True]  # 7 < 8


def test_gap_up_two_percent():
    s = daily(cmp({"field": "open"}, ">", {"field": "close", "days_ago": 1, "times": 1.02}))
    bars = [bar(0, 100, 100), bar(1, 102, 100), bar(2, "102.01", 50)]
    # d0 no yesterday; d1 102 > 1.02*100 = 102 is false (equal); d2 102.01 > 102 true.
    assert entry_signals(s, bars) == [False, False, True]


def test_volume_spike():
    s = daily(cmp({"field": "volume"}, ">", {"indicator": "sma", "of": "volume", "period": 20, "times": 2}))
    # sma includes today: (19*1000 + 2100)/20 = 1055, times 2 = 2110 > 2100: no spike.
    assert entry_signals(s, flat_bars(20, c=9, h=10, lo=8, v=2100))[-1] is False
    # (19*1000 + 2200)/20 = 1060, times 2 = 2120 < 2200: spike. Day 19 (1000 vs 2000) is not.
    got = entry_signals(s, flat_bars(20, c=9, h=10, lo=8, v=2200))
    assert got == [False] * 20 + [True]


def test_consolidation_and_exact_times():
    s = daily(cmp({"indicator": "highest", "period": 20}, "<", {"indicator": "lowest", "period": 20, "times": 1.05}))
    bars = series([(100, 100), (104, 104)] * 10 + [(106, 106)])
    # t=19: 104 < 100*1.05 = 105 true. t=20: window 1..20 has 106 and 100: 106 < 105 false.
    assert entry_signals(s, bars) == [False] * 19 + [True, False]
    # times is exact: 3*1.1 is 3.3 exactly, so 3.3 < 3.3 is false (binary floats would say true).
    s2 = daily(cmp({"indicator": "highest", "period": 2}, "<", {"indicator": "lowest", "period": 2, "times": 1.1}))
    assert entry_signals(s2, series([(3, 3), ("3.3", "3.3")])) == [False, False]


def test_crosses_shift_both_days():
    s = daily(cmp({"field": "close", "days_ago": 1}, "crosses_above", {"value": 10}))
    # t=1 would need close[-1]: false. t=2: close[0]=9 <= 10 and close[1]=11 > 10: true.
    assert entry_signals(s, series([(9, 9), (11, 11), (12, 12)])) == [False, False, True]


def test_days_ago_without_enough_history_is_false():
    s = daily(cmp({"field": "close"}, ">", {"field": "close", "days_ago": 250, "times": 0.5}))
    assert entry_signals(s, series([(10, 10)] * 251)) == [False] * 250 + [True]


def test_take_profit_triggers_at_equality():
    s = spec("daily_after_close", entry=cmp({"field": "close"}, ">", {"value": 1}),
             exit={"any": [{"rule": "gain_target_pct", "value": 10}]})
    bars = series([(10, 10), (10, "10.99"), (11, 11), (12, 12)])
    assert exit_signals(s, bars, day(0), D(10)) == [False, False, True, True]  # 10 * 1.10 = 11


# ---------- spec ----------

BAD = {
    "exit on overnight": (lambda: spec("overnight", exit={"any": [{"rule": "max_holding_days", "value": 2}]}), "Leave exit out"),
    "exit on open_to_close": (lambda: spec("open_to_close", exit={"any": [{"rule": "stop_loss_pct", "value": 2}]}), "Leave exit out"),
    "daily without entry": (lambda: spec("daily_after_close", exit={"any": [{"rule": "max_holding_days", "value": 2}]}), "needs both"),
    "days_ago 251": (lambda: daily(cmp({"field": "close", "days_ago": 251}, ">", {"value": 1})), "less than or equal to 250"),
    "days_ago -1": (lambda: daily(cmp({"field": "close", "days_ago": -1}, ">", {"value": 1})), "greater than or equal to 0"),
    "days_ago float": (lambda: daily(cmp({"field": "close", "days_ago": 1.0}, ">", {"value": 1})), "integer"),
    "days_ago bool": (lambda: daily(cmp({"field": "close", "days_ago": True}, ">", {"value": 1})), "integer"),
    "times 0": (lambda: daily(cmp({"field": "close", "times": 0}, ">", {"value": 1})), "greater than 0"),
    "times 101": (lambda: daily(cmp({"field": "close", "times": 101}, ">", {"value": 1})), "less than or equal to 100"),
    "times on value": (lambda: daily(cmp({"field": "close"}, ">", {"value": 1, "times": 2})), "times"),
    "of on field": (lambda: daily(cmp({"field": "close", "of": "high"}, ">", {"value": 1})), "of"),
    "of vwap": (lambda: daily(cmp({"indicator": "sma", "period": 2, "of": "vwap"}, ">", {"value": 1})), "of"),
    "take profit 0": (lambda: spec("daily_after_close", entry=cmp({"field": "close"}, ">", {"value": 1}),
                                   exit={"any": [{"rule": "gain_target_pct", "value": 0}]}), "greater than 0"),
    "take profit 1001": (lambda: spec("daily_after_close", entry=cmp({"field": "close"}, ">", {"value": 1}),
                                      exit={"any": [{"rule": "gain_target_pct", "value": 1001}]}), "less than or equal to 1000"),
    "take profit in entry": (lambda: spec("overnight", entry={"all": [{"rule": "gain_target_pct", "value": 5}]}),
                             "only be used in exit"),
}


@pytest.mark.parametrize("case", BAD)
def test_rejected(case):
    make, expect = BAD[case]
    with pytest.raises(SpecError) as e:
        make()
    assert expect in str(e.value)


def test_defaults_do_not_appear_in_stored_json():
    plain = daily(cmp({"indicator": "sma", "period": 5}, ">", {"field": "close"}))
    same = daily(cmp({"indicator": "sma", "period": 5, "of": "close", "days_ago": 0, "times": 1},
                     ">", {"field": "close", "days_ago": 0, "times": 1.0}))
    assert same == plain and describe(same) == describe(plain)
    stored = plain.model_dump(mode="json", exclude_none=True)
    assert stored["entry"] == {"all": [{"left": {"indicator": "sma", "period": 5}, "op": ">", "right": {"field": "close"}}]}
    assert set(stored) == {"version", "name", "universe", "schedule", "entry", "exit", "sizing", "max_positions"}
    assert set(spec("overnight").model_dump(mode="json", exclude_none=True)) == \
        {"version", "name", "universe", "schedule", "sizing", "max_positions"}


# ---------- words ----------

def test_overnight_words():
    assert describe(spec("overnight", universe=("SPY",))) == (
        "Decide once a day, after the market closes, for the next trading day. "
        "Buy SPY at the close every trading day, and sell at the next day's open. "
        "Each trade is decided using prices only up to the close of the day before it. "
        "Put 100% of the account in each position. Hold at most 1 position at once. "
        "If more stocks qualify than there is room for, take them in the order the tickers are listed.")


def test_open_to_close_words_with_entry():
    w = describe(spec("open_to_close", entry=cmp({"field": "open"}, ">", {"field": "close", "days_ago": 1, "times": 1.02})))
    assert ("Buy AAA at the open on each trading day that follows a close where the opening price is above "
            "1.02 times the closing price 1 trading day ago, and sell at that same day's close. Nothing is held overnight.") in w
    assert "prices only up to the close of the day before" in w


def test_new_words_are_all_different():
    def c(left, right, op=">"):
        return daily(cmp(left, op, right))
    close = {"field": "close"}
    specs = [
        spec("overnight"), spec("open_to_close"),
        spec("overnight", entry=cmp(close, ">", {"value": 1})), spec("open_to_close", entry=cmp(close, ">", {"value": 1})),
        c(close, {"indicator": "highest", "period": 20}),
        c(close, {"indicator": "highest", "period": 20, "of": "high"}),
        c(close, {"indicator": "highest", "period": 20, "of": "high", "days_ago": 1}),
        c(close, {"indicator": "highest", "period": 20, "of": "high", "days_ago": 2}),
        c(close, {"indicator": "sma", "period": 20, "days_ago": 1}),
        c(close, {"indicator": "sma", "period": 20, "of": "volume"}),
        c(close, {"indicator": "sma", "period": 20, "times": 2}),
        c(close, {"indicator": "rsi", "period": 20, "of": "open", "days_ago": 3}),
        c({"field": "close", "days_ago": 1}, {"value": 1}),
        c({"field": "close", "times": 1.5}, {"value": 1}),
        c({"field": "close", "days_ago": 1, "times": 1.5}, {"value": 1}),
        c(close, {"value": 1}),
        spec("daily_after_close", entry=cmp(close, ">", {"value": 1}), exit={"any": [{"rule": "gain_target_pct", "value": 5}]}),
        spec("daily_after_close", entry=cmp(close, ">", {"value": 1}), exit={"any": [{"rule": "stop_loss_pct", "value": 5}]}),
    ]
    words = [describe(s) for s in specs]
    assert len(set(words)) == len(specs)
    assert "after the market closes" in words[0]
    assert "the highest daily high of the last 20 days, ending 1 trading day ago" in words[6]
    assert "the position is up 5% from its purchase price" in words[16]


# ---------- no look-ahead, determinism, speed ----------

def random_bars(rng, n, d0=MON, skip_rate=0.1):
    out, price = [], 100.0
    for i in range(n):
        price = max(1.0, price * (1 + rng.uniform(-0.05, 0.05)))
        if rng.random() < skip_rate:
            continue
        o, c = round(price * rng.uniform(0.97, 1.03), 2), round(price, 2)
        out.append(Bar(d0 + datetime.timedelta(days=i), D(str(o)), D(str(max(o, c) + 0.5)),
                       D(str(round(min(o, c) * 0.98, 2))), D(str(c)), rng.randint(1, 10**6)))
    return out


def run_days(sp, bars, days, signals_cls=Signals):
    """The run_backtest loop, recording each day's fills and each decision."""
    signals = {t: signals_cls(sp, bars[t]) for t in sp.universe}
    account, log = Account(cash=Fraction(100_000)), []
    for d in days:
        today = {t: bars[t][s.index[d]] for t, s in signals.items() if d in s.index}
        closed = fill_same_day(sp, account, d, today)
        filled = (tuple(closed), tuple(sorted((t, p.shares, p.buy_price) for t, p in account.positions.items())), account.cash)
        decide_same_day(sp, account, d, signals, mark(account, today))
        log.append((d, filled, tuple(account.orders)))
    return log


class Cheat(Signals):
    """Peeks at the next bar's close: the bug the look-ahead test must catch."""
    def entry(self, t):
        nxt = min(t + 1, len(self.dates) - 1)
        return self.c.cols["close"][nxt] > self.c.cols["close"][t]


def unchanged_up_to_t(sp, bars, days, rng, signals_cls=Signals):
    t = rng.randrange(5, len(days) - 5)
    cut = days[t]
    changed = {k: [b if b.date <= cut else
                   Bar(b.date, b.open * 2, b.high * 2, b.low * 2, b.close * 2 + D(rng.randint(-9, 9)) / 100, b.volume + 7)
                   for b in v] for k, v in bars.items()}
    # Changed bars must still be valid: highs and lows scale with the prices, closes move a few cents.
    changed = {k: [Bar(b.date, b.open, max(b.high, b.open, b.close), min(b.low, b.open, b.close), b.close, b.volume)
                   for b in v] for k, v in changed.items()}
    a, b = run_days(sp, bars, days, signals_cls), run_days(sp, changed, days, signals_cls)
    return a[:t + 1] == b[:t + 1]


ENTRIES = [None, cmp({"field": "close"}, ">", {"indicator": "sma", "period": 3}),
           cmp({"field": "open"}, ">", {"field": "close", "days_ago": 1, "times": 1.01}),
           cmp({"field": "volume"}, ">", {"indicator": "sma", "of": "volume", "period": 5, "times": 1.2})]


@pytest.mark.parametrize("schedule", ["overnight", "open_to_close"])
def test_no_look_ahead(schedule):
    rng = random.Random(schedule)
    for _ in range(20):
        universe = ("AAA", "BBB", "CCC")[:rng.randint(1, 3)]
        bars = {u: random_bars(rng, 60) for u in universe}
        days = [MON + datetime.timedelta(days=i) for i in range(60)]
        sp = spec(schedule, entry=rng.choice(ENTRIES), universe=universe, sizing=10 if len(universe) > 1 else 100,
                  max_positions=rng.randint(1, len(universe)),
                  rank_by=rng.choice([None, {"indicator": "rsi", "period": 3, "order": "lowest_first"}]))
        assert unchanged_up_to_t(sp, bars, days, rng)
    # The same check catches a decision that reads the day it fills on.
    caught = False
    for _ in range(20):
        bars = {"AAA": random_bars(rng, 60, skip_rate=0)}
        days = [MON + datetime.timedelta(days=i) for i in range(60)]
        caught |= not unchanged_up_to_t(spec(schedule), bars, days, rng, Cheat)
    assert caught


@pytest.mark.parametrize("schedule", ["overnight", "open_to_close"])
def test_same_input_same_result_and_spy_same_dates(schedule):
    rng = random.Random(1)
    bars = {"AAA": random_bars(rng, 80)}
    spy = random_bars(rng, 80, skip_rate=0)
    r = run_backtest(spec(schedule), bars, spy, day(10), day(79))
    assert r == run_backtest(spec(schedule), bars, spy, day(10), day(79))
    assert r.held_out.spy.return_pct is not None and r.held_out.start == r.split_date


@pytest.mark.parametrize("schedule", ["overnight", "open_to_close"])
def test_ten_years_of_daily_trades_is_fast(schedule):
    rng = random.Random(7)
    n = 2520
    bars = {"AAA": random_bars(rng, n, skip_rate=0)}
    spy = random_bars(rng, n, skip_rate=0)
    t0 = time.perf_counter()
    r = run_backtest(spec(schedule), bars, spy, day(0), day(n - 1))
    elapsed = time.perf_counter() - t0
    print(f"{schedule}: {len(r.trades)} trades over {n} days in {elapsed:.2f}s")
    assert len(r.trades) >= n - 3
    assert elapsed < 10
