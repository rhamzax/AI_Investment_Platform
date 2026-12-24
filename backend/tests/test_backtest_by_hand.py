"""M1 acceptance check: backtests that match a hand calculation.

Written from docs/design/M1-2.md, SPEC sections 4 to 6 and strategy/spec.py only. Every expected number is
worked out in the comments with a calculator and then written out. No test computes its answer with the
algorithm. Money is exact: buy price = open x 1.0005, sell price = open x 0.9995, whole shares, no commission.

Result shape is NOT fixed by the note, so the names used here are guesses, all read through the helpers
below (fix them in one place): result.in_sample / result.held_out (each .return_pct .max_drawdown_pct
.trades .win_rate_pct .sharpe .spy), result.trades (list), result.curve, result.warnings, result.split_date.
Where the note allows two readings the test pins ONE and says so ("READING").
"""
from datetime import date, timedelta
from decimal import Decimal

import pytest

pytest.importorskip("backtest")

from backtest import run_backtest  # noqa: E402
from market.base import Bar  # noqa: E402
from strategy.spec import parse_spec  # noqa: E402

WARMUP = date(2023, 12, 29)  # a Friday before the first trading day


# ---------- builders ----------
def days(n):
    """n weekdays from Monday 2024-01-01."""
    out, d = [], date(2024, 1, 1)
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(1)
    return out


def bars(ds, opens, closes):
    """None as an open means the ticker has no bar that day."""
    out = []
    for d, o, c in zip(ds, opens, closes):
        if o is not None:
            o, c = Decimal(str(o)), Decimal(str(c))
            out.append(Bar(d, o, max(o, c), min(o, c), c, 1000))
    return out


def flat_spy(ds):
    return bars(ds, [400] * len(ds), [400] * len(ds))


F = lambda name: {"field": name}
V = lambda x: {"value": float(x)}
I = lambda name, p: {"indicator": name, "period": p}
cmp = lambda l, op, r: {"left": l, "op": op, "right": r}


def spec(universe, entry, exit_, size, max_pos, rank=None):
    s = {"version": 1, "name": "hand", "universe": universe, "schedule": "daily_after_close",
         "entry": {"all": entry}, "exit": {"any": exit_},
         "sizing": {"type": "percent_of_equity", "value": float(size)}, "max_positions": max_pos}
    if rank:
        s["rank_by"] = rank
    return parse_spec(s)


def run(sp, ticker_bars, spy, ds):
    return run_backtest(sp, ticker_bars, spy, ds[0], ds[-1])


# ---------- readers (the only place that knows the result's names) ----------
g = lambda o, n: (o[n] if isinstance(o, dict) else getattr(o, n)) if isinstance(n, str) else o[n]
count = lambda x: x if isinstance(x, int) else len(x)
has_warning = lambda r, w: any(w in str(x) for x in g(r, "warnings"))


def money(x, text):
    """Exactly equal to `text` (money to cents, price to 4 places, percent to 2)."""
    assert Decimal(str(x)) == Decimal(text), f"{x} != {text}"


def near(x, want, tol=0.03):
    # Hand-worked Sharpe is a calculator figure with ~4 digits, so a 0.03 band, not the 2-place rounding.
    assert x is not None and abs(float(x) - want) <= tol, f"{x} not within {tol} of {want}"


# =====================================================================================================
# 1. One ticker, a winning trade then a losing one. Also return / drawdown / win rate / Sharpe for both
#    periods and SPY.
#
# Rules: buy when close > sma2, sell when close < sma2. 100% of equity, one place. 10 days d0..d9.
# 10*30//100 = 3 held out -> d7, d8, d9 are held out, split_date = d7.
#   day:       d0   d1   d2   d3   d4   d5  d6  d7   d8  d9
#   close      100  102  104  112  106  98  99  103  90  90
#   sma2       -    101  103  108  109  102 98.5 101 96.5 90
#   close>sma2 -    yes  yes  yes  no   no  yes yes  no  no     (buy signal)
#   close<sma2 -    no   no   no   yes  yes no  no   yes no     (sell signal)
#   open       100  101  104  105  110  106 98  100  95  92
# d1 close: buy signal, nothing held -> order, fills d2 open. The first sell signal is d4 close (106 < 109),
# so it fills d5 open. d5 is then flat; the next buy signal is d6 close, filling d7 open; sell signal d8 close.
# Trade 1: signal d1 close, buy d2 open 104 -> 104 x 1.0005 = 104.052.
#   equity at d1 close = 100,000. shares = floor(100,000 / 104.052) = 961  (104.052 x 961 = 99,993.972,
#   x 962 = 100,098.024 is too much). cash = 100,000 - 99,993.972 = 6.028
#   sell: signal d4 close, fills d5 open 106 x 0.9995 = 105.947. proceeds = 961 x 105.947 = 101,815.067
#   profit = 101,815.067 - 99,993.972 = 1,821.095 -> 1,821.10 (half to even: ...09|5 -> ...10). cash = 101,821.095
# Trade 2: signal d6 close (99 > 98.5), account = 101,821.095 (all cash). buy d7 open 100 x 1.0005 = 100.05.
#   shares = floor(101,821.095 / 100.05) = 1017 (100.05 x 1017 = 101,750.85; x 1018 = 101,850.90 too much)
#   cash = 101,821.095 - 101,750.85 = 70.245
#   sell: signal d8 close (90 < 96.5), fills d9 open 92 x 0.9995 = 91.954. proceeds = 1017 x 91.954 = 93,517.218
#   profit = 93,517.218 - 101,750.85 = -8,233.632 -> -8,233.63. cash = 70.245 + 93,517.218 = 93,587.463
# Account at each close:
#   d0 100,000  d1 100,000  d2 961x104 + 6.028 = 99,950.028  d3 961x112 + 6.028 = 107,638.028
#   d4 961x106 + 6.028 = 101,872.028  d5 101,821.095  d6 101,821.095
#   d7 1017x103 + 70.245 = 104,821.245  d8 1017x90 + 70.245 = 91,600.245  d9 93,587.463
# In sample (d0..d6, start 100,000): return = 101,821.095/100,000 - 1 = 1.8211% -> 1.82
#   drawdown: high 107,638.028 (d3), low after = 101,821.095 -> 5,816.933/107,638.028 = 5.404% -> 5.40
#   trades 1 (sold d5), win 1 of 1 -> 100.00
#   sharpe: returns d0..d6 = 0, 0, -0.000500, +0.076918, -0.053568, -0.000500, 0
#   mean 0.003193, sample sd 0.038112 -> 0.003193/0.038112 x sqrt(252) = 1.33
# Held out (d7..d9, start = d6 close 101,821.095): return = 93,587.463/101,821.095 - 1 = -8.0864% -> -8.09
#   drawdown: high 104,821.245 (d7), low 91,600.245 -> 13,221/104,821.245 = 12.613% -> 12.61
#   trades 1 (sold d9), 0 wins -> win rate 0.00
#   sharpe: returns 0.029465, -0.126129, 0.021694. mean -0.024990, sd 0.087675 -> -0.28502 x 15.8745 = -4.52
# SPY: buy d0 open 400 x 1.0005 = 400.2, floor(100,000/400.2) = 249 shares (x250 = 100,050 too much),
#   cash 100,000 - 99,649.8 = 350.2. SPY closes 400 402 404 408 406 410 408 412 404 406.
#   Account = 249 x close + 350.2: d0 99,950.2  d1 100,448.2  d2 100,946.2  d3 101,942.2  d4 101,444.2
#   d5 102,440.2  d6 101,942.2  d7 102,938.2  d8 100,946.2  d9 101,444.2
#   In sample: return 1.94 (101,942.2); drawdown: 498/101,942.2 = 0.4885% -> 0.49; sharpe about 6.99
#   Held out (start 101,942.2): return -498/101,942.2 = -0.49; drawdown 1,992/102,938.2 = 1.935% -> 1.94;
#   sharpe about -1.58.
# READING: Sharpe returns include the first day of the period measured from the period's start value (like the
#   drawdown rule). If the first close is only the base, held-out Sharpe uses 2 returns and is about -7.93
#   instead of -4.52. The note does not say which. FINDING.
# =====================================================================================================
D1 = days(10)
W_OPEN = [100, 101, 104, 105, 110, 106, 98, 100, 95, 92]
W_CLOSE = [100, 102, 104, 112, 106, 98, 99, 103, 90, 90]
SPY_OPEN = [400, 401, 403, 405, 407, 409, 411, 410, 407, 405]
SPY_CLOSE = [400, 402, 404, 408, 406, 410, 408, 412, 404, 406]


@pytest.fixture(scope="module")
def win_then_lose():
    sp = spec(["AAA"], [cmp(F("close"), ">", I("sma", 2))], [cmp(F("close"), "<", I("sma", 2))], 100, 1)
    return run(sp, {"AAA": bars(D1, W_OPEN, W_CLOSE)}, bars(D1, SPY_OPEN, SPY_CLOSE), D1)


def test_win_then_lose_trades(win_then_lose):
    r = win_then_lose
    t1, t2 = g(r, "trades")
    assert (g(t1, "ticker"), g(t1, "buy_date"), g(t1, "shares"), g(t1, "sell_date")) == ("AAA", D1[2], 961, D1[5])
    money(g(t1, "buy_price"), "104.0520")
    money(g(t1, "sell_price"), "105.9470")
    money(g(t1, "profit"), "1821.10")
    assert (g(t2, "buy_date"), g(t2, "shares"), g(t2, "sell_date")) == (D1[7], 1017, D1[9])
    money(g(t2, "buy_price"), "100.0500")
    money(g(t2, "sell_price"), "91.9540")
    money(g(t2, "profit"), "-8233.63")
    assert g(r, "split_date") == D1[7]
    assert not has_warning(r, "open_positions") and has_warning(r, "too_few_trades")
    money(g(g(r, "curve")[-1], 1), "93587.46")


def test_win_then_lose_in_sample_numbers(win_then_lose):
    p = g(win_then_lose, "in_sample")
    money(g(p, "return_pct"), "1.82")
    money(g(p, "max_drawdown_pct"), "5.40")
    assert count(g(p, "trades")) == 1
    money(g(p, "win_rate_pct"), "100.00")
    near(g(p, "sharpe"), 1.33)
    s = g(p, "spy")
    money(g(s, "return_pct"), "1.94")
    money(g(s, "max_drawdown_pct"), "0.49")
    near(g(s, "sharpe"), 6.99)


def test_win_then_lose_held_out_numbers(win_then_lose):
    p = g(win_then_lose, "held_out")
    money(g(p, "return_pct"), "-8.09")
    money(g(p, "max_drawdown_pct"), "12.61")
    assert count(g(p, "trades")) == 1
    money(g(p, "win_rate_pct"), "0.00")
    near(g(p, "sharpe"), -4.52)  # READING A, see above
    s = g(p, "spy")
    money(g(s, "return_pct"), "-0.49")
    money(g(s, "max_drawdown_pct"), "1.94")
    near(g(s, "sharpe"), -1.58)


# =====================================================================================================
# 2. Stop loss. Buy when close > 100, sell when the close is 5% under the buy price.
#   day    d0  d1  d2  d3  d4  d5  d6  d7        (8 days; 8*30//100 = 2 held out)
#   close  98  101 103 99  96  95  94  94
#   open   98  100 102 100 98  95  95  94
# d1 close 101 > 100: order. d2 open 102 x 1.0005 = 102.051. shares floor(100,000/102.051) = 979
#   (102.051 x 979 = 99,907.929; x980 = 100,010.0 too much). cash 92.071
# Stop level = 102.051 x 0.95 = 96.94845. d3 close 99 above. d4 close 96 <= 96.94845 -> sell order.
# d5 open 95 x 0.9995 = 94.9525. proceeds 979 x 94.9525 = 92,958.4975. profit = 92,958.4975 - 99,907.929
#   = -6,949.4315 -> -6,949.43. cash = 92.071 + 92,958.4975 = 93,050.5685 -> 93,050.57
# After that d5 close 95 is not above 100, so no new buy.
# READING: the stop is measured from the buy price WITH slippage (102.051). From the raw open (102) it is 96.9,
#   same answer here. From the signal-day close (101) it is 95.95, and d4's 96 would NOT stop; the sale would
#   be d6. The note says only "stop_loss_pct". FINDING.
# =====================================================================================================
def test_stop_loss():
    ds = days(8)
    sp = spec(["AAA"], [cmp(F("close"), ">", V(100))], [{"rule": "stop_loss_pct", "value": 5.0}], 100, 1)
    r = run(sp, {"AAA": bars(ds, [98, 100, 102, 100, 98, 95, 95, 94], [98, 101, 103, 99, 96, 95, 94, 94])},
            flat_spy(ds), ds)
    (t,) = g(r, "trades")
    assert (g(t, "buy_date"), g(t, "shares"), g(t, "sell_date")) == (ds[2], 979, ds[5])
    money(g(t, "buy_price"), "102.0510")
    money(g(t, "sell_price"), "94.9525")
    money(g(t, "profit"), "-6949.43")
    assert "stop_loss" in str(g(t, "condition"))
    money(g(g(r, "curve")[-1], 1), "93050.57")


# =====================================================================================================
# 3. Max holding days 3. Buy when close > 100.
#   day    d0 d1  d2  d3  d4  d5  d6  d7 d8
#   close  99 101 102 103 104 105 99  99 99
#   open   99 100 102 102 103 104 106 99 99
# Signal d1, buy d2 open 102 -> 102.051, 979 shares, cost 99,907.929 (as case 2).
# Days held: d2 (the fill day) = 0, d3 = 1, d4 = 2, d5 = 3 -> exit decided at d5 close, sold d6 open.
# d6 open 106 x 0.9995 = 105.947. proceeds 979 x 105.947 = 103,722.113. profit = 3,814.184 -> 3,814.18
# d6 close 99 is not above 100, so no new buy.
# READING: "3 days" counted from the fill day (fill day = 0). If the fill day counts as day 1, the exit is
#   d4 close and the sale d5 open (104 x 0.9995). The note does not say. FINDING.
# =====================================================================================================
def test_max_holding_days():
    ds = days(9)
    sp = spec(["AAA"], [cmp(F("close"), ">", V(100))], [{"rule": "max_holding_days", "value": 3}], 100, 1)
    r = run(sp, {"AAA": bars(ds, [99, 100, 102, 102, 103, 104, 106, 99, 99], [99, 101, 102, 103, 104, 105, 99, 99, 99])},
            flat_spy(ds), ds)
    (t,) = g(r, "trades")
    assert (g(t, "buy_date"), g(t, "shares"), g(t, "sell_date")) == (ds[2], 979, ds[6])
    money(g(t, "sell_price"), "105.9470")
    money(g(t, "profit"), "3814.18")
    assert "max_holding_days 3" == str(g(t, "condition"))


# =====================================================================================================
# 4. Four signals, two places, ranked. Also: a position still open at the end, and a half-cent tie.
# Universe order AAA BBB CCC DDD. Entry: close > 1 (true every day). max_positions 2, sizing 10%.
# rank_by sma2, lowest first. Each ticker has a warm-up bar (before start) so sma2 exists on d0.
#   ticker  closes before/at d0   sma2 at d0   rank
#   AAA     50, 50                50           4th (worst, though first in ticker order)
#   BBB     40, 40                40           2nd  (ties with CCC, BBB is earlier in the universe)
#   CCC     40, 40                40           3rd
#   DDD     30, 30                30           1st
# d0 close: 4 signals, 2 places -> DDD and BBB. Account at d0 close 100,000, target = 10% = 10,000 each.
# d1 open: DDD 30 x 1.0005 = 30.015, floor(10,000/30.015) = 333 (x333 = 9,994.995; x334 = 10,025.01 too much)
#          BBB 40 x 1.0005 = 40.02,  floor(10,000/40.02) = 249 (x249 = 9,964.98; x250 = 10,005 too much)
# cash = 100,000 - 9,994.995 - 9,964.98 = 80,040.025. Prices stay flat, closes DDD 30, BBB 40.
# d1 close: 2 held = max, so no buys even though AAA and CCC still qualify.
# Final account (d3 close) = 80,040.025 + 333 x 30 + 249 x 40 = 80,040.025 + 9,990 + 9,960 = 99,990.025
#   exactly half a cent -> half to even -> 99,990.02 (not .03)
# No position was sold: trades = [], and the warning open_positions is present.
# =====================================================================================================
def test_rank_then_ticker_order_with_fewer_places_and_open_at_end():
    ds = days(4)
    flat = lambda px: bars([WARMUP] + ds, [px] * 5, [px] * 5)
    universe = ["AAA", "BBB", "CCC", "DDD"]
    sp = spec(universe, [cmp(F("close"), ">", V(1))], [{"rule": "max_holding_days", "value": 250}], 10, 2,
              rank={"indicator": "sma", "period": 2, "order": "lowest_first"})
    r = run(sp, {"AAA": flat(50), "BBB": flat(40), "CCC": flat(40), "DDD": flat(30)}, flat_spy(ds), ds)
    assert list(g(r, "trades")) == []
    assert has_warning(r, "open_positions")
    money(g(g(r, "curve")[-1], 1), "99990.02")
    # Which two were bought is visible in the account: 333 DDD + 249 BBB cost 19,959.975, nothing else.
    # (AAA or CCC in their place would give a different final value, e.g. AAA 10,000/50.025 = 199 sh.)


# =====================================================================================================
# 5. Trap: a sell and a buy on the same open, and the buy needs the sell's cash.
# 11 tickers T01..T11, entry close crosses_above 100, exit close < 100, sizing 10%, max_positions 10.
# T01..T10: close 100 the day before start, 101 every day except T01 = 99 on d2. T11: 100, 100, 100, 101, 101, 101.
#   d0 close: T01..T10 cross above 100 -> 10 orders (max 10), target 10% x 100,000 = 10,000 each.
#   d1 open 101 x 1.0005 = 101.0505. floor(10,000/101.0505) = 98 (x99 = 10,004.9 too much).
#     each costs 98 x 101.0505 = 9,902.949; ten cost 99,029.49; cash = 970.51
#   d1 close value = 970.51 + 10 x 98 x 101 = 970.51 + 98,980 = 99,950.51
#   d2 close: T01 closes 99 -> exit signal; T11 crosses above (100 -> 101) -> buy signal. T01 will be sold, so 9
#     positions remain and T11 may buy. Account at d2 close = 970.51 + 9 x 9,898 + 98 x 99
#     = 970.51 + 89,082 + 9,702 = 99,754.51. Target = 10% = 9,975.451.
#   d3 open: SELL FIRST. T01 open 99 x 0.9995 = 98.9505; proceeds 98 x 98.9505 = 9,697.149.
#     cash = 970.51 + 9,697.149 = 10,667.659. T01 profit = 9,697.149 - 9,902.949 = -205.80
#     THEN BUY T11: open 100 x 1.0005 = 100.05. shares = floor(min(9,975.451, 10,667.659) / 100.05) = 99
#     (99 x 100.05 = 9,904.95). cash = 10,667.659 - 9,904.95 = 762.709.
#   If the buy ran first it would only have 970.51 of cash: floor(970.51/100.05) = 9 shares. That is the bug.
#   d3 close: T02..T10 9 x 9,898 = 89,082; T11 99 x 101 = 9,999; account = 762.709 + 89,082 + 9,999
#     = 99,843.709 -> 99,843.71. Same on d4.
# =====================================================================================================
def test_buy_uses_cash_from_a_sell_on_the_same_open():
    ds = days(5)
    names = [f"T{i:02d}" for i in range(1, 12)]
    table = {}
    for n in names[:10]:
        o = [101] * 5
        c = [101] * 5
        if n == "T01":
            c = [101, 101, 99, 99, 99]
            o = [101, 101, 101, 99, 99]
        table[n] = bars([WARMUP] + ds, [100] + o, [100] + c)
    table["T11"] = bars([WARMUP] + ds, [100] * 6, [100, 100, 100, 101, 101, 101])
    sp = spec(names, [cmp(F("close"), "crosses_above", V(100))], [cmp(F("close"), "<", V(100))], 10, 10)
    r = run(sp, table, flat_spy(ds), ds)
    (t1,) = g(r, "trades")
    assert (g(t1, "ticker"), g(t1, "shares"), g(t1, "sell_date")) == ("T01", 98, ds[3])
    money(g(t1, "profit"), "-205.80")
    money(g(g(r, "curve")[-1], 1), "99843.71")  # 99 T11 shares; with the wrong order it would be 9 shares
    assert has_warning(r, "open_positions")


# =====================================================================================================
# 6. A missing bar. AAA has no bar on d2 and d4 (SPY does). Buy when close > 100, exit max 250 days.
#   day    d0 d1  d2    d3  d4    d5
#   close  99 101 -     104 -     105
#   open   99 100 -     103 -     105
# d1 close 101: order. d2: no bar, the order waits (no guessed price). d3 open 103 x 1.0005 = 103.0515.
#   shares floor(100,000 / 103.0515) = 970 (x970 = 99,959.955; x971 = 100,063 too much). cash 40.045.
# d4: no bar, no decision; held shares valued at the last known close 104:
#   970 x 104 + 40.045 = 100,880 + 40.045 = 100,920.045 -> half to even -> 100,920.04
# d5 close 105: 970 x 105 + 40.045 = 101,890.045 -> 101,890.04
# Curve = last trading day of each week + first + last: d0 (Mon Jan 1), d4 (Fri Jan 5), d5 (Mon Jan 8).
# =====================================================================================================
def test_missing_bar_waits_and_holding_keeps_last_close():
    ds = days(6)
    sp = spec(["AAA"], [cmp(F("close"), ">", V(100))], [{"rule": "max_holding_days", "value": 250}], 100, 1)
    a = bars(ds, [99, 100, None, 103, None, 105], [99, 101, None, 104, None, 105])
    r = run(sp, {"AAA": a}, flat_spy(ds), ds)
    curve = g(r, "curve")
    assert [g(c, 0) for c in curve] == [ds[0], ds[4], ds[5]]
    money(g(curve[1], 1), "100920.04")
    money(g(curve[2], 1), "101890.04")
    assert list(g(r, "trades")) == [] and has_warning(r, "open_positions")


# =====================================================================================================
# 7. A signal on the last day is never filled. Buy when close > 100. d2 (last) close 101.
#   day d0 d1 d2 ; close 99 99 101 ; no fill, no trade, no open position, account stays 100,000.00
# =====================================================================================================
def test_signal_on_last_day_is_not_filled():
    ds = days(4)  # shortest accepted period; signal on d3 (last), closes 99 99 99 101
    sp = spec(["AAA"], [cmp(F("close"), ">", V(100))], [{"rule": "max_holding_days", "value": 250}], 100, 1)
    r = run(sp, {"AAA": bars(ds, [99, 99, 99, 100], [99, 99, 99, 101])}, flat_spy(ds), ds)
    assert list(g(r, "trades")) == []
    assert not has_warning(r, "open_positions")
    money(g(g(r, "curve")[-1], 1), "100000.00")


def test_period_shorter_than_four_days_is_refused():
    ds = days(3)
    sp = spec(["AAA"], [cmp(F("close"), ">", V(100))], [{"rule": "max_holding_days", "value": 250}], 100, 1)
    with pytest.raises(ValueError):
        run(sp, {"AAA": bars(ds, [99, 99, 100], [99, 99, 101])}, flat_spy(ds), ds)


# =====================================================================================================
# 8. A trade that crosses the split. 10 days, held out = d7..d9. Buy when close > 100, exit after 6 days held.
#   day    d0 d1  d2  d3  d4  d5  d6  d7  d8  d9
#   close  99 101 102 102 102 102 104 103 106 105
#   open   99 100 102 102 102 102 103 104 105 105
# Signal d1, buy d2 open 102 -> 102.051, 979 shares, cost 99,907.929, cash 92.071.
# Held days: d2 = 0 ... d8 = 6 -> exit decided d8 close, sold d9 open 105 x 0.9995 = 104.9475.
# proceeds 979 x 104.9475 = 102,743.6025. profit = 2,835.6735 -> 2,835.67. cash 102,835.6735.
# The trade is counted where it was SOLD: held out. In sample has 0 trades (win rate None).
# In sample (to d6): 979 x 104 + 92.071 = 101,908.071 -> return 1.91.
# Held out (start 101,908.071): d7 979x103+92.071 = 100,929.071, d8 979x106+92.071 = 103,866.071, d9 102,835.6735
#   return = 927.6025/101,908.071 = 0.910% -> 0.91 ; drawdown: 1,030.3975/103,866.071 = 0.992% -> 0.99
# =====================================================================================================
def test_trade_crossing_the_split_counts_where_it_was_sold():
    ds = days(10)
    sp = spec(["AAA"], [cmp(F("close"), ">", V(100))], [{"rule": "max_holding_days", "value": 6}], 100, 1)
    a = bars(ds, [99, 100, 102, 102, 102, 102, 103, 104, 105, 105], [99, 101, 102, 102, 102, 102, 104, 103, 106, 105])
    r = run(sp, {"AAA": a}, flat_spy(ds), ds)
    (t,) = g(r, "trades")
    assert (g(t, "buy_date"), g(t, "sell_date")) == (ds[2], ds[9])
    money(g(t, "profit"), "2835.67")
    ins, held = g(r, "in_sample"), g(r, "held_out")
    assert count(g(ins, "trades")) == 0 and g(ins, "win_rate_pct") is None
    money(g(ins, "return_pct"), "1.91")
    assert count(g(held, "trades")) == 1
    money(g(held, "win_rate_pct"), "100.00")
    money(g(held, "return_pct"), "0.91")
    money(g(held, "max_drawdown_pct"), "0.99")


# =====================================================================================================
# 9. No trades at all. Entry needs close > 100 and the price is 99 all week. 5 days.
# Account stays 100,000.00: return 0.00, drawdown 0.00, 0 trades, win rate and Sharpe None (no variation),
# warning too_few_trades. SPY: 249 shares cost 99,649.8, cash 350.2, flat 400 -> 99,950.2 -> -0.05 %.
# =====================================================================================================
def test_no_trades_at_all():
    ds = days(5)
    sp = spec(["AAA"], [cmp(F("close"), ">", V(100))], [{"rule": "max_holding_days", "value": 250}], 100, 1)
    r = run(sp, {"AAA": bars(ds, [99] * 5, [99] * 5)}, flat_spy(ds), ds)
    p = g(r, "in_sample")
    money(g(p, "return_pct"), "0.00")
    money(g(p, "max_drawdown_pct"), "0.00")
    assert count(g(p, "trades")) == 0 and g(p, "win_rate_pct") is None and g(p, "sharpe") is None
    money(g(g(p, "spy"), "return_pct"), "-0.05")
    assert has_warning(r, "too_few_trades") and not has_warning(r, "open_positions")
    money(g(g(r, "curve")[-1], 1), "100000.00")


# =====================================================================================================
# 10. Trap: a price known only tomorrow. Buy when close > sma2, sell when close < sma2.
# d1 close 104, sma2 = (100+104)/2 = 102 -> signal at d1's close. Fill is d2 open 105 x 1.0005 = 105.0525,
# shares floor(100,000/105.0525) = 951 (x951 = 99,904.9275). Not d1's open (103) and not d1's close (104).
# Run A and run B are the same up to d2's open and differ only after it (d2 close 90 vs 150, and later).
# The buy decision is made at d1 close, so both runs must buy the same shares at the same price on d2.
#   A closes 100 104 90 90 90, opens 100 103 105 92 90.  A: d2 sma2 97, 90<97 -> sell d3 open
#   B closes 100 104 150 100 100, opens 100 103 105 150 101.  B: d3 sma2 125, 100<125 -> sell d4 open
# =====================================================================================================
def test_future_prices_do_not_change_todays_order():
    ds = days(5)
    sp = spec(["AAA"], [cmp(F("close"), ">", I("sma", 2))], [cmp(F("close"), "<", I("sma", 2))], 100, 1)
    a = run(sp, {"AAA": bars(ds, [100, 103, 105, 92, 90], [100, 104, 90, 90, 90])}, flat_spy(ds), ds)
    b = run(sp, {"AAA": bars(ds, [100, 103, 105, 150, 101], [100, 104, 150, 100, 100])}, flat_spy(ds), ds)
    (ta,), (tb,) = g(a, "trades"), g(b, "trades")
    for t in (ta, tb):
        assert (g(t, "buy_date"), g(t, "shares")) == (ds[1 + 1], 951)
        money(g(t, "buy_price"), "105.0525")
    assert g(ta, "sell_date") == ds[3] and g(tb, "sell_date") == ds[4]
