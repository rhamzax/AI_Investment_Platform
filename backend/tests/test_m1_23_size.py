"""M1-23: the daily record's JSON size and the run time for 1 and 25 tickers over 10 years.
Run with -s to see the numbers. Bars are random but shaped like real ones (weekdays, ~1.8% daily moves)."""
import datetime
import json
import random
import time
from decimal import Decimal as D

import pytest

from backtest import run_backtest
from market import Bar
from strategy.spec import parse_spec

D0 = datetime.date(2014, 1, 1)
WARMUP, DAYS = 300, 2515


def weekday_bars(rng, n):
    out, price, d = [], 100.0, D0
    while len(out) < n:
        d += datetime.timedelta(days=1)
        if d.weekday() >= 5:
            continue
        price = max(1.0, price * (1 + rng.gauss(0.0003, 0.018)))
        o, c = round(price * rng.uniform(0.99, 1.01), 2), round(price, 2)
        out.append(Bar(d, D(str(o)), D(str(round(max(o, c) * 1.005, 2))), D(str(round(min(o, c) * 0.995, 2))),
                       D(str(c)), rng.randint(10**5, 10**7)))
    return out


def bench_spec(schedule, universe):
    n = len(universe)
    d = {"version": 1, "name": "b", "universe": universe, "schedule": schedule,
         "sizing": {"type": "percent_of_equity", "value": 100 if n == 1 else 10}, "max_positions": min(n, 10)}
    if schedule == "daily_after_close":
        d["entry"] = {"all": [{"left": {"indicator": "rsi", "period": 14}, "op": "<", "right": {"value": 40}},
                              {"left": {"field": "close"}, "op": ">", "right": {"indicator": "sma", "period": 200}}]}
        d["exit"] = {"any": [{"rule": "stop_loss_pct", "value": 5}, {"rule": "max_holding_days", "value": 10},
                             {"left": {"indicator": "rsi", "period": 14}, "op": "crosses_above", "right": {"value": 70}}]}
    return parse_spec(d)


@pytest.mark.parametrize("schedule", ["daily_after_close", "overnight"])
@pytest.mark.parametrize("k", [1, 25])
def test_ten_year_record_size_and_time(schedule, k):
    rng = random.Random(k)
    universe = [f"T{i}" for i in range(k)]
    bars = {t: weekday_bars(rng, WARMUP + DAYS) for t in universe}
    spy = weekday_bars(rng, WARMUP + DAYS)
    t0 = time.perf_counter()
    r = run_backtest(bench_spec(schedule, universe), bars, spy, spy[WARMUP].date, spy[-1].date)
    elapsed = time.perf_counter() - t0
    rec = getattr(r, "record", None) or {}
    parts = {p: len(json.dumps(v, separators=(",", ":"))) for p, v in rec.items()}
    size = len(json.dumps(rec, separators=(",", ":"))) if rec else 0
    print(f"\n{schedule} {k} tickers: {elapsed:.2f}s, {len(r.trades)} trades, record {size / 1e6:.2f} MB {parts}")
    assert size < 10_000_000
    assert elapsed < 10
