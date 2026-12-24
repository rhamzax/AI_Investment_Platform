"""M1-15: positions still open on the last day. Every expected number is worked out by hand in the comments.
Buy price = open x 1.0005, sell price = open x 0.9995, whole shares. Open positions are valued at the raw last
close (nothing was sold, so no sell slippage) and are never counted in trades, win rate or returns."""
from routes import backtests
from test_backtest_by_hand import D1, SPY_CLOSE, SPY_OPEN, F, I, V, bars, cmp, days, flat_spy, money, run, spec
from test_strategy_describe import EXAMPLE, text

SMA_IN = [cmp(F("close"), ">", I("sma", 2))]
SMA_OUT = [cmp(F("close"), "<", I("sma", 2))]


# One position open at the end. Buy when close > 100, 10% stop loss. 6 days.
#   close 98 101 103 105 106 110 ; open 98 100 102 104 105 106
# d1 close 101: order. d2 open 102 x 1.0005 = 102.051. floor(100,000 / 102.051) = 979 (x980 = 100,010 too much).
# Stop level 102.051 x 0.9 = 91.85, never reached. Last close 110.
# return = 110 / 102.051 - 1 = 7.9490 / 102.051 = 0.077892 -> 7.79 % -> stored 0.0779
def test_one_position_open_at_the_end():
    ds = days(6)
    sp = spec(["AAA"], [cmp(F("close"), ">", V(100))], [{"rule": "stop_loss_pct", "value": 10.0}], 100, 1)
    r = run(sp, {"AAA": bars(ds, [98, 100, 102, 104, 105, 106], [98, 101, 103, 105, 106, 110])}, flat_spy(ds), ds)
    assert r.trades == () and r.in_sample.trades == 0 and r.held_out.trades == 0
    assert r.in_sample.win_rate_pct is None and r.held_out.win_rate_pct is None
    (o,) = r.open_positions
    assert (o.ticker, o.buy_date, o.shares) == ("AAA", ds[2], 979)
    money(o.buy_price, "102.0510")
    money(o.last_close, "110.0000")
    money(o.return_pct, "7.79")
    row = backtests.results_row(r)
    assert row["trades"] == [{"ticker": "AAA", "entry_date": ds[2].isoformat(), "exit_date": None,
                              "return": 0.0779, "reason": ""}]
    assert row["in_sample"]["trades"] == 0 and row["held_out"]["trades"] == 0


# One closed, one open. Buy close > sma2, sell close < sma2. 8 days, 8*30//100 = 2 held out, split d6.
#   close 100 102 104 98  99   103 105 106
#   sma2   -  101 103 101 98.5 101 104 105.5
#   open  100 101 104 100 97   100 104 105
# d1 102 > 101: buy d2 open 104 x 1.0005 = 104.052, 961 shares (x962 = 100,098.024 too much), cash 6.028.
# d3 98 < 101: sell d4 open 97 x 0.9995 = 96.9515. proceeds 961 x 96.9515 = 93,170.3915, cash 93,176.4195.
#   return 96.9515 / 104.052 - 1 = -7.1005 / 104.052 = -0.068240 -> -6.82 %.
# d4 99 > 98.5: target 100% of 93,176.4195. buy d5 open 100 x 1.0005 = 100.05.
#   floor(93,176.4195 / 100.05) = 931 (931 x 100.05 = 93,146.55; x932 = 93,246.60 too much).
# Never sold (d5..d7 all close > sma2). Last close 106: return 106 / 100.05 - 1 = 5.95 / 100.05 = 0.059470 -> 5.95 %.
# Trades: 1 closed, sold d4 (in sample). Win rate 0.00. Held out 0 trades.
def test_one_closed_and_one_open():
    ds = days(8)
    sp = spec(["AAA"], SMA_IN, SMA_OUT, 100, 1)
    a = bars(ds, [100, 101, 104, 100, 97, 100, 104, 105], [100, 102, 104, 98, 99, 103, 105, 106])
    r = run(sp, {"AAA": a}, flat_spy(ds), ds)
    (t,) = r.trades
    assert (t.buy_date, t.shares, t.sell_date) == (ds[2], 961, ds[4])
    money(t.return_pct, "-6.82")
    assert r.in_sample.trades == 1 and r.held_out.trades == 0
    money(r.in_sample.win_rate_pct, "0.00")
    (o,) = r.open_positions
    assert (o.ticker, o.buy_date, o.shares) == ("AAA", ds[5], 931)
    money(o.buy_price, "100.0500")
    money(o.last_close, "106.0000")
    money(o.return_pct, "5.95")
    row = backtests.results_row(r)
    assert row["trades"] == [
        {"ticker": "AAA", "entry_date": ds[2].isoformat(), "exit_date": ds[4].isoformat(), "return": -0.0682,
         "reason": "close < sma(2)"},
        {"ticker": "AAA", "entry_date": ds[5].isoformat(), "exit_date": None, "return": 0.0595, "reason": ""}]
    assert row["in_sample"]["trades"] == 1


# None open: the win-then-lose run from test_backtest_by_hand sells both trades by d9.
def test_none_open():
    sp = spec(["AAA"], SMA_IN, SMA_OUT, 100, 1)
    r = run(sp, {"AAA": bars(D1, [100, 101, 104, 105, 110, 106, 98, 100, 95, 92],
                             [100, 102, 104, 112, 106, 98, 99, 103, 90, 90])}, bars(D1, SPY_OPEN, SPY_CLOSE), D1)
    assert r.open_positions == () and len(r.trades) == 2
    row = backtests.results_row(r)
    assert len(row["trades"]) == 2 and all(t["exit_date"] for t in row["trades"])


def test_rules_text_says_position_for_one():
    assert "Hold at most 1 position at once." in text({**EXAMPLE, "max_positions": 1})
    assert "Hold at most 2 positions at once." in text({**EXAMPLE, "max_positions": 2})
