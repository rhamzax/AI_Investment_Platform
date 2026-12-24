"""Reference vs our backtester on real daily bars from .company/prices.json (never committed; skipped when missing)."""
import json
from datetime import date
from fractions import Fraction as F
from pathlib import Path

import pytest

import harness

PRICES = Path(__file__).resolve().parents[3] / ".company" / "prices.json"
pytestmark = pytest.mark.skipif(not PRICES.exists(), reason=".company/prices.json is missing")


def load(first, last, names):
    raw = json.loads(PRICES.read_text())
    out = {}
    for t in names:
        rows = [(date.fromisoformat(r[0]), F(r[1]), F(r[2]), F(r[3]), F(r[4]), int(r[5])) for r in raw[t]
                if first <= date.fromisoformat(r[0]) <= last]
        out[t] = rows
    return out


def spec(schedule, universe, sizing=10, maxpos=3, entry=None, exit_=None, rank=None):
    s = {"version": 1, "name": "real", "universe": universe, "schedule": schedule,
         "sizing": {"type": "percent_of_equity", "value": sizing}, "max_positions": maxpos}
    if entry:
        s["entry"] = entry
    if exit_:
        s["exit"] = exit_
    if rank:
        s["rank_by"] = rank
    return s


RSI = {"indicator": "rsi", "period": 14}
CASES = {
    "rsi_dip_in_uptrend": spec(
        "daily_after_close", ["AAPL", "GOOGL", "MU", "NVDA", "SOXL", "TSLA"], maxpos=4,
        entry={"all": [{"left": RSI, "op": "<", "right": {"value": 45}},
                       {"left": {"field": "close"}, "op": ">", "right": {"indicator": "sma", "period": 20}}]},
        exit_={"any": [{"left": RSI, "op": ">", "right": {"value": 55}}, {"rule": "max_holding_days", "value": 20},
                       {"rule": "stop_loss_pct", "value": 8}]},
        rank={**RSI, "order": "lowest_first"}),
    "ema_cross_target": spec(
        "daily_after_close", ["AAPL", "GOOGL", "MU", "NVDA", "QQQ"], maxpos=3,
        entry={"all": [{"left": {"indicator": "ema", "period": 10}, "op": "crosses_above", "right": {"indicator": "sma", "period": 30}}]},
        exit_={"any": [{"rule": "gain_target_pct", "value": 6}, {"rule": "stop_loss_pct", "value": 4},
                       {"left": {"indicator": "ema", "period": 10}, "op": "crosses_below", "right": {"indicator": "sma", "period": 30}}]},
        rank={"indicator": "sma", "period": 5, "order": "highest_first"}),
    "breakout_20": spec(
        "daily_after_close", ["MU", "NVDA", "TSLA", "SOXL", "KORU"], maxpos=2, sizing=10,
        entry={"all": [{"left": {"field": "close"}, "op": ">", "right": {"indicator": "highest", "period": 20, "of": "high", "days_ago": 1}},
                       {"left": {"field": "volume"}, "op": ">", "right": {"indicator": "sma", "period": 20, "of": "volume", "times": 1.5}}]},
        exit_={"all": [{"left": {"field": "close"}, "op": "<", "right": {"indicator": "lowest", "period": 5, "of": "low", "days_ago": 1}}]}),
    "overnight_spy": spec("overnight", ["SPY"], sizing=100, maxpos=1),
    "overnight_ranked": spec("overnight", ["AAPL", "GOOGL", "MU", "NVDA", "TSLA"], maxpos=2,
                             entry={"any": [{"left": {"field": "close"}, "op": "<", "right": {"field": "close", "days_ago": 1, "times": 0.99}}]},
                             rank={**RSI, "order": "lowest_first"}),
    "open_to_close_gap_up": spec("open_to_close", ["AAPL", "GOOGL", "MU", "NVDA", "QQQ", "TSLA"], maxpos=3,
                                 entry={"all": [{"left": {"field": "open"}, "op": ">", "right": {"field": "close", "days_ago": 1, "times": 1.01}}]}),
    "open_to_close_daily": spec("open_to_close", ["SPY"], sizing=100, maxpos=1),
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_real_prices_agree(name):
    s = CASES[name]
    rows = load(date(2023, 7, 3), date(2024, 12, 31), s["universe"] + ["SPY"])  # about 130 days of warm-up, then 1 year
    d, ref, ours, note = harness.compare(s, {t: rows[t] for t in s["universe"]}, rows["SPY"], date(2024, 1, 2), date(2024, 12, 31))
    assert d is None, f"{name}: {d}"
    assert len(ref["trades"]) > 0 or name == "breakout_20", f"{name} made no trades, so it proved nothing"
    print(f"\n[real] {name}: {note}, {len(ref['trades'])} trades, final {float(ref['final_value']):.2f}")


def test_real_stock_that_starts_mid_test():
    """PLTR lists on 2020-09-30: the test starts before it exists."""
    s = spec("daily_after_close", ["AAPL", "PLTR"], maxpos=2, sizing=10,
             entry={"all": [{"left": {"field": "close"}, "op": ">", "right": {"indicator": "sma", "period": 20}}]},
             exit_={"any": [{"rule": "max_holding_days", "value": 10}]})
    rows = load(date(2020, 6, 1), date(2021, 3, 31), ["AAPL", "PLTR", "SPY"])
    d, ref, ours, note = harness.compare(s, {t: rows[t] for t in s["universe"]}, rows["SPY"], date(2020, 8, 3), date(2021, 3, 31))
    assert d is None, d
    first = min(t["buy_date"] for t in ref["trades"] if t["ticker"] == "PLTR")
    assert first > date(2020, 9, 30), "no PLTR trade before it has a price"
