"""Random data, random valid specs, an adapter to our engine and the comparison. Test code only."""
import random
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction as F

from backtest import run_backtest
from market.base import Bar
from strategy.spec import parse_spec

import sim

IND = ("sma", "ema", "rsi", "highest", "lowest")
FIELDS = ("open", "high", "low", "close", "volume")


# ---------- data ----------
def weekdays(n, first=date(2022, 1, 3)):
    out, d = [], first
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def make_rows(rng, dates, level=100, flat=0.12, gap=0.04, begin=0):
    """Random walk in whole cents. Flat days repeat the price exactly. Some days are missing."""
    rows, px = [], rng.randint(level // 2, level * 2) * 100
    for i, d in enumerate(dates):
        if i < begin or rng.random() < gap:
            continue
        o = px if rng.random() < flat else max(100, px + rng.randint(-300, 300))
        c = o if rng.random() < flat else max(100, o + rng.randint(-400, 400))
        hi = max(o, c) + (0 if rng.random() < flat else rng.randint(0, 200))
        lo = min(o, c) - (0 if rng.random() < flat else rng.randint(0, 200))
        lo = max(lo, 50)
        rows.append((d, F(o, 100), F(hi, 100), F(lo, 100), F(c, 100), rng.randint(1000, 5000)))
        px = c
    return rows


def to_bars(rows):
    return [Bar(date=r[0], open=Decimal(r[1].numerator) / Decimal(r[1].denominator),
                high=Decimal(r[2].numerator) / Decimal(r[2].denominator),
                low=Decimal(r[3].numerator) / Decimal(r[3].denominator),
                close=Decimal(r[4].numerator) / Decimal(r[4].denominator), volume=r[5]) for r in rows]


def make_world(rng, n_tickers, n_days=120, warm=40, gap=0.04):
    dates = weekdays(n_days + warm)
    spy = make_rows(rng, dates, gap=0)  # SPY trades every day: these dates are the test calendar
    tickers = [f"T{k}" for k in range(n_tickers)]
    bars = {}
    for t in tickers:
        begin = rng.choice([0, 0, 0, warm + rng.randint(5, 60)])  # some start trading mid-test
        bars[t] = make_rows(rng, dates, gap=gap, begin=begin)
        if not bars[t]:
            bars[t] = make_rows(rng, dates, gap=0)
    return tickers, bars, spy, dates[warm], dates[-1]


# ---------- specs ----------
def operand(rng, big):
    kind = rng.random()
    if kind < 0.35:
        op = {"field": rng.choice(FIELDS[:4] if rng.random() < 0.85 else FIELDS)}
    else:
        op = {"indicator": rng.choice(IND), "period": rng.choice([2, 3, 5, 8, 14, 20] + ([40, 60] if big else []))}
        if rng.random() < 0.3:
            op["of"] = rng.choice(FIELDS)
    if rng.random() < 0.25:
        op["days_ago"] = rng.choice([0, 1, 1, 2, 5])
    if rng.random() < 0.2:
        op["times"] = rng.choice([0.95, 0.98, 1.0, 1.02, 1.05, 2.0, 0.5])
    return op


def condition(rng, big):
    left = operand(rng, big)
    scale = left.get("indicator") == "rsi"
    if rng.random() < 0.45:
        right = {"value": rng.choice([20, 30, 40, 50, 60, 70, 80]) if scale else round(rng.uniform(80, 130), 1)}
    else:
        right = operand(rng, big)
    return {"left": left, "op": rng.choice(["<", ">", "crosses_above", "crosses_below"]), "right": right}


def make_spec(rng, tickers, big=False):
    sched = rng.choice(["daily_after_close"] * 3 + ["overnight", "open_to_close"])
    universe = list(tickers)
    if rng.random() < 0.3:
        rng.shuffle(universe)  # Q16: listed out of alphabetical order
    spec = {"version": 1, "name": "x", "universe": universe, "schedule": sched}
    n_entry = rng.randint(1, 3)
    if sched == "daily_after_close":
        n_exit = rng.randint(1, 3)
        exit_ = []
        for _ in range(n_exit):
            r = rng.random()
            if r < 0.3:
                exit_.append({"rule": "max_holding_days", "value": rng.choice([2, 2, 3, 5, 10])})
            elif r < 0.5:
                exit_.append({"rule": "stop_loss_pct", "value": rng.choice([0.5, 1, 2, 3, 5, 10])})
            elif r < 0.7:
                exit_.append({"rule": "gain_target_pct", "value": rng.choice([0.5, 1, 2, 3, 5, 10])})
            else:
                exit_.append(condition(rng, big))
        spec["exit"] = {rng.choice(["any", "any", "all"]): exit_}
    elif rng.random() < 0.5:
        n_entry = 0
    if n_entry:
        spec["entry"] = {rng.choice(["all", "any"]): [condition(rng, big) for _ in range(n_entry)]}
    elif sched == "daily_after_close":
        spec["entry"] = {"all": [condition(rng, big)]}
    cap = 100 if len(tickers) == 1 else 10
    spec["sizing"] = {"type": "percent_of_equity", "value": rng.choice([x for x in (1, 2, 5, 10, 25, 50, 100) if x <= cap])}
    spec["max_positions"] = rng.randint(1, max(1, len(tickers)))
    if rng.random() < 0.5:
        spec["rank_by"] = {"indicator": rng.choice(IND), "period": rng.choice([2, 5, 14]),
                           "order": rng.choice(["lowest_first", "highest_first"])}
    return spec


# ---------- run both ----------
def run_ours(spec, bars, spy, start, end):
    ps = parse_spec(spec)
    return run_backtest(ps, {t: to_bars(r) for t, r in bars.items()}, to_bars(spy), start, end)


def run_ref(spec, bars, spy, start, end):
    return sim.simulate(spec, bars, spy, start, end)


def fx(x):
    """Decimal or number to Fraction, exactly."""
    return F(str(x)) if not isinstance(x, F) else x


def diff(ref, ours):
    """First difference between the reference result and ours, or None. Compares every trade, not only totals."""
    rec = ours.record["days"]
    days = [d.isoformat() for d in ref["days"]]
    if rec["dates"] != days:
        return f"calendar differs: {rec['dates'][:3]} vs {days[:3]}"
    # fills: every one, including buys still open at the end
    mine = [(rec["dates"][f[0]], rec["tickers"][f[1]], f[2], f[4], F(str(f[6]))) for f in rec["fills"]]
    want = [(d.isoformat(), t, side, sh, sim.rnd(p, 4)) for d, t, side, sh, p in ref["fills"]]
    # Sells in one phase have no order that matters (sorted by ticker). Buys keep their order: it decides who gets the cash.
    first = "buy" if ref["schedule"] == "open_to_close" else "sell"

    def norm(fs):
        return sorted(fs, key=lambda f: (f[0], f[2] != first, f[1] if f[2] == "sell" else ""))
    mine, want = norm(mine), norm(want)
    if mine != want:
        for k, (a, b) in enumerate(zip(want, mine)):
            if a != b:
                return f"fill {k}: reference {a} ours {b}"
        return f"fill count: reference {len(want)} ours {len(mine)}; extra {(want[len(mine):] or mine[len(want):])[:2]}"
    # trades: dates, shares, prices
    if len(ref["trades"]) != len(ours.trades):
        return f"trade count: reference {len(ref['trades'])} ours {len(ours.trades)}"
    mine_t = sorted(ours.trades, key=lambda t: (t.sell_date, t.ticker, t.buy_date))
    ref_t = sorted(ref["trades"], key=lambda t: (t["sell_date"], t["ticker"], t["buy_date"]))
    for k, (a, b) in enumerate(zip(ref_t, mine_t)):
        ra = (a["ticker"], a["buy_date"], a["shares"], sim.rnd(a["buy_price"], 4), a["sell_date"], sim.rnd(a["sell_price"], 4))
        rb = (b.ticker, b.buy_date, b.shares, fx(b.buy_price), b.sell_date, fx(b.sell_price))
        if ra != rb:
            return f"trade {k}: reference {ra} ours {rb}"
        why = a["reason"]
        if isinstance(why, str):
            if b.condition != why:
                return f"trade {k} reason: reference {why!r} ours {b.condition!r}"
        else:
            # Q6: the text format is ours to guess, so check what it must show: how many conditions, and rule or comparison.
            kind, idxs, conds = why
            segs = b.condition.split(" and ")
            is_rule = b.condition.startswith(("max_holding_days", "stop_loss_pct", "gain_target_pct"))
            if kind == "all":
                good = len(segs) == len(conds)
            else:
                good = len(segs) == 1 and is_rule == ("rule" in conds[idxs[0]])
            if not good:
                return f"trade {k} reason: reference {kind} of {conds} true {idxs}, ours {b.condition!r}"
    # money each day
    for k, (v, c, s) in enumerate(zip(ref["values"], ref["cash"], ref["spy_values"])):
        for name, want_x, got in (("value", v, rec["value"][k]), ("cash", c, rec["cash"][k]), ("spy", s, rec["spy"][k])):
            if sim.rnd(want_x, 2) != F(str(got)):
                return f"day {rec['dates'][k]} {name}: reference {float(want_x):.4f} ours {got}"
    # headline numbers
    for name, r, o, so in (("in_sample", ref["in_sample"], ours.in_sample, ref["spy_in_sample"]),
                           ("held_out", ref["held_out"], ours.held_out, ref["spy_held_out"])):
        if r is None:
            continue
        for key in ("return_pct", "max_drawdown_pct", "trades", "win_rate_pct", "sharpe"):
            g, w = getattr(o, key), r[key]
            if (None if g is None else F(str(g))) != w:
                return f"{name}.{key}: reference {w} ours {g}"
        for key, g in (("return_pct", o.spy.return_pct), ("max_drawdown_pct", o.spy.max_drawdown_pct), ("sharpe", o.spy.sharpe)):
            if (None if g is None else F(str(g))) != so[key]:
                return f"{name}.spy.{key}: reference {so[key]} ours {g}"
    if ref["split_date"] != ours.split_date:
        return f"split_date: reference {ref['split_date']} ours {ours.split_date}"
    return None


_FLAGS = ("hold_bars", "wait_blocks", "list_order")
ALTERNATIVES = tuple(frozenset(f for j, f in enumerate(_FLAGS) if m >> j & 1) for m in (1, 2, 4, 3, 5, 6, 7))


def compare(spec, bars, spy, start, end):
    """Returns (message or None, reference result, our result, note).
    A case that disagrees only under the primary reading but agrees under one named alternative reading of an
    unclear rule is reported through note (e.g. 'unclear:hold_bars') and message is None."""
    ours = run_ours(spec, bars, spy, start, end)
    ref = run_ref(spec, bars, spy, start, end)
    d = diff(ref, ours)
    if d is None:
        return None, ref, ours, "agree"
    for alt in ALTERNATIVES:
        alt_ref = sim.simulate(spec, bars, spy, start, end, alt)
        if diff(alt_ref, ours) is None:
            return None, alt_ref, ours, "unclear:" + "+".join(sorted(alt))
    return d, ref, ours, "disagree"
