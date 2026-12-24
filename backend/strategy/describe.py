"""Plain-English rules for a StrategySpec. Written by code, never by an LLM, so the words always match the spec.

Every part of a spec that changes behaviour has its own words (the name is the only part left out),
so two different specs never read the same.
"""
from decimal import Decimal

from strategy.spec import (Comparison, CorePositionSpec, FieldRef, Group, Indicator, MaxHoldingDays, StopLossPct, StrategySpec,
                           GainTargetPct, Value)

_FIELDS = {"open": "the opening price", "high": "the day's high", "low": "the day's low",
           "close": "the closing price", "volume": "the trading volume"}
_OPS = {"<": "is below", ">": "is above", "crosses_above": "crosses above", "crosses_below": "crosses below"}
_RANK = {"lowest_first": "lowest first", "highest_first": "highest first"}


def _num(x) -> str:
    # Decimal(str(float)) is the shortest exact form, so different numbers never print the same.
    s = format(Decimal(str(x)), "f")
    return s[:-2] if s.endswith(".0") else s


_NOUNS = {"open": "opening price", "high": "daily high", "low": "daily low", "close": "closing price",
          "volume": "trading volume"}


def _indicator(name: str, period: int, of: str = "close", days_ago: int | None = None) -> str:
    # Every line names the field the indicator is computed on.
    n = _NOUNS[of]
    if name in ("highest", "lowest"):
        end = f"ending {_ago(days_ago)}" if days_ago else "including today"
        return f"the {name} {n} of the last {period} days, {end}"
    base = {"sma": f"the {period}-day average {n}", "ema": f"the {period}-day exponential average {n}",
            "rsi": f"RSI({period}) of the {n}"}[name]
    return f"{base} as of {_ago(days_ago)}" if days_ago else base


def _ago(n: int) -> str:
    return f"{n} trading day{'' if n == 1 else 's'} ago"


def _operand(o) -> str:
    if isinstance(o, Value):
        return _num(o.value)
    if isinstance(o, Indicator):
        s = _indicator(o.indicator, o.period, o.of or "close", o.days_ago)
    elif isinstance(o, FieldRef):
        s = _FIELDS[o.field] + (f" {_ago(o.days_ago)}" if o.days_ago else "")
    else:
        raise TypeError("Unknown operand.")
    return s if o.times is None else f"{_num(o.times)} times {s}"


def _condition(c) -> str:
    if isinstance(c, Comparison):
        return f"{_operand(c.left)} {_OPS[c.op]} {_operand(c.right)}"
    if isinstance(c, MaxHoldingDays):
        return f"the position has been held for {c.value} days"
    if isinstance(c, StopLossPct):
        return f"the position is down {_num(c.value)}% from its purchase price"
    if isinstance(c, GainTargetPct):
        return f"the position is up {_num(c.value)}% from its purchase price"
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


def _trading(spec: StrategySpec) -> list[str]:
    when = ("every trading day" if spec.entry is None
            else f"on each trading day that follows a close where {_group(spec.entry)}")
    tickers = ", ".join(spec.universe)
    if spec.schedule == "overnight":
        trade = f"Buy {tickers} at the close {when}, and sell at the next day's open."
    else:
        trade = f"Buy {tickers} at the open {when}, and sell at that same day's close. Nothing is held overnight."
    return ["Decide once a day, after the market closes, for the next trading day.", trade,
            "Each trade is decided using prices only up to the close of the day before it."]


def _money(x) -> str:
    s = f"{Decimal(str(x)):,.2f}"
    return "$" + s.removesuffix(".00")


def _core(spec: CorePositionSpec) -> str:
    b, m, t = _money(spec.base), _num(spec.m), spec.ticker
    return (f"Hold about {b} of {t}, with a {b} cash reserve. Each morning, using prices up to the day before: "
            f"buy at the balance price (base ÷ shares held) minus {_num(spec.buy_atr)} × ATR(14), "
            f"sell at the balance price plus {_num(spec.sell_atr)} × ATR(14). "
            f"Each order is about {m} × ATR% × {b}, smaller when the reserve is low. "
            "Half of each sale (less when the reserve is low) is taken out as income. Orders last one day.")


def describe(spec: StrategySpec | CorePositionSpec) -> str:
    if isinstance(spec, CorePositionSpec):
        return _core(spec)
    lines = [
        f"Look at {', '.join(spec.universe)} once a day, after the market closes.",
        f"Buy when {_group(spec.entry)}.",
        f"Sell when {_group(spec.exit)}.",
    ] if spec.schedule == "daily_after_close" else _trading(spec)
    lines += [
        f"Put {_num(spec.sizing.value)}% of the account in each position.",
        f"Hold at most {spec.max_positions} position{'' if spec.max_positions == 1 else 's'} at once.",
    ]
    r = spec.rank_by
    lines.append(
        "If more stocks qualify than there is room for, rank them by "
        f"{_indicator(r.indicator, r.period)}, {_RANK[r.order]}." if r else
        "If more stocks qualify than there is room for, take them in the order the tickers are listed.")
    return " ".join(lines)
