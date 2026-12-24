"""M1-28 step 2: is a proposed spec exactly one change from the current one, and what is the change in words.

Written by code from the two specs. The agent's own words never reach `text` (they go in `reason`, separately).
"""
from dataclasses import dataclass
from typing import Literal

from strategy.describe import _condition  # shortcut: private helper, so the words match describe(). Make it public if a third file needs it.
from strategy.spec import StrategySpec

MAX_CHANGED_NUMBERS = 3


class DiffError(ValueError):
    """`reason_code` is one of the improve_rounds codes: stocks_changed, not_one_change, invalid."""

    def __init__(self, reason_code: Literal["stocks_changed", "not_one_change", "invalid"], message: str):
        self.reason_code = reason_code
        super().__init__(message)


@dataclass(frozen=True)
class Change:
    kind: Literal["added", "removed", "edited", "mode", "sizing", "max_positions", "rank_by"]
    where: Literal["entry", "exit"] | None  # only for conditions and mode
    numbers: int  # values that differ inside the changed unit
    adds_condition: bool  # the keep rule needs 4 of 4 stretches for these
    text: str


_SIDE = {"entry": "buy", "exit": "sell"}


def _key(model) -> str:
    return model.model_dump_json(exclude_none=True)


def _flat(model) -> dict:
    out = {}
    def walk(v, path):
        if isinstance(v, dict):
            for k, x in v.items():
                walk(x, f"{path}.{k}")
        else:
            out[path] = v
    walk(model.model_dump(exclude_none=True), "")
    return out


def _leaf_diffs(a, b) -> int | None:
    """How many values differ, or None when the two are built differently (a key is there in only one)."""
    fa, fb = _flat(a), _flat(b)
    if fa.keys() != fb.keys():
        return None
    return sum(fa[k] != fb[k] for k in fa)


def _conditions(spec: StrategySpec, where: str) -> tuple:
    g = getattr(spec, where)
    return g.conditions if g else ()


def _mode(spec: StrategySpec, where: str) -> str | None:
    g = getattr(spec, where)
    return None if g is None else ("all" if g.all is not None else "any")


def _rank_text(r) -> str:
    return f"{r.indicator}({r.period}), {r.order.replace('_', ' ')}"


def one_change(old: StrategySpec, new: StrategySpec) -> Change:
    """The one change from `old` to `new`, or raises DiffError. The stocks and the schedule must not move."""
    if old.universe != new.universe or old.schedule != new.schedule:
        raise DiffError("stocks_changed", "The stocks and the schedule must stay the same.")

    changes: list[Change] = []
    for where in ("entry", "exit"):
        olds, news = {}, {}
        for c in _conditions(old, where):
            olds.setdefault(_key(c), []).append(c)
        for c in _conditions(new, where):
            news.setdefault(_key(c), []).append(c)
        removed = [c for k, v in olds.items() for c in v[len(news.get(k, ())):]]
        added = [c for k, v in news.items() for c in v[len(olds.get(k, ())):]]
        side = _SIDE[where]
        # One removed and one added condition of the same build is one edit. Anything else is separate changes.
        if len(removed) == 1 and len(added) == 1 and (n := _leaf_diffs(removed[0], added[0])) is not None:
            changes.append(Change("edited", where, n, False,
                                  f"The {side} rule now says: {_condition(added[0])}. It said: {_condition(removed[0])}."))
        else:
            changes += [Change("removed", where, 0, False, f"Removed from the {side} rule: {_condition(c)}.") for c in removed]
            changes += [Change("added", where, 0, True, f"Added to the {side} rule: {_condition(c)}.") for c in added]
        om, nm = _mode(old, where), _mode(new, where)
        if om and nm and om != nm:
            word = {"all": "all of its conditions", "any": "any one of its conditions"}
            changes.append(Change("mode", where, 1, False, f"The {side} rule now needs {word[nm]}. It needed {word[om]}."))

    if old.sizing != new.sizing:
        changes.append(Change("sizing", None, _leaf_diffs(old.sizing, new.sizing) or 1, False,
                              f"Each position is now {new.sizing.value:g}% of equity. It was {old.sizing.value:g}%."))
    if old.max_positions != new.max_positions:
        changes.append(Change("max_positions", None, 1, False,
                              f"It now holds at most {new.max_positions} stocks at once. It held {old.max_positions}."))
    if old.rank_by != new.rank_by:
        if old.rank_by is None or new.rank_by is None:
            now = "no ranking" if new.rank_by is None else _rank_text(new.rank_by)
            was = "no ranking" if old.rank_by is None else _rank_text(old.rank_by)
            n = 1
        else:
            now, was, n = _rank_text(new.rank_by), _rank_text(old.rank_by), _leaf_diffs(old.rank_by, new.rank_by)
        changes.append(Change("rank_by", None, n, False, f"Ranking is now {now}. It was {was}."))

    if len(changes) != 1:
        raise DiffError("not_one_change", "No change was made." if not changes else "More than one thing was changed.")
    change = changes[0]
    if change.numbers > MAX_CHANGED_NUMBERS:
        raise DiffError("not_one_change", f"More than {MAX_CHANGED_NUMBERS} numbers were changed.")
    return change
