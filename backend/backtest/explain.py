"""M1-23: cut a stored daily record (BacktestResult.record) into the 3 route responses.
Every number is read from the record the engine wrote. Only labels, dates and fixed-template
sentences are added here; never an LLM, never a second calculation of a decision."""
from fractions import Fraction

from backtest import _describe, conditions, operand_key
from strategy.signals import exit_level
from strategy.spec import Comparison, FieldRef, Indicator, MaxHoldingDays, StrategySpec, Value


def details(record: dict, spec: StrategySpec) -> dict:
    """GET /backtests/{id}/details: the daily curves and the workings behind the headline numbers."""
    d = record["days"]
    out = {"dates": d["dates"], "strategy": d["value"], "spy": d["spy"], "tickers": d["tickers"],
           "split_date": d["split_date"], "max_positions": spec.max_positions, "workings": record["workings"]}
    if "QQQ" in d.get("benchmarks", {}):  # older records and runs without QQQ leave the key out
        out["qqq"] = d["benchmarks"]["QQQ"]
    return out


def _group(spec, k):
    n = len(spec.entry.conditions) if spec.entry else 0
    return "entry" if k < n else "exit"


def _entry_reason(spec, mask) -> str | None:
    """The entry conditions that made the entry hold, as the engine combines them."""
    if spec.entry is None:
        return None
    held = [c for k, c in enumerate(spec.entry.conditions) if mask >> k & 1]
    return " and ".join(map(_describe, held if spec.entry.all is not None else held[:1])) or None


def _side(x, values, i):
    return (x.value, x.value) if isinstance(x, Value) else (operand_key(x), values[operand_key(x)][i])


def _prev(x, values, i):
    if isinstance(x, Value):
        return x.value
    return values[operand_key(x.model_copy(update={"days_ago": (x.days_ago or 0) + 1}))][i]


def _names(xs):
    return ", ".join(xs[:-1]) + " and " + xs[-1] if len(xs) > 1 else xs[0]


def _summary(spec, fills, decisions) -> str:
    out = []
    for side, verb in (("buy", "Bought"), ("sell", "Sold")):
        done = [f"{f['ticker']} at the {f['at']}" for f in fills if f["side"] == side]
        if done:
            out.append(f"{verb} {_names(done)}.")
    by = {}
    for d in decisions:
        by.setdefault((d["side"], d["outcome"]), []).append(d["ticker"])
    text = {("buy", "ordered"): "Ordered a buy of {} for the next trading day.",
            ("sell", "ordered"): "Ordered a sale of {} for the next trading day.",
            ("buy", "no_room"): "{} met the entry rule, but no slot was free (" + str(spec.max_positions) + " at most).",
            ("buy", "ranked_out"): "{} met the entry rule, but ranked below the free slots.",
            ("buy", "already_waiting"): "{} met the entry rule, but already had an order waiting.",
            ("buy", "waiting_full"): "The buy of {} waits: no slot was free at the open.",
            ("buy", "waiting_no_bar"): "The buy of {} waits: no price today.",
            ("sell", "waiting_no_bar"): "The sale of {} waits: no price today.",
            ("buy", "zero_shares"): "The buy of {} was skipped: not enough money for one share.",
            ("buy", "dropped_no_bar"): "The buy of {} was dropped: no price today.",
            ("buy", "dropped_held"): "The buy of {} was dropped: it was still held.",
            ("buy", "dropped_full"): "The buy of {} was dropped: no slot was free."}
    for key, template in text.items():
        if key in by:
            out.append(template.format(_names(by[key])))
    return " ".join(out) or "No trade and no order today."


def day(record: dict, spec: StrategySpec, date: str) -> dict | None:
    """GET /backtests/{id}/days/{date}, or None when `date` (YYYY-MM-DD) is not a trading day in the test."""
    d, per = record["days"], record["tickers"]
    try:
        i = d["dates"].index(date)
    except ValueError:
        return None
    names, dates, conds = d["tickers"], d["dates"], conditions(spec)
    holdings = [{"ticker": names[u], "shares": sh, "close": per[names[u]]["close"][i], "value": value,
                 "buy_date": dates[b], "buy_price": bp, "days_held": bars}
                for u, sh, bp, b, bars, value in d["held"][i]]
    fills = [{"ticker": names[u], "side": side, "at": at, "shares": sh, "raw_price": raw, "price": price,
              "slippage": slip, "decided": dates[dec],
              "reason": reason if side == "sell" else _entry_reason(spec, per[names[u]]["mask"][dec])}
             for j, u, side, at, sh, raw, price, dec, reason, slip in d["fills"] if j == i]
    filled = {(names[u], side, dec): dates[j] for j, u, side, _, _, _, _, dec, _, _ in d["fills"] if dec == i}
    decisions = [{"ticker": names[u], "side": side, "outcome": outcome, "rank": rank,
                  "fills_on": filled.get((names[u], side, i)) if outcome == "ordered" else None}
                 for j, u, side, outcome, rank in d["decisions"] if j == i]
    held = {h["ticker"]: h for h in holdings}
    rows = []
    for t in names:
        mask, values = per[t]["mask"][i], per[t]["values"]
        if mask is None:
            continue  # no bar today, so nothing was decided for it
        for k, c in enumerate(conds):
            group = _group(spec, k)
            if group == "exit" and t not in held:
                continue
            row = {"ticker": t, "group": group, "held": bool(mask >> k & 1)}
            if isinstance(c, Comparison):
                (left, lv), (right, rv) = _side(c.left, values, i), _side(c.right, values, i)
                crosses = c.op.startswith("crosses")
                row.update(left=left, left_value=lv, op=c.op, right=right, right_value=rv,
                           prev_left=_prev(c.left, values, i) if crosses else None,
                           prev_right=_prev(c.right, values, i) if crosses else None)
            elif isinstance(c, MaxHoldingDays):
                row.update(rule=c.rule, limit=c.value, days_held=held[t]["days_held"])
            else:
                # Shown from the buy price rounded to 4 places; whether it sold comes from the engine's mask.
                row.update(rule=c.rule, limit=c.value, close=per[t]["close"][i],
                           level=round(float(exit_level(c, Fraction(str(held[t]["buy_price"])))), 4))
            rows.append(row)
    return {"date": date, "period": "held_out" if date >= d["split_date"] else "in_sample",
            "strategy_value": d["value"][i], "spy_value": d["spy"][i], "cash": d["cash"][i],
            "holdings": holdings, "fills": fills, "decisions": decisions,
            "entry_rule": None if spec.entry is None else "all" if spec.entry.all is not None else "any",
            "exit_rule": None if spec.exit is None else "all" if spec.exit.all is not None else "any",
            "conditions": rows, "summary": _summary(spec, fills, decisions)}


def _on_panel(x) -> bool:
    """rsi and volume have their own scale; everything else is drawn over the price."""
    return (isinstance(x, Indicator) and (x.indicator == "rsi" or x.of == "volume")) or \
        (isinstance(x, FieldRef) and x.field == "volume")


def ticker(record: dict, spec: StrategySpec, symbol: str) -> dict | None:
    """GET /backtests/{id}/tickers/{ticker}, or None when the ticker is not in the test."""
    d, per = record["days"], record["tickers"]
    if symbol not in per:
        return None
    values, lines, panels, levels = per[symbol]["values"], {}, {}, []
    for k, c in enumerate(conditions(spec)):
        if not isinstance(c, Comparison):
            continue
        for x, other in ((c.left, c.right), (c.right, c.left)):
            if not isinstance(x, Value):
                (panels if _on_panel(x) else lines)[operand_key(x)] = values[operand_key(x)]
            elif not isinstance(other, Value):
                levels.append({"panel": operand_key(other) if _on_panel(other) else "price", "value": x.value,
                               "label": f"{_group(spec, k)}: {_describe(c)}"})
    lines.pop("close", None)  # already the price line
    u = d["tickers"].index(symbol)
    return {"ticker": symbol, "dates": d["dates"], "close": per[symbol]["close"], "lines": lines, "panels": panels,
            "levels": levels,
            "markers": [{"date": d["dates"][j], "side": side, "at": at, "price": price}
                        for j, uu, side, at, _, _, price, _, _, _ in d["fills"] if uu == u]}
