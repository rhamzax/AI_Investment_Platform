"""M1-23 task 2: the daily record. It must add up to the headline numbers it was run with, and
each schedule has one day checked by hand (numbers in the comments, worked out on paper)."""
import datetime
import json
import random
from decimal import Decimal as D
from pathlib import Path

import pytest

from backtest import run_backtest
from backtest.explain import day, details, ticker
from market import Bar
from strategy.signals import Signals
from test_m1_20 import AAA, bar, cmp, day as d, flat_spy, random_bars, series, spec

FIXTURES = Path(__file__).parent / "fixtures"
OUTCOMES = {"ordered", "no_room", "ranked_out", "already_waiting", "waiting_full", "waiting_no_bar",
            "zero_shares", "dropped_no_bar", "dropped_held", "dropped_full"}


def r2(x):
    return D(x).quantize(D("0.01"))  # half to even, from the exact binary value of the float


def check_adds_up(sp, bars, r):
    rec = r.record
    days, per = rec["days"], rec["tickers"]
    dates, names = days["dates"], days["tickers"]
    # Same input, same record, and it survives JSON.
    assert json.loads(json.dumps(rec)) == rec
    # Cash plus holdings is the account value every day (each held value rounded to cents).
    for i, held in enumerate(days["held"]):
        total = D(str(days["cash"][i])) + sum(D(str(h[5])) for h in held)
        assert abs(total - D(str(days["value"][i]))) <= D("0.005") * (len(held) + 2), dates[i]
    # Each weekly curve point is the day's value and SPY value.
    for when, strat, spy_v in r.curve:
        i = dates.index(when.isoformat())
        assert (D(str(days["value"][i])), D(str(days["spy"][i]))) == (strat, spy_v)
    # Fills give the listed trades, in order, and what is still held.
    open_buys, trades = {}, []
    for j, u, side, at, shares, raw, price, dec, reason, slip in days["fills"]:
        assert dec <= j and (dec < j or at == "close")  # decided before it fills, or the same day's close
        if side == "buy":
            open_buys[names[u]] = (dates[j], shares, price)
        else:
            bd, bs, bp = open_buys.pop(names[u])
            assert bs == shares
            trades.append((names[u], bd, shares, bp, dates[j], price, reason))
    assert trades == [(t.ticker, t.buy_date.isoformat(), t.shares, float(t.buy_price), t.sell_date.isoformat(),
                       float(t.sell_price), t.condition) for t in r.trades]
    assert sorted((t, b[1]) for t, b in open_buys.items()) == sorted((p.ticker, p.shares) for p in r.open_positions)
    assert sorted((names[h[0]], h[1]) for h in days["held"][-1]) == sorted((p.ticker, p.shares) for p in r.open_positions)
    # Slippage: the total is the headline, and each fill's share rounds to within a half cent.
    w = rec["workings"]
    assert D(str(w["slippage"]["paid"])) == r.slippage_paid
    assert abs(sum(D(str(f[9])) for f in days["fills"]) - r.slippage_paid) <= D("0.005") * (len(days["fills"]) + 1)
    # Every headline number rebuilds from the workings.
    for name, p in (("in_sample", r.in_sample), ("held_out", r.held_out)):
        wp = w[name]
        for got, ws in ((p, wp), (p.spy, wp["spy"])):
            assert r2(D(ws["return"]) * 100) == got.return_pct
            assert r2(D(ws["drawdown"]["fall"]) * 100) == got.max_drawdown_pct
            s = ws["sharpe"]
            assert got.sharpe == (None if s["value"] is None else
                                  r2(D(s["mean_daily"]) / D(s["sd_daily"]) * D(252).sqrt()))
        assert r2((D(wp["return"]) - D(wp["spy"]["return"])) * 100) == p.vs_spy_points
        assert (wp["trades"], wp["win_rate_pct"]) == (p.trades, None if p.win_rate_pct is None else float(p.win_rate_pct))
        if wp["trades"]:
            assert r2(D(wp["wins"]) * 100 / wp["trades"]) == p.win_rate_pct
    assert w["in_sample"]["end_value"] == w["held_out"]["start_value"] == days["value"][dates.index(days["split_date"]) - 1]
    assert w["held_out"]["end_value"] == days["value"][-1]
    assert r2(D(w["run"]["spy_return"]) * 100) == r.spy_return_pct
    assert r2((D(w["run"]["return"]) - D(w["run"]["spy_return"])) * 100) == r.vs_spy_points
    # entry(t) is the mask combined, for every ticker and every day it has a bar.
    for t in names:
        s = Signals(sp, bars[t])
        n_entry = len(sp.entry.conditions) if sp.entry else 0
        for i, m in enumerate(per[t]["mask"]):
            if m is None:
                assert dates[i] not in {b.date.isoformat() for b in bars[t]}
                continue
            bits = [m >> k & 1 for k in range(n_entry)]
            combined = True if sp.entry is None else all(bits) if sp.entry.all is not None else any(bits)
            assert combined == s.entry(s.index[datetime.date.fromisoformat(dates[i])])
    assert {x[3] for x in days["decisions"]} <= OUTCOMES


SCHEDULES = {
    "daily_after_close": dict(entry=cmp({"indicator": "rsi", "period": 3}, "<", {"value": 50}),
                              exit={"any": [{"rule": "stop_loss_pct", "value": 3}, {"rule": "gain_target_pct", "value": 4},
                                            {"rule": "max_holding_days", "value": 4},
                                            {"left": {"field": "close"}, "op": "crosses_above",
                                             "right": {"indicator": "sma", "period": 5, "times": 1.01}}]}),
    "overnight": dict(entry=cmp({"field": "open"}, ">", {"field": "close", "days_ago": 1, "times": 0.99})),
    "open_to_close": dict(entry=cmp({"field": "volume"}, ">", {"indicator": "sma", "of": "volume", "period": 3})),
}


@pytest.mark.parametrize("schedule", SCHEDULES)
def test_record_adds_up(schedule):
    rng = random.Random(schedule)
    for _ in range(4):
        universe = ("AAA", "BBB", "CCC")
        bars = {u: random_bars(rng, 120) for u in universe}
        spy = random_bars(rng, 120, skip_rate=0)
        sp = spec(schedule, universe=universe, sizing=10, max_positions=2,
                  rank_by=rng.choice([None, {"indicator": "rsi", "period": 3, "order": "lowest_first"}]),
                  **SCHEDULES[schedule])
        r = run_backtest(sp, bars, spy, d(10), d(119))
        assert r.trades, "the test must trade to check anything"
        check_adds_up(sp, bars, r)
        assert r == run_backtest(sp, bars, spy, d(10), d(119))


@pytest.mark.parametrize("schedule", SCHEDULES)
def test_record_never_reads_ahead(schedule):
    rng = random.Random(schedule + "ahead")
    universe = ("AAA", "BBB")
    bars = {u: random_bars(rng, 80) for u in universe}
    spy = random_bars(rng, 80, skip_rate=0)
    sp = spec(schedule, universe=universe, sizing=10, max_positions=1, **SCHEDULES[schedule])
    cut = 40
    changed = {u: [b if b.date <= d(cut) else Bar(b.date, b.open * 2, b.high * 2, b.low * 2, b.close * 2, b.volume * 3)
                   for b in v] for u, v in bars.items()}
    a = run_backtest(sp, bars, spy, d(0), d(79)).record
    b = run_backtest(sp, changed, spy, d(0), d(79)).record
    i = a["days"]["dates"].index(d(cut).isoformat())
    for k in ("value", "cash", "held"):
        assert a["days"][k][:i + 1] == b["days"][k][:i + 1]
    for k in ("fills", "decisions"):
        assert [x for x in a["days"][k] if x[0] <= i] == [x for x in b["days"][k] if x[0] <= i]
    for u in universe:
        assert a["tickers"][u]["mask"][:i + 1] == b["tickers"][u]["mask"][:i + 1]
        for key in a["tickers"][u]["values"]:
            assert a["tickers"][u]["values"][key][:i + 1] == b["tickers"][u]["values"][key][:i + 1]
    assert a["days"]["value"] != b["days"]["value"]  # the change did reach the later days


# ---------- one day each, by hand ----------

DAILY_AAA = [(10, 10), (10, 11), (12, 12), (12, 13), (13, 14), (15, 15), (16, 16), (16, 17), (17, 18), (19, 19)]


def daily_spec():
    return spec("daily_after_close", entry=cmp({"field": "close"}, ">", {"value": 10}),
                exit={"any": [{"rule": "max_holding_days", "value": 2}]})


def test_daily_days_by_hand():
    sp = daily_spec()
    r = run_backtest(sp, {"AAA": series(DAILY_AAA)}, flat_spy(10), d(0), d(9))
    check_adds_up(sp, {"AAA": series(DAILY_AAA)}, r)
    # d1 close 11 > 10: buy ordered. d2 open: 8329 at 12*1.0005 = 12.006 (99997.974), cash 2.026.
    # d4: held 2 bars, max_holding_days 2 holds, close 14: value 2.026 + 8329*14 = 116608.026.
    got = day(r.record, sp, d(4).isoformat())
    assert got["holdings"] == [{"ticker": "AAA", "shares": 8329, "close": 14.0, "value": 116606.0,
                                "buy_date": d(2).isoformat(), "buy_price": 12.006, "days_held": 2}]
    assert (got["cash"], got["strategy_value"], got["fills"]) == (2.03, 116608.03, [])
    assert got["decisions"] == [{"ticker": "AAA", "side": "sell", "outcome": "ordered", "rank": None,
                                 "fills_on": d(5).isoformat()}]
    assert got["conditions"] == [
        {"ticker": "AAA", "group": "entry", "held": True, "left": "close", "left_value": 14.0, "op": ">",
         "right": 10, "right_value": 10, "prev_left": None, "prev_right": None},
        {"ticker": "AAA", "group": "exit", "held": True, "rule": "max_holding_days", "limit": 2, "days_held": 2}]
    assert got["summary"] == "Ordered a sale of AAA for the next trading day."
    # d5 open 15: sell 8329 at 14.9925, slippage 8329*0.0075 = 62.4675. d5 close 15 > 10: buy ordered.
    got = day(r.record, sp, d(5).isoformat())
    assert got["fills"] == [{"ticker": "AAA", "side": "sell", "at": "open", "shares": 8329, "raw_price": 15.0,
                             "price": 14.9925, "slippage": 62.47, "decided": d(4).isoformat(),
                             "reason": "max_holding_days 2"}]
    assert got["decisions"] == [{"ticker": "AAA", "side": "buy", "outcome": "ordered", "rank": 1,
                                 "fills_on": d(6).isoformat()}]
    assert day(r.record, sp, d(2).isoformat())["fills"][0]["reason"] == "close > 10"  # decided at d1's close


def test_overnight_day_by_hand():
    sp = spec("overnight")
    r = run_backtest(sp, {"AAA": series(AAA)}, flat_spy(5), d(0), d(4))
    check_adds_up(sp, {"AAA": series(AAA)}, r)
    # From test_m1_20: d2 open sells 8329 at 13*0.9995 = 12.9935; d2 close buys 8325 at 12.006,
    # cash 8274.9375, value 8274.9375 + 8325*12 = 108174.9375.
    got = day(r.record, sp, d(2).isoformat())
    assert [(f["side"], f["at"], f["shares"], f["raw_price"], f["price"], f["decided"], f["reason"]) for f in got["fills"]] == [
        ("sell", "open", 8329, 13.0, 12.9935, d(1).isoformat(), "next_open"),
        ("buy", "close", 8325, 12.0, 12.006, d(1).isoformat(), None)]
    assert (got["cash"], got["strategy_value"]) == (8274.94, 108174.94)
    assert [(h["shares"], h["value"]) for h in got["holdings"]] == [(8325, 99900.0)]
    assert [(x["side"], x["outcome"]) for x in got["decisions"]] == [("sell", "ordered"), ("buy", "ordered")]
    assert got["conditions"] == [] and got["entry_rule"] is None


def test_overnight_missing_bar_waits_and_drops():
    sp = spec("overnight")
    r = run_backtest(sp, {"AAA": series(AAA, skip={2})}, flat_spy(5), d(0), d(4))
    check_adds_up(sp, {"AAA": series(AAA, skip={2})}, r)
    got = day(r.record, sp, d(2).isoformat())
    assert [(x["side"], x["outcome"]) for x in got["decisions"]] == [("sell", "waiting_no_bar"), ("buy", "dropped_no_bar")]
    assert got["fills"] == [] and got["holdings"][0]["close"] is None and got["holdings"][0]["days_held"] is None
    assert got["summary"] == "The sale of AAA waits: no price today. The buy of AAA was dropped: no price today."


def test_open_to_close_day_by_hand():
    sp = spec("open_to_close")
    r = run_backtest(sp, {"AAA": series(AAA)}, flat_spy(5), d(0), d(4))
    check_adds_up(sp, {"AAA": series(AAA)}, r)
    # From test_m1_20: d1 buys 9086 at 11*1.0005 = 11.0055 and sells them at 12*0.9995 = 11.994,
    # cash 108981.511 and nothing held. Slippage 9086*0.0055 = 49.973 and 9086*0.006 = 54.516.
    got = day(r.record, sp, d(1).isoformat())
    assert got["fills"] == [
        {"ticker": "AAA", "side": "buy", "at": "open", "shares": 9086, "raw_price": 11.0, "price": 11.0055,
         "slippage": 49.97, "decided": d(0).isoformat(), "reason": None},
        {"ticker": "AAA", "side": "sell", "at": "close", "shares": 9086, "raw_price": 12.0, "price": 11.994,
         "slippage": 54.52, "decided": d(1).isoformat(), "reason": "same_close"}]
    assert (got["cash"], got["strategy_value"], got["holdings"]) == (108981.51, 108981.51, [])
    assert got["summary"] == "Bought AAA at the open. Sold AAA at the close. Ordered a buy of AAA for the next trading day."


def test_slots_ranking_and_zero_shares():
    sp = spec("daily_after_close", universe=("AAA", "BBB"), sizing=10, max_positions=1,
              entry=cmp({"field": "close"}, ">", {"value": 10}), exit={"any": [{"rule": "max_holding_days", "value": 5}]})
    flat = series([(11, 11)] * 4)
    r = run_backtest(sp, {"AAA": flat, "BBB": flat}, flat_spy(4), d(0), d(3))
    # d0: both hold, one slot: AAA (listed first) ordered, BBB ranked out. d1: AAA held, BBB has no room.
    assert [(x["ticker"], x["outcome"], x["rank"]) for x in day(r.record, sp, d(0).isoformat())["decisions"]] == \
        [("AAA", "ordered", 1), ("BBB", "ranked_out", 2)]
    assert [(x["ticker"], x["outcome"]) for x in day(r.record, sp, d(1).isoformat())["decisions"]] == [("BBB", "no_room")]
    # 100000 buys no share at 200000.
    one = daily_spec()
    big = series([(200000, 200000)] * 4)
    r = run_backtest(one, {"AAA": big}, flat_spy(4), d(0), d(3))
    assert [x["outcome"] for x in day(r.record, one, d(1).isoformat())["decisions"]] == ["zero_shares", "ordered"]


def test_crosses_shows_yesterday_and_ticker_series():
    sp = SCHEDULES["daily_after_close"]
    s = spec("daily_after_close", **sp)
    rng = random.Random(5)
    bars = {"AAA": random_bars(rng, 60)}
    r = run_backtest(s, bars, random_bars(rng, 60, skip_rate=0), d(0), d(59))
    held_day = next(i for i, h in enumerate(r.record["days"]["held"]) if h and r.record["tickers"]["AAA"]["mask"][i] is not None)
    rows = day(r.record, s, r.record["days"]["dates"][held_day])["conditions"]
    cross = next(x for x in rows if x.get("op") == "crosses_above")
    vals = r.record["tickers"]["AAA"]["values"]
    assert cross["prev_left"] == vals["close[1 days ago]"][held_day]
    assert cross["prev_right"] == vals["1.01*sma(5)[1 days ago]"][held_day]
    stop = next(x for x in rows if x.get("rule") == "stop_loss_pct")
    assert stop["level"] == round(stop and float(D(str(r.record["days"]["held"][held_day][0][2])) * D("0.97")), 4)
    t = ticker(r.record, s, "AAA")
    assert set(t["lines"]) == {"1.01*sma(5)"} and set(t["panels"]) == {"rsi(3)"}
    assert t["levels"] == [{"panel": "rsi(3)", "value": 50, "label": "entry: rsi(3) < 50"}]
    assert len(t["markers"]) == len([f for f in r.record["days"]["fills"] if f[1] == 0])
    assert ticker(r.record, s, "ZZZ") is None and day(r.record, s, "2023-01-01") is None


# ---------- fixtures for the frontend ----------

def test_fixtures_match():
    """Small examples of the 3 responses. Written when missing (then this fails once: commit and rerun)."""
    sp = spec("daily_after_close", universe=("AAA", "BBB"), sizing=10, max_positions=1, **{
        k: v for k, v in SCHEDULES["daily_after_close"].items()})
    rng = random.Random(23)
    bars = {u: random_bars(rng, 30, skip_rate=0.05) for u in ("AAA", "BBB")}
    r = run_backtest(sp, bars, random_bars(rng, 30, skip_rate=0), d(5), d(29))
    first_sell = next(f for f in r.record["days"]["fills"] if f[2] == "sell")
    got = {"details": details(r.record, sp), "day": day(r.record, sp, r.record["days"]["dates"][first_sell[0]]),
           "ticker": ticker(r.record, sp, "AAA")}
    missing = []
    for name, body in got.items():
        path = FIXTURES / f"m1_23_{name}.json"
        if not path.exists():
            FIXTURES.mkdir(exist_ok=True)
            path.write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
            missing.append(path.name)
            continue
        assert json.loads(path.read_text(encoding="utf-8")) == body, name
    assert not missing, f"wrote {missing}; check them and rerun"
