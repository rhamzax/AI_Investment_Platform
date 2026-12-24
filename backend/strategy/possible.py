"""Entry and exit conditions that can never be true, found only from facts that always hold.

Facts used: on one bar low <= open, close <= high; every price, volume and indicator is >= 0;
RSI is at most 100; highest(f) is >= f on every day of its window and lowest(f) is <= it.
Anything that needs a guess about prices is not reported.
Not in parse_spec on purpose: strategies saved before this check must still load.
"""
from fractions import Fraction

from strategy.describe import _condition
from strategy.spec import Comparison, CorePositionSpec, FieldRef, Indicator, StrategySpec, Value

_PRICES = ("open", "high", "low", "close")
_MONOTONE = ("sma", "ema", "highest", "lowest")  # a bigger input series never gives a smaller result


def _geq(f: str, g: str) -> bool:
    """f >= g on the same bar, always."""
    return f == g or (f in _PRICES and g in _PRICES and (f == "high" or g == "low"))


def _k(o) -> Fraction:
    return o.times_fraction or Fraction(1)


def _of(o) -> str:
    return o.field if isinstance(o, FieldRef) else (o.of or "close")


def _days(o) -> tuple[int, int]:
    """First and last bar read, counted back from today."""
    d = o.days_ago or 0
    return (d, d + o.period - 1) if isinstance(o, Indicator) else (d, d)


def _lower(o) -> bool:
    """o >= k * of[j] on every day j of _days(o)."""
    return isinstance(o, FieldRef) or o.indicator == "highest"


def _upper(o) -> bool:
    return isinstance(o, FieldRef) or o.indicator == "lowest"


def _never_below(a, b) -> str | None:
    """Why a >= b always holds, or None when it may not."""
    if isinstance(b, Value):
        return "no price, volume or indicator is ever below 0" if b.value == 0 else None
    if isinstance(a, Value):
        if isinstance(b, Indicator) and b.indicator == "rsi" and a.fraction >= 100 * _k(b):
            return "RSI is never above 100"
        return None
    ka, kb = _k(a), _k(b)
    if ka < kb:
        return None
    same_kind = type(a) is type(b) and (isinstance(a, FieldRef) or (a.indicator, a.period) == (b.indicator, b.period))
    if same_kind and a.days_ago == b.days_ago and (
            _of(a) == _of(b) or (isinstance(a, Indicator) and a.indicator in _MONOTONE and _geq(_of(a), _of(b)))):
        return "both sides are the same number" if a == b else "one side is never smaller than the other"
    if isinstance(a, Indicator) and isinstance(b, Indicator) and a.indicator == b.indicator in ("highest", "lowest") \
            and _geq(_of(a), _of(b)):
        (a0, a1), (b0, b1) = _days(a), _days(b)
        inside = a0 <= b0 and b1 <= a1 if a.indicator == "highest" else b0 <= a0 and a1 <= b1
        if inside:
            return f"one {a.indicator} window contains the other"
    if _lower(a) and _upper(b) and _geq(_of(a), _of(b)):
        (a0, a1), (b0, b1) = _days(a), _days(b)
        if max(a0, b0) <= min(a1, b1):
            windows = [o for o in (a, b) if isinstance(o, Indicator)]
            if not windows:
                return f"a day's {_of(a)} is never below its {_of(b)}"
            if len(windows) == 2:
                return "the two windows share a day. Make them not overlap"
            w, f = windows[0], b if windows[0] is a else a
            return (f"the {w.indicator} {w.of or 'close'} includes that same day. "
                    f"Use days_ago {(f.days_ago or 0) + 1} on the {w.indicator}")
    return None


def _dead(c) -> str | None:
    if not isinstance(c, Comparison):
        return None  # max_holding_days, stop_loss_pct and gain_target_pct can all happen
    if c.op in ("<", "crosses_below"):
        return _never_below(c.left, c.right)  # both need left < right today
    return _never_below(c.right, c.left)


def problems(spec: StrategySpec) -> list[str]:
    """One sentence per condition that can never be true, or [] when nothing is wrong."""
    if isinstance(spec, CorePositionSpec):
        return []  # every allowed value can trigger a buy or a sell
    out = []
    for word, g in (("buy", spec.entry), ("sell", spec.exit)):
        if g is None:
            continue
        rules = {getattr(c, "rule", None) for c in g.conditions}
        if word == "sell" and g.all is not None and {"stop_loss_pct", "gain_target_pct"} <= rules:
            out.append("The sell rules stop_loss_pct and gain_target_pct can never both be true, because a position "
                       "cannot be up and down at once. Use \"any\" for the exit, so either one sells.")
        dead = [(c, r) for c in g.conditions if (r := _dead(c))]
        # An any group still works while one condition can happen, but a dead exit is worth fixing.
        if g.all is not None or len(dead) == len(g.conditions) or word == "sell":
            out += [f"The {word} condition '{_condition(c)}' can never be true, because {r}." for c, r in dead]
    return out
