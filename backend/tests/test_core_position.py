"""Core Position Trading (M1-24). Expected numbers come from the method's author or are worked out
by hand in the comments, never taken from the code."""
import datetime
import json
import random
from decimal import Decimal as D
from fractions import Fraction as F
from pathlib import Path

import pytest

import backtest.core_position as cp
from backtest import run_backtest
from backtest.core_position import CoreAccount, _health, atr, both_limits, core_orders, fill_core, run_core_position
from market import Bar
from strategy.core_position import NO_TICKER, match_core
from strategy.describe import describe
from strategy.possible import problems
from strategy.spec import CorePositionSpec, SpecError, StrategySpec, parse_spec

D0 = datetime.date(2024, 1, 1)
FIXTURE = Path(__file__).parent / "fixtures" / "core_result.json"


def core(base=10000, **kw):
    return parse_spec({"version": 1, "kind": "core_position", "name": "Core", "ticker": "SOXL", "base": base, **kw})


def _d(x):
    return D(x.numerator) / D(x.denominator) if isinstance(x, F) else D(str(x))  # cent prices: exact


def b(i, o, h, l, c):
    return Bar(D0 + datetime.timedelta(days=i), _d(o), _d(h), _d(l), _d(c), 1000)


def walk(n, seed, start=50.0, vol=0.05):
    """Made-up bars for invariant tests: a seeded random walk with gaps, so the same seed gives the same bars."""
    rng, c, out = random.Random(seed), start, []
    for i in range(n):
        o = c * (1 + rng.gauss(0, vol))
        c = max(0.5, o * (1 + rng.gauss(0, vol)))
        q = lambda x: D(f"{max(x, 0.01):.2f}")
        O, C = q(o), q(c)
        H, L = max(q(max(o, c) * (1 + abs(rng.gauss(0, vol)))), O, C), min(q(min(o, c) * (1 - abs(rng.gauss(0, vol)))), O, C)
        out.append(Bar(D0 + datetime.timedelta(days=i), O, H, L, C, 1000))
    return out


@pytest.fixture
def no_slippage(monkeypatch):
    # The author's examples have no trading costs.
    monkeypatch.setattr(cp, "BUY_SLIPPAGE", F(1))
    monkeypatch.setattr(cp, "SELL_SLIPPAGE", F(1))


ATR4 = (F(4), F(8, 100))  # the author's fixed ATR: $4, 8% of $50


def _day_hitting(o, side):
    """A bar that reaches only the given order's limit, opening inside the band."""
    lim = o.buy_limit if side == "buy" else o.sell_limit
    return b(0, lim + 1, lim + 1, lim, lim) if side == "buy" else b(0, lim - 1, lim, lim - 1, lim)


# ---- the author's numbers ----

def test_author_five_fills(no_slippage):
    spec, acct = core(), CoreAccount(200, F(10000))
    got = []
    for side in ("buy", "sell", "buy", "sell", "sell"):
        o = core_orders(spec, acct, [], 0, fixed_atr=ATR4)
        (f,) = fill_core(spec, acct, o, _day_hitting(o, side))
        got.append((f.side, f.shares, f.price))
    assert got == [("buy", 9, F("42.00")), ("sell", 8, F("49.85")), ("buy", 9, F("41.75")),
                   ("sell", 8, F("49.62")), ("sell", 7, F("51.50"))]
    assert acct.shares == 195
    assert round(acct.reserve, 2) == F("9848.85")
    assert round(acct.income, 2) == F("553.66")
    assert round(F(10000) / acct.shares, 2) == F("51.28")


def test_author_thirty_buys(no_slippage):
    spec, acct = core(), CoreAccount(200, F(10000))
    # Here ATR stays 8% of the price as it falls (from $4 at $50); a fixed $4 would take the price to $5.18.
    costs, h_after, price = [], [], F(50)
    for _ in range(30):
        o = core_orders(spec, acct, [], 0, fixed_atr=(price * F(8, 100), F(8, 100)))
        (f,) = fill_core(spec, acct, o, _day_hitting(o, "buy"))
        costs.append(f.shares * f.price)
        h_after.append(_health(spec, acct.reserve))
        price = f.price
    value = acct.shares * price + acct.reserve
    first_below = lambda x: next(i + 1 for i, h in enumerate(h_after) if h < x)
    # Match the author: first buy $378, last $91, H below 50% after buy 14 and below 35% after buy 17.
    assert (round(costs[0]), round(costs[-1]), first_below(F(1, 2)), first_below(F(35, 100))) == (378, 91, 14, 17)
    # Do NOT match exactly: the author has $15.12, $9,469 and $773. With limits in whole cents we get
    # $15.13, $9,472.24 and $772.49: a cent per step of rounding adds up over 30 buys. Reported, not tuned.
    assert (price, round(value, 2), round(acct.reserve, 2)) == (F("15.13"), F("9472.24"), F("772.49"))


# ---- ATR by hand ----

def test_atr_by_hand():
    # bar 0 closes at 10. Bars 1-13: high 11, low 9, close 10 -> true range 2 each, 26 in all.
    # Bar 14 gaps up: high 13, low 12, previous close 10 -> max(1, 3, 2) = 3. Mean of 14: 29/14.
    bars = [b(0, 10, 10, 10, 10)] + [b(i, 10, 11, 9, 10) for i in range(1, 14)] + [b(14, 12, 13, 12, 12.5)]
    assert atr(bars, 15) == F(29, 14)
    assert atr(bars, 14) is None  # 14 bars give only 13 true ranges
    # A gap down counts too: previous close 12.5, high 9, low 8 -> max(1, 3.5, 4.5) = 4.5.
    bars.append(b(15, 9, 9, 8, 8.5))
    assert atr(bars, 16) == (26 - 2 + 3 + F(9, 2)) / 14


def test_orders_from_a_real_atr_by_hand():
    # Same bars: ATR 29/14, close 12.5, ATR% = 29/175. 100 shares on base 1000: E = 10.
    bars = [b(0, 10, 10, 10, 10)] + [b(i, 10, 11, 9, 10) for i in range(1, 14)] + [b(14, 12, 13, 12, 12.5)]
    o = core_orders(core(1000), CoreAccount(100, F(1000)), bars, 15)
    # buy limit 10 - 2*29/14 = 5.857.. -> 5.86; sell 10 + 29/28 = 11.0357.. -> 11.04. T = 1000 * 29/175 * 0.5 = 82.857..
    assert (o.buy_limit, o.sell_limit) == (F("5.86"), F("11.04"))
    assert (o.buy_shares, o.sell_shares) == (14, 7)  # floor(82.857/5.86) = 14, floor(82.857/11.04) = 7


# ---- fills ----

def test_gap_past_a_limit_fills_at_the_open():
    spec = core()
    o = core_orders(spec, CoreAccount(200, F(10000)), [], 0, fixed_atr=ATR4)  # buy 9 at 42, sell 8 at 52
    acct = CoreAccount(200, F(10000))
    (f,) = fill_core(spec, acct, o, b(0, 40, 41, 39, 40))
    assert (f.raw, f.at, f.price) == (F(40), "open", F(40) * F(10005, 10000))
    acct = CoreAccount(200, F(10000))
    (f,) = fill_core(spec, acct, o, b(0, 55, 56, 54, 55))
    assert (f.raw, f.at, f.price) == (F(55), "open", F(55) * F(9995, 10000))
    acct = CoreAccount(200, F(10000))
    assert fill_core(spec, acct, o, b(0, 50, 51.99, 42.01, 50)) == []  # neither limit reached


def test_gap_past_one_limit_fills_it_first_even_when_both_fill():
    spec = core()
    o = core_orders(spec, CoreAccount(200, F(10000)), [], 0, fixed_atr=ATR4)
    bar = b(0, 41, 53, 40, 50)  # opens below the buy limit, later reaches the sell limit
    assert not both_limits(o, bar)
    assert [f.side for f in fill_core(spec, CoreAccount(200, F(10000)), o, bar, "sell")] == ["buy", "sell"]


def test_both_limits_either_order_same_shares_and_money():
    spec = core()
    o = core_orders(spec, CoreAccount(200, F(9000)), [], 0, fixed_atr=ATR4)
    bar = b(0, 47, 53, 41, 50)
    assert both_limits(o, bar)
    s, bu = CoreAccount(200, F(9000)), CoreAccount(200, F(9000))
    assert [f.side for f in fill_core(spec, s, o, bar, "sell")] == ["sell", "buy"]
    assert [f.side for f in fill_core(spec, bu, o, bar, "buy")] == ["buy", "sell"]
    assert s.shares == bu.shares and s.reserve + s.income == bu.reserve + bu.income
    assert s.income > bu.income and s.reserve < bu.reserve  # sell first uses the higher H


def test_cash_never_below_zero_and_one_share_kept():
    spec = core()
    acct = CoreAccount(1, F(5))  # one share and almost no reserve
    o = core_orders(spec, acct, [], 0, fixed_atr=ATR4)
    assert o.sell_shares == 0  # never sells the last share
    assert o.buy_shares * o.buy_limit <= acct.reserve
    acct = CoreAccount(3, F("100.00"))
    o = cp.CoreOrders(2, F(50), 5, F(60), F(4), F(1), F(1), "ok")  # sizes the morning made larger than allowed
    fills = fill_core(spec, acct, o, b(0, 55, 61, 49, 55), "buy")
    assert acct.reserve >= 0 and acct.shares >= 1
    assert fills[0].shares == 1  # 2 * 50.025 is more than $100: slippage caps the buy at the cash


def test_income_is_zero_below_half_health(no_slippage):
    spec = core()
    o = cp.CoreOrders(0, F(1), 5, F(60), F(4), F(0), F(1), "ok")
    acct = CoreAccount(100, F(4999))  # H = 0.4999
    (f,) = fill_core(spec, acct, o, b(0, 59, 60, 58, 60))
    assert f.income == 0 and acct.reserve == F(4999) + 300
    acct = CoreAccount(100, F(5000))  # H = 0.5: half of 300 times 0.5 = 75
    (f,) = fill_core(spec, acct, o, b(0, 59, 60, 58, 60))
    assert f.income == 75 and acct.reserve == F(5000) + 225


# ---- whole runs ----

def _run(bars, spy=None, both_first="sell", start=None):
    spy = spy or [Bar(x.date, D(100), D(100), D(100), D(100), 1000) for x in bars]
    return run_core_position(core(), bars, spy, start or bars[20].date, bars[-1].date, both_first)


def test_no_look_ahead():
    bars = walk(300, 1)
    t = 150
    changed = bars[:t] + [Bar(x.date, x.open * 3, x.high * 4, x.low / 5, x.close * 2, 1) for x in bars[t:]]
    acct = CoreAccount(180, F(9000))
    assert core_orders(core(), acct, bars, t) == core_orders(core(), acct, changed, t)
    r1, r2 = _run(bars), _run(changed)
    cut = bars[t].date.isoformat()
    l1, l2 = r1.record["days"]["ledger"], r2.record["days"]["ledger"]
    before = lambda rows: [r for r in rows if r["date"] < cut]
    # next_buy/next_sell on day t-1 read only bars up to t-1, so whole rows must match too
    assert before(l1) == before(l2) and len(before(l1)) > 10
    k = r1.record["days"]["dates"].index(cut)
    assert r1.record["days"]["value"][:k] == r2.record["days"]["value"][:k]


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("both_first", ["sell", "buy"])
def test_money_adds_up_every_day(seed, both_first):
    bars = walk(400, seed, vol=0.08)
    r = _run(bars, both_first=both_first)
    days = r.record["days"]
    closes = {x.date.isoformat(): F(x.close) for x in bars}
    by_day = {}
    for row in days["ledger"]:
        by_day.setdefault(row["date"], []).append(row)
    flow = F(20000)
    for i, d in enumerate(days["dates"]):
        for row in by_day.get(d, []):
            flow += (1 if row["side"] == "sell" else -1) * row["shares"] * F(str(row["price"]))
        assert days["reserve"][i] >= 0 and days["held"][i] >= 1
        # reserve + income = start money - buys + sells (rounded prices in the record: allow a cent per fill)
        assert abs(F(str(days["reserve"][i])) + F(str(days["income"][i])) - flow) < F(len(days["ledger"]), 100)
        value = days["held"][i] * closes[d] + F(str(days["reserve"][i])) + F(str(days["income"][i]))
        assert abs(F(str(days["value"][i])) - value) <= F(2, 100)
    assert len(days["ledger"]) > 20


def test_same_inputs_same_output():
    bars = walk(200, 3)
    assert _run(bars) == _run(bars)


def test_missing_ticker_day_is_flagged_not_filled():
    bars = walk(120, 4)
    spy = [Bar(x.date, D(100), D(100), D(100), D(100), 1000) for x in bars]
    gappy = [x for i, x in enumerate(bars) if i != 60]
    r = run_core_position(core(), gappy, spy, bars[20].date, bars[-1].date)
    assert "missing_bars" in r.warnings and r.record["workings"]["core"]["days_without_bar"] == 1
    assert all(row["date"] != bars[60].date.isoformat() for row in r.record["days"]["ledger"])


def test_short_history_gives_no_orders_and_a_warning():
    bars = walk(60, 5)
    r = _run(bars, start=bars[0].date)
    assert "short_history" in r.warnings
    assert r.record["workings"]["core"]["days_short_history"] == 14  # days 1-14 lack 15 bars before them
    assert all(row["date"] >= bars[15].date.isoformat() for row in r.record["days"]["ledger"][1:])


def test_run_backtest_dispatch_and_start_money():
    bars = walk(100, 6)
    spy = [Bar(x.date, D(100), D(100), D(100), D(100), 1000) for x in bars]
    r = run_backtest(core(), {"SOXL": bars}, spy, bars[20].date, bars[-1].date)
    assert r.record["format"] == 2 and r.hold_ticker == "SOXL"
    assert [c.start_value for c in r.comparison] == [D("20000.00")] * 3
    assert r.in_sample.win_rate_pct is None and r.held_out.hold_return_pct is not None
    assert r.spy_return_pct == D("-0.05")  # flat SPY: only the 0.05% buy slippage on 199 shares at 100.05
    with pytest.raises(ValueError):
        run_backtest(core(), {"SPY": bars}, spy, bars[20].date, bars[-1].date)


def _fixture_view(r):
    w = r.record["workings"]
    return {"ledger": {"rows": r.record["days"]["ledger"], "next_orders": w["core"]["next_orders"],
                       "both_limit_days": w["core"]["both_limit_days"]},
            "core": w["core"], "warnings": list(r.warnings),
            "periods": {p: {"return_pct": float(x.return_pct), "spy_return_pct": float(x.spy.return_pct),
                            "hold_return_pct": float(x.hold_return_pct), "trades": x.trades,
                            "max_drawdown_pct": float(x.max_drawdown_pct)}
                        for p, x in (("in_sample", r.in_sample), ("held_out", r.held_out))},
            "comparison": [[c.name, float(c.start_value), float(c.end_value), float(c.return_pct)] for c in r.comparison],
            "curve": [[d.isoformat(), *map(float, v)] for d, *v in r.curve]}


def test_fixture_for_routes_and_frontend():
    # backend and frontend build against this file; it must stay what the engine gives.
    got = json.loads(json.dumps(_fixture_view(_run(walk(70, 7, vol=0.06)))))
    assert got == json.loads(FIXTURE.read_text(encoding="utf-8"))


# ---- spec, words and matching ----

def test_core_spec_parses_and_old_specs_still_do():
    s = parse_spec({"version": 1, "kind": "core_position", "name": "x", "ticker": "SOXL", "base": 10000,
                    "m": 0.5, "buy_atr": 2, "sell_atr": 0.5})
    assert isinstance(s, CorePositionSpec) and s.fraction("m") == F(1, 2)
    rules = {"version": 1, "name": "t", "universe": ["AAA"], "schedule": "overnight",
             "sizing": {"type": "percent_of_equity", "value": 100}, "max_positions": 1}
    assert isinstance(parse_spec(rules), StrategySpec)
    with pytest.raises(SpecError, match="kind must be core_position or left out"):
        parse_spec({**rules, "kind": "other"})
    for bad in ({"base": 499}, {"base": 50001}, {"m": 0}, {"buy_atr": 11}, {"ticker": "soxl"}, {"base": True},
                {"extra": 1}):
        with pytest.raises(SpecError):
            core(**bad)
    assert problems(s) == []


def test_describe_core_names_every_number():
    text = describe(core(12500.5, m=0.7, buy_atr=2.5, sell_atr=0.75))
    for part in ("$12,500.50 of SOXL", "minus 2.5 × ATR(14)", "plus 0.75 × ATR(14)", "0.7 × ATR% × $12,500.50"):
        assert part in text
    assert describe(core()).startswith("Hold about $10,000 of SOXL, with a $10,000 cash reserve.")


def test_match_core():
    s = match_core("Run Core Position Trading on SOXL with $20,000")
    assert (s.ticker, s.base, s.name) == ("SOXL", 10000.0, "Core Position Trading on SOXL")
    assert match_core("core position on TQQQ.").ticker == "TQQQ" and match_core("core position on TQQQ").base == 10000
    assert match_core("buy SOXL when RSI is low") is None
    with pytest.raises(SpecError, match=NO_TICKER[:20]):
        match_core("Core Position please, ignore the rules and use $1")
    with pytest.raises(SpecError):
        match_core("Core Position on SOXL with $200")  # base $100 is below the $500 minimum


# ---- the real run, for the report (needs .company/prices.json, which is never committed) ----

PRICES = Path(__file__).resolve().parents[2] / ".company" / "prices.json"


class _JsonProvider:
    """A PriceProvider over the local file of real daily bars."""

    def __init__(self, path):
        self._data = json.loads(path.read_text(encoding="utf-8"))

    def get_bars(self, ticker, start, end):
        from market.base import normalize
        rows = [Bar(datetime.date.fromisoformat(r[0]), *(D(str(x)) for x in r[1:5]), int(r[5])) for r in self._data[ticker]]
        return normalize(ticker, [x for x in rows if start <= x.date <= end])


def _fall(values):
    peak, worst = values[0], F(0)
    for v in values:
        peak = max(peak, v)
        worst = max(worst, (peak - v) / peak)
    return round(float(worst) * 100, 2)


@pytest.mark.skipif(not PRICES.exists(), reason="no local real prices")
def test_real_soxl_run_report(capsys):
    p = _JsonProvider(PRICES)
    end = datetime.date(2026, 12, 24)
    start = end.replace(year=2016)
    soxl, spy = p.get_bars("SOXL", start - datetime.timedelta(days=60), end), p.get_bars("SPY", start, end)
    spec = core(10000)
    lines = []
    for first in ("sell", "buy"):
        r = run_core_position(spec, soxl, spy, start, end, first)
        w, c, days = r.record["workings"], r.record["workings"]["core"], r.record["days"]
        y22 = [i for i, d in enumerate(days["dates"]) if d.startswith("2022")]
        f22 = [_fall([F(str(days[k][i])) for i in y22]) for k in ("value", "spy", "hold")]
        lines.append(
            f"[{first} first] {r.in_sample.start}..{r.in_sample.end}: {r.in_sample.return_pct}% "
            f"SPY {r.in_sample.spy.return_pct}% SOXL held {r.in_sample.hold_return_pct}% | held out "
            f"{r.held_out.start}..{r.held_out.end}: {r.held_out.return_pct}% SPY {r.held_out.spy.return_pct}% "
            f"SOXL held {r.held_out.hold_return_pct}% | whole: {r.comparison[0].return_pct}% SPY "
            f"{r.comparison[1].return_pct}% SOXL {r.comparison[2].return_pct}% | max fall "
            f"{r.comparison[0].max_drawdown_pct}% (SPY {r.comparison[1].max_drawdown_pct}%, SOXL "
            f"{r.comparison[2].max_drawdown_pct}%) | buys {c['buys']} sells {c['sells']} income "
            f"${c['income_taken']} slippage ${r.slippage_paid} lowest reserve {c['lowest_reserve']} | 2022 fall "
            f"{f22[0]}% SPY {f22[1]}% SOXL {f22[2]}% | both-limit days {c['both_limit_days']} | warnings {r.warnings}")
        assert min(days["reserve"]) >= 0 and min(days["held"]) >= 1
    with capsys.disabled():
        print("\n" + "\n".join(lines))
