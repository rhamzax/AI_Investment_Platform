"""M1-22: conditions that can never be true are refused, and nothing possible is."""
import datetime
import random
from decimal import Decimal

import pytest

from agents.strategist import Built, _judge
from market.base import Bar
from strategy.possible import problems
from strategy.signals import Columns, entry_signals
from strategy.spec import parse_spec


def _spec(entry, exit_=None, group="all"):
    return parse_spec({
        "version": 1, "name": "t", "universe": ["AAA"], "schedule": "daily_after_close",
        "entry": {group: entry}, "exit": {"any": exit_ or [{"rule": "max_holding_days", "value": 5}]},
        "sizing": {"type": "percent_of_equity", "value": 10}, "max_positions": 1})


CLOSE = {"field": "close"}
LOWEST2 = {"indicator": "lowest", "period": 2}


def test_the_reported_case():
    spec = _spec([{"left": CLOSE, "op": "<", "right": LOWEST2}])
    assert problems(spec) == [
        "The buy condition 'the closing price is below the lowest closing price of the last 2 days, including today' "
        "can never be true, because the lowest close includes that same day. Use days_ago 1 on the lowest."]


@pytest.mark.parametrize("cond", [
    {"left": CLOSE, "op": "<", "right": {**LOWEST2, "days_ago": 1}},
    {"left": CLOSE, "op": ">", "right": {"indicator": "highest", "period": 20, "of": "high", "days_ago": 1}},
    {"left": CLOSE, "op": "<", "right": {"indicator": "lowest", "period": 5, "of": "high"}},  # close may be below every high
    {"left": {"field": "high"}, "op": ">", "right": {"field": "low"}},
    {"left": {"field": "close"}, "op": "<", "right": {"field": "open"}},
    {"left": CLOSE, "op": "<", "right": {"field": "close", "days_ago": 1}},
    {"left": {"indicator": "rsi", "period": 14}, "op": "<", "right": {"value": 30}},
    {"left": {"indicator": "rsi", "period": 14}, "op": "crosses_above", "right": {"value": 99.9}},
    {"left": CLOSE, "op": "crosses_above", "right": {"indicator": "sma", "period": 20}},
    {"left": CLOSE, "op": ">", "right": {"field": "close", "times": 0.5}},
    {"left": {"field": "low", "times": 1.01}, "op": ">", "right": {"field": "high"}},  # a flat bar is not needed: 1% up
    {"left": {"indicator": "sma", "period": 5}, "op": ">", "right": {"indicator": "sma", "period": 5, "days_ago": 1}},
])
def test_possible_rules_are_not_reported(cond):
    assert problems(_spec([cond])) == []


@pytest.mark.parametrize("cond, why", [
    ({"left": {"field": "high"}, "op": "<", "right": {"field": "low"}}, "high is never below its low"),
    ({"left": CLOSE, "op": ">", "right": {"field": "high"}}, "high is never below its close"),
    ({"left": CLOSE, "op": ">", "right": {"indicator": "highest", "period": 3, "of": "high"}}, "highest high includes"),
    ({"left": {"field": "low", "days_ago": 2}, "op": "crosses_above",
      "right": {"indicator": "highest", "period": 3, "of": "low", "days_ago": 1}}, "Use days_ago 3"),
    ({"left": {"indicator": "rsi", "period": 14}, "op": ">", "right": {"value": 100}}, "RSI is never above 100"),
    ({"left": {"indicator": "rsi", "period": 14, "times": 0.5}, "op": ">", "right": {"value": 50}}, "RSI"),
    ({"left": {"field": "volume"}, "op": "crosses_below", "right": {"value": 0}}, "below 0"),
    ({"left": {"indicator": "sma", "period": 5}, "op": "<", "right": {"indicator": "sma", "period": 5}}, "same number"),
    ({"left": {"indicator": "ema", "period": 5, "of": "high"}, "op": "<", "right": {"indicator": "ema", "period": 5, "of": "low"}}, "never smaller"),
    ({"left": {"indicator": "highest", "period": 3}, "op": "<", "right": {"indicator": "lowest", "period": 3, "days_ago": 2}}, "share a day"),
    ({"left": {"indicator": "highest", "period": 5}, "op": "<", "right": {"indicator": "highest", "period": 2, "days_ago": 1}}, "contains"),
    ({"left": {"field": "close", "times": 2}, "op": "<", "right": CLOSE}, "never smaller"),
])
def test_impossible_rules_are_reported(cond, why):
    p = problems(_spec([cond]))
    assert len(p) == 1 and why in p[0], p


def test_groups():
    dead, alive = {"left": CLOSE, "op": "<", "right": LOWEST2}, {"left": CLOSE, "op": ">", "right": LOWEST2}
    assert len(problems(_spec([dead, alive], group="all"))) == 1
    assert problems(_spec([dead, alive], group="any")) == []
    assert len(problems(_spec([dead, dead], group="any"))) == 2
    # A dead condition in an any exit is listed, even though the stop can still sell.
    p = problems(_spec([alive], exit_=[{"rule": "stop_loss_pct", "value": 5}, dead]))
    assert len(p) == 1 and p[0].startswith("The sell condition")


def test_judge_sends_the_sentences_back():
    spec = _spec([{"left": CLOSE, "op": "<", "right": LOWEST2}]).model_dump(mode="json", exclude_none=True)
    out = _judge({"parsed": {"kind": "spec", "spec": spec}, "parsing_error": None}, False)
    assert isinstance(out, list) and "can never be true" in out[0]
    spec["entry"]["all"][0]["right"]["days_ago"] = 1
    assert isinstance(_judge({"parsed": {"kind": "spec", "spec": spec}, "parsing_error": None}, False), Built)


# ---- random: whatever is called impossible never fires on real-shaped bars ----

def _operand(r):
    k = r.choice([None, None, None, 0.5, 1.5, 2])
    o = ({"field": r.choice(["open", "high", "low", "close", "volume"])} if r.random() < 0.5 else
         {"indicator": r.choice(["sma", "ema", "rsi", "highest", "lowest"]), "period": r.randint(2, 4),
          "of": r.choice(["open", "high", "low", "close", "volume"])})
    if r.random() < 0.5:
        o["days_ago"] = r.randint(0, 3)
    if k:
        o["times"] = k
    return o


def _cond(r):
    left = _operand(r)
    right = {"value": r.choice([0, 0, 50, 100, 150, 3])} if r.random() < 0.25 else _operand(r)
    if r.random() < 0.15:
        right = dict(left, **({"times": r.choice([0.5, 2])} if r.random() < 0.5 else {}))
    if r.random() < 0.5:
        left, right = right, left
    if "value" in left and "value" in right:
        right = _operand(r)
    return {"left": left, "op": r.choice(["<", ">", "crosses_above", "crosses_below"]), "right": right}


def _bars(r, n):
    out, day = [], datetime.date(2020, 1, 1)
    for i in range(n):
        # Few distinct prices, so ties (flat bars, equal highs) happen often.
        lo = r.randint(1, 5)
        hi = lo + r.choice([0, 0, 1, 2])
        o, c = r.randint(lo, hi), r.randint(lo, hi)
        out.append(Bar(day + datetime.timedelta(days=i), Decimal(o), Decimal(hi), Decimal(lo), Decimal(c),
                       r.choice([0, 1, 2, 3])))
    return out


def test_random_impossible_specs_never_fire():
    r = random.Random(22)
    series = [Columns(_bars(r, 400)) for _ in range(5)]  # checked once and indicators cached, shared by every spec
    checked = 0
    for _ in range(4000):
        conds = [_cond(r) for _ in range(r.randint(1, 2))]
        try:
            spec = _spec(conds, group=r.choice(["all", "any"]))
        except ValueError:
            continue
        if not problems(spec):
            continue
        checked += 1
        for bars in series:
            assert not any(entry_signals(spec, bars)), spec
    assert checked > 300  # the test is not empty
