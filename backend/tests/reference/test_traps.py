"""The traps named in M1-31 item 4, each tested directly against our engine (and the reference as a cross-check)."""
import random
from datetime import timedelta
from fractions import Fraction as F

import pytest

import harness
import sim

SCHEDULES = ("daily_after_close", "overnight", "open_to_close")


def spec_for(rng, tickers, schedule):
    for _ in range(200):
        s = harness.make_spec(rng, tickers)
        if s["schedule"] == schedule:
            return s
    raise AssertionError("generator never produced " + schedule)


def fills(res):
    r = res.record["days"]
    return [(f[0], r["tickers"][f[1]], f[2], f[3], f[4], f[5], f[6], f[7]) for f in r["fills"]]


def later_rows(rows, after, rng):
    """New random bars for every date after `after`; earlier bars are untouched. Bars may also appear or vanish."""
    head = [r for r in rows if r[0] <= after]
    tail_dates = [r[0] for r in rows if r[0] > after]
    return head + harness.make_rows(rng, tail_dates, level=rng.choice([40, 100, 300]), gap=0.1)


def world_with(seed, schedule, n=3):
    rng = random.Random(seed)
    tickers, bars, spy, start, end = harness.make_world(rng, n, n_days=100)
    return rng, spec_for(rng, tickers, schedule), bars, spy, start, end


# ---- 1. nothing after day t can change a decision on or before day t ----
@pytest.mark.parametrize("schedule", SCHEDULES)
def test_changing_prices_after_t_changes_nothing_up_to_t(schedule):
    checked = 0
    for seed in range(12):
        rng, spec, bars, spy, start, end = world_with(seed, schedule)
        days = [r[0] for r in spy if start <= r[0] <= end]
        ti = rng.randint(10, len(days) - 10)
        t = days[ti]
        bars2 = {k: later_rows(v, t, rng) for k, v in bars.items()}
        # SPY keeps its calendar (it defines the test days); only its prices change
        spy2 = [r for r in spy if r[0] <= t] + harness.make_rows(rng, [r[0] for r in spy if r[0] > t], gap=0)
        a = harness.run_ours(spec, bars, spy, start, end)
        b = harness.run_ours(spec, bars2, spy2, start, end)
        ra, rb = a.record["days"], b.record["days"]
        assert [f for f in fills(a) if f[0] <= ti] == [f for f in fills(b) if f[0] <= ti], (seed, schedule, spec)
        assert ra["value"][:ti + 1] == rb["value"][:ti + 1] and ra["cash"][:ti + 1] == rb["cash"][:ti + 1]
        assert [d for d in a.record["days"]["decisions"] if d[0] <= ti] == [d for d in b.record["days"]["decisions"] if d[0] <= ti], (seed, spec)
        checked += len([f for f in fills(a) if f[0] <= ti])
        ref_a, ref_b = harness.run_ref(spec, bars, spy, start, end), harness.run_ref(spec, bars2, spy2, start, end)
        assert ref_a["fills"][:sum(1 for f in ref_a["fills"] if f[0] <= t)] == [f for f in ref_b["fills"] if f[0] <= t]
    assert checked > 100


# ---- 2. a buy never uses that day's close unless the schedule says so ----
@pytest.mark.parametrize("schedule", SCHEDULES)
def test_buy_price_is_open_or_close_as_scheduled_and_close_of_fill_day_is_unseen(schedule):
    buys = 0
    for seed in range(12):
        rng, spec, bars, spy, start, end = world_with(seed, schedule)
        res = harness.run_ours(spec, bars, spy, start, end)
        rec = res.record["days"]
        for f in rec["fills"]:
            if f[2] == "buy":
                buys += 1
                assert f[3] == ("close" if schedule == "overnight" else "open")
                row = next(r for r in bars[rec["tickers"][f[1]]] if r[0].isoformat() == rec["dates"][f[0]])
                want = row[4] if schedule == "overnight" else row[1]
                assert F(str(f[5])) == want, (schedule, f)
                assert F(str(f[6])) == sim.rnd(want * sim.BUY, 4)
        # Move one day's close (and nothing else). Orders that fill on or before that day, at the open, must not change.
        days = rec["dates"]
        ti = rng.randint(10, len(days) - 10)
        moved = {}
        for k, rows in bars.items():
            moved[k] = [(r[0], r[1], max(r[2], r[4] + 1), r[3], r[4] + 1, r[5]) if r[0].isoformat() == days[ti] else r for r in rows]
        spy2 = [(r[0], r[1], max(r[2], r[4] + 1), r[3], r[4] + 1, r[5]) if r[0].isoformat() == days[ti] else r for r in spy]
        res2 = harness.run_ours(spec, moved, spy2, start, end)
        keep = (lambda f: f[0] <= ti) if schedule == "daily_after_close" else (
            (lambda f: f[0] < ti or (f[0] == ti and f[3] == "open")))
        assert [f for f in fills(res) if keep(f)] == [f for f in fills(res2) if keep(f)], (seed, schedule, spec)
    assert buys > 50


# ---- 3. stop and target on one day ----
def flat_world(days_n=30, price=100):
    dates = harness.weekdays(days_n)
    return dates, [(d, F(price), F(price), F(price), F(price), 1000) for d in dates]


def run_both(spec, rows_by_ticker, spy, start, end):
    d, ref, ours, note = harness.compare(spec, rows_by_ticker, spy, start, end)
    assert d is None, d
    return ref, ours


def test_stop_and_target_both_crossed_inside_one_day_but_close_between_means_no_exit():
    dates, rows = flat_world()
    rows[8] = (dates[8], F(100), F(130), F(70), F(100), 1000)  # high is past the target, low is past the stop
    spec = {"version": 1, "name": "x", "universe": ["A"], "schedule": "daily_after_close",
            "entry": {"all": [{"left": {"field": "close"}, "op": ">", "right": {"value": 50}}]},
            "exit": {"any": [{"rule": "stop_loss_pct", "value": 5}, {"rule": "gain_target_pct", "value": 5}]},
            "sizing": {"type": "percent_of_equity", "value": 100}, "max_positions": 1}
    ref, ours = run_both(spec, {"A": rows}, rows, dates[2], dates[-1])
    assert len(ours.trades) == 0 and len(ours.open_positions) == 1  # SPEC 6/M1-2: daily bars, the close decides


def test_two_exit_rules_true_on_the_same_close_sell_once():
    dates, rows = flat_world()
    rows[8] = (dates[8], F(100), F(100), F(80), F(80), 1000)  # a crash: stop and holding limit both hold
    rows[9:] = [(d, F(80), F(80), F(80), F(80), 1000) for d in dates[9:]]
    spec = {"version": 1, "name": "x", "universe": ["A"], "schedule": "daily_after_close",
            "entry": {"all": [{"left": {"field": "close"}, "op": ">", "right": {"value": 50}}]},
            "exit": {"any": [{"rule": "stop_loss_pct", "value": 5}, {"rule": "max_holding_days", "value": 5}]},
            "sizing": {"type": "percent_of_equity", "value": 100}, "max_positions": 1}
    ref, ours = run_both(spec, {"A": rows}, rows, dates[2], dates[-1])
    first = ours.trades[0]  # bought at day 3's open: day 8's close is both a 20% fall and the 5th day held
    assert first.sell_date == dates[9]  # decided at the close of day 8, fills at the next open
    assert len([t for t in ours.trades if t.buy_date == first.buy_date]) == 1


# ---- 4. a stock that starts trading mid-test ----
def test_stock_listed_mid_test_needs_its_own_history_before_any_signal():
    rng = random.Random(7)
    dates = harness.weekdays(140)
    a = harness.make_rows(rng, dates, gap=0)
    b = harness.make_rows(rng, dates, gap=0, begin=70)
    spec = {"version": 1, "name": "x", "universe": ["A", "B"], "schedule": "daily_after_close",
            "entry": {"all": [{"left": {"field": "close"}, "op": ">", "right": {"indicator": "sma", "period": 20}}]},
            "exit": {"any": [{"rule": "max_holding_days", "value": 3}]},
            "sizing": {"type": "percent_of_equity", "value": 10}, "max_positions": 2}
    spy = harness.make_rows(rng, dates, gap=0)
    ref, ours = run_both(spec, {"A": a, "B": b}, spy, dates[40], dates[-1])
    b_first_bar = b[0][0]
    b_buys = [t for t in ours.trades if t.ticker == "B"]
    assert b_buys, "B must trade"
    # 20 bars to build the average (bars 0..19), decided after bar 19's close, filled at bar 20's open
    assert min(t.buy_date for t in b_buys) >= b[20][0] > b_first_bar


# ---- 5. first and last day ----
@pytest.mark.parametrize("schedule", SCHEDULES)
def test_nothing_fills_on_day_one_and_nothing_decided_on_the_last_day_fills(schedule):
    for seed in range(10):
        rng, spec, bars, spy, start, end = world_with(seed, schedule)
        res = harness.run_ours(spec, bars, spy, start, end)
        n = len(res.record["days"]["dates"])
        for f in res.record["days"]["fills"]:
            assert f[0] >= 1, "a fill on the first day needs a decision from before it"
            if f[2] == "buy":  # a same-day sell of an open_to_close trade is 'decided' on its own day
                assert f[7] < n - 1 and f[7] < f[0], "an order decided on the last day was filled"


def test_overnight_buy_on_last_day_stays_open_and_is_not_a_trade():
    dates, rows = flat_world(25)
    spec = {"version": 1, "name": "x", "universe": ["A"], "schedule": "overnight",
            "sizing": {"type": "percent_of_equity", "value": 100}, "max_positions": 1}
    ref, ours = run_both(spec, {"A": rows}, rows, dates[3], dates[-1])
    assert len(ours.open_positions) == 1 and ours.open_positions[0].buy_date == dates[-1]
    assert all(t.sell_date != t.buy_date for t in ours.trades)
    sells = [f for f in ours.record["days"]["fills"] if f[2] == "sell"]
    assert len(sells) == len(ours.trades)


# ---- 6. slippage on every fill ----
@pytest.mark.parametrize("schedule", SCHEDULES)
def test_every_fill_has_slippage_and_the_total_matches(schedule):
    n_fills = 0
    for seed in range(10):
        rng, spec, bars, spy, start, end = world_with(seed, schedule)
        _, ref, res, _ = harness.compare(spec, bars, spy, start, end)  # ref = the reading that matched our fills
        for f in res.record["days"]["fills"]:
            n_fills += 1
            raw, price = F(str(f[5])), F(str(f[6]))
            assert price == sim.rnd(raw * (sim.BUY if f[2] == "buy" else sim.SELL), 4), f
        paid = sum(sh * (p - p / sim.BUY) if s == "buy" else sh * (p / sim.SELL - p) for _, _, s, sh, p in ref["fills"])
        assert F(str(res.slippage_paid)) == sim.rnd(paid, 2), (seed, schedule, res.slippage_paid, float(paid))
    assert n_fills > 15


# ---- 7. a stock split inside the test ----
def split_world(adjusted):
    dates = harness.weekdays(80)
    rows = []
    for i, d in enumerate(dates):
        base = 100 + (i % 7) - 3
        px = F(base) if (i >= 50 or adjusted is False) else F(base)
        if adjusted and i < 50:
            px = F(base, 2)           # earlier prices restated to the post-split scale
        if adjusted is False and i >= 50:
            px = F(base, 2)           # raw: the price just halves
        rows.append((dates[i], px, px, px, px, 1000))
    return dates, rows


def buy_and_hold():
    return {"version": 1, "name": "x", "universe": ["A"], "schedule": "daily_after_close",
            "entry": {"all": [{"left": {"field": "close"}, "op": ">", "right": {"value": 0}}]},
            "exit": {"any": [{"rule": "gain_target_pct", "value": 1000}]},
            "sizing": {"type": "percent_of_equity", "value": 100}, "max_positions": 1}


def test_split_adjusted_prices_do_not_move_the_account_and_raw_ones_look_like_a_crash():
    dates, adj = split_world(True)
    _, raw = split_world(False)
    r_adj, o_adj = run_both(buy_and_hold(), {"A": adj}, adj, dates[2], dates[-1])
    r_raw, o_raw = run_both(buy_and_hold(), {"A": raw}, raw, dates[2], dates[-1])
    v_adj = o_adj.record["days"]["value"]
    v_raw = o_raw.record["days"]["value"]
    i = 50 - 2
    assert v_adj[i] / v_adj[i - 1] > 0.9, "adjusted history: no jump at the split"
    # DOCUMENTED LIMIT: an unadjusted split is just a 50% price fall to the engine, and nothing warns about it.
    assert v_raw[i] / v_raw[i - 1] < 0.6
    assert "split" not in " ".join(o_raw.warnings).lower()


# ---- 8. money adds up every day ----
@pytest.mark.parametrize("schedule", SCHEDULES)
def test_value_is_cash_plus_holdings_and_cash_never_negative(schedule):
    for seed in range(10):
        rng, spec, bars, spy, start, end = world_with(seed, schedule)
        res = harness.run_ours(spec, bars, spy, start, end)
        rec = res.record["days"]
        for k in range(len(rec["dates"])):
            held = sum(F(str(h[5])) for h in rec["held"][k])
            assert rec["cash"][k] >= 0
            assert abs(F(str(rec["value"][k])) - F(str(rec["cash"][k])) - held) <= F(1, 100) * (len(rec["held"][k]) + 1)
        ref = harness.run_ref(spec, bars, spy, start, end)
        for k in range(1, len(ref["days"])):  # the reference's own books: cash moves only by fills
            moved = sum((p * sh if s == "sell" else -p * sh) for d, _, s, sh, p in ref["fills"] if d == ref["days"][k])
            assert ref["cash"][k] - ref["cash"][k - 1] == moved


# ---- 9. same spec and data twice ----
@pytest.mark.parametrize("schedule", SCHEDULES)
def test_same_input_twice_gives_the_same_answer(schedule):
    for seed in range(8):
        rng, spec, bars, spy, start, end = world_with(seed, schedule)
        a = harness.run_ours(spec, bars, spy, start, end)
        b = harness.run_ours(spec, dict(reversed(list(bars.items()))), spy, start, end)
        assert a == b and a.record == b.record


# ---- 10. SPY with missing days, tickers trading on days SPY did not ----
def test_calendar_is_spy_days_even_when_a_stock_has_extra_days():
    bad = []
    for seed in range(20):
        rng = random.Random(900 + seed)
        dates = harness.weekdays(110)
        spy = harness.make_rows(rng, dates, gap=0.08)
        tickers = ["A", "B"]
        bars = {t: harness.make_rows(rng, dates, gap=0.03) for t in tickers}
        spec = spec_for(rng, tickers, rng.choice(SCHEDULES))
        start = spy[30][0]
        d, ref, ours, note = harness.compare(spec, bars, spy, start, dates[-1])
        if d:
            bad.append((seed, d, spec))
    assert not bad, f"{len(bad)} of 20: {bad[0]}"


def test_the_comparison_notices_a_reference_that_is_wrong(monkeypatch):
    """A check on the check: with sell slippage removed from the reference, the harness must report a disagreement."""
    rng, spec, bars, spy, start, end = world_with(3, "daily_after_close")
    monkeypatch.setattr(sim, "SELL", F(1))
    d, _, _, note = harness.compare(spec, bars, spy, start, end)
    assert d is not None and note == "disagree"


# ---- 11. prices that do not move ----
@pytest.mark.parametrize("op,rhs", [("<", 30), (">", 70), (">", 40), ("<", 60)])
def test_flat_prices_rsi(op, rhs):
    dates, rows = flat_world(60)
    spec = {"version": 1, "name": "x", "universe": ["A"], "schedule": "daily_after_close",
            "entry": {"all": [{"left": {"indicator": "rsi", "period": 14}, "op": op, "right": {"value": rhs}}]},
            "exit": {"any": [{"rule": "max_holding_days", "value": 3}]},
            "sizing": {"type": "percent_of_equity", "value": 50}, "max_positions": 1}
    run_both(spec, {"A": rows}, rows, dates[20], dates[-1])


@pytest.mark.parametrize("op", ["crosses_above", "crosses_below"])
def test_equal_values_never_cross(op):
    dates, rows = flat_world(40)
    spec = {"version": 1, "name": "x", "universe": ["A"], "schedule": "daily_after_close",
            "entry": {"all": [{"left": {"field": "close"}, "op": op, "right": {"indicator": "sma", "period": 3}}]},
            "exit": {"any": [{"rule": "max_holding_days", "value": 3}]},
            "sizing": {"type": "percent_of_equity", "value": 50}, "max_positions": 1}
    ref, ours = run_both(spec, {"A": rows}, rows, dates[10], dates[-1])
    assert len(ours.trades) == 0 and not ours.open_positions


def test_cross_after_equality():
    """close equals the average (flat), then rises: that is a cross above. Then it falls back through: a cross below."""
    dates = harness.weekdays(40)
    closes = [100] * 15 + [110] + [100] * 5 + [90] + [100] * 18
    rows = [(d, F(c), F(c), F(c), F(c), 1000) for d, c in zip(dates, closes)]
    for op in ("crosses_above", "crosses_below"):
        spec = {"version": 1, "name": "x", "universe": ["A"], "schedule": "daily_after_close",
                "entry": {"all": [{"left": {"field": "close"}, "op": op, "right": {"indicator": "sma", "period": 3}}]},
                "exit": {"any": [{"rule": "max_holding_days", "value": 2}]},
                "sizing": {"type": "percent_of_equity", "value": 50}, "max_positions": 1}
        ref, ours = run_both(spec, {"A": rows}, rows, dates[5], dates[-1])
        assert len(ref["fills"]) > 0
