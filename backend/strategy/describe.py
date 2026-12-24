"""Plain-English rules for a StrategySpec. Written by code, never by an LLM, so the words always match the spec.

Every part of a spec that changes behaviour has its own words (the name is the only part left out),
so two different specs never read the same.
"""
from decimal import Decimal

from strategy.spec import (Comparison, FieldRef, Group, Indicator, MaxHoldingDays, StopLossPct, StrategySpec,
                           Value)

_FIELDS = {"open": "the opening price", "high": "the day's high", "low": "the day's low",
           "close": "the closing price", "volume": "the trading volume"}
_OPS = {"<": "is below", ">": "is above", "crosses_above": "crosses above", "crosses_below": "crosses below"}
_RANK = {"lowest_first": "lowest first", "highest_first": "highest first"}


def _num(x) -> str:
    # Decimal(str(float)) is the shortest exact form, so different numbers never print the same.
    s = format(Decimal(str(x)), "f")
    return s[:-2] if s.endswith(".0") else s


def _indicator(name: str, period: int) -> str:
    # Indicators only ever use the closing price, so every line says so.
    return {"sma": f"the {period}-day average closing price",
            "ema": f"the {period}-day exponential average closing price",
            "rsi": f"RSI({period}) of the closing price",
            "highest": f"the highest closing price of the last {period} days, including today",
            "lowest": f"the lowest closing price of the last {period} days, including today"}[name]


def _operand(o) -> str:
    if isinstance(o, Indicator):
        return _indicator(o.indicator, o.period)
    if isinstance(o, FieldRef):
        return _FIELDS[o.field]
    if isinstance(o, Value):
        return _num(o.value)
    raise TypeError("Unknown operand.")


def _condition(c) -> str:
    if isinstance(c, Comparison):
        return f"{_operand(c.left)} {_OPS[c.op]} {_operand(c.right)}"
    if isinstance(c, MaxHoldingDays):
        return f"the position has been held for {c.value} days"
    if isinstance(c, StopLossPct):
        return f"the position is down {_num(c.value)}% from its purchase price"
    raise TypeError("Unknown condition.")


def _group(g: Group) -> str:
    parts = [_condition(c) for c in g.conditions]
    word = "and" if g.all is not None else "or"
    if len(parts) == 1:
        # One condition would read the same under all and any, so any says so.
        return parts[0] if g.all is not None else f"any one of these is true: {parts[0]}"
    if len(parts) == 2:
        return f"{parts[0]} {word} {parts[1]}"
    return ", ".join(parts[:-1]) + f", {word} {parts[-1]}"


def describe(spec: StrategySpec) -> str:
    lines = [
        f"Look at {', '.join(spec.universe)} once a day, after the market closes.",
        f"Buy when {_group(spec.entry)}.",
        f"Sell when {_group(spec.exit)}.",
        f"Put {_num(spec.sizing.value)}% of the account in each position.",
        f"Hold at most {spec.max_positions} position{'' if spec.max_positions == 1 else 's'} at once.",
    ]
    r = spec.rank_by
    lines.append(
        "If more stocks qualify than there is room for, rank them by "
        f"{_indicator(r.indicator, r.period)}, {_RANK[r.order]}." if r else
        "If more stocks qualify than there is room for, take them in the order the tickers are listed.")
    return " ".join(lines)
