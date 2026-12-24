"""M1-22: a test that never bought anything says so, instead of blaming luck."""
from dataclasses import replace

from routes import backtests
from test_backtest_by_hand import F, V, bars, cmp, days, flat_spy, run, spec

TOO_FEW = "Fewer than 30 trades, so this result could be down to luck."
OPEN = "Some positions were still open when the test ended."


def test_never_bought_gets_the_new_warning_only():
    ds = days(6)
    sp = spec(["AAA"], [cmp(F("close"), "<", V(0))], [{"rule": "stop_loss_pct", "value": 10.0}], 100, 1)
    r = run(sp, {"AAA": bars(ds, [98, 100, 102, 104, 105, 106], [98, 101, 103, 105, 106, 110])}, flat_spy(ds), ds)
    assert r.trades == () and r.open_positions == () and "too_few_trades" in r.warnings
    assert backtests.results_row(r)["warnings"] == [backtests.NEVER_TRIGGERED]


def test_one_open_position_keeps_the_old_text():
    ds = days(6)
    sp = spec(["AAA"], [cmp(F("close"), ">", V(100))], [{"rule": "stop_loss_pct", "value": 10.0}], 100, 1)
    r = run(sp, {"AAA": bars(ds, [98, 100, 102, 104, 105, 106], [98, 101, 103, 105, 106, 110])}, flat_spy(ds), ds)
    assert r.trades == () and len(r.open_positions) == 1
    w = backtests.results_row(r)["warnings"]
    assert backtests.NEVER_TRIGGERED not in w and w == [TOO_FEW, OPEN]


def test_daily_trading_costs_text_and_other_warnings_unchanged():
    ds = days(6)
    sp = spec(["AAA"], [cmp(F("close"), "<", V(0))], [{"rule": "stop_loss_pct", "value": 10.0}], 100, 1)
    r = run(sp, {"AAA": bars(ds, [98, 100, 102, 104, 105, 106], [98, 101, 103, 105, 106, 110])}, flat_spy(ds), ds)
    r = replace(r, warnings=("daily_trading_costs", "open_positions"))
    assert backtests.results_row(r)["warnings"] == [
        "This trades every day. A cost of 0.05% on each buy and each sell adds up to about 22% a year.", OPEN]
