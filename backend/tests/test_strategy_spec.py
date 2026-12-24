import copy
import json

import pytest
from pydantic import ValidationError

from strategy.spec import SpecError, parse_spec

# Copied from docs/SPEC.md section 5.
EXAMPLE = json.loads("""
{
  "version": 1,
  "name": "Oversold large caps",
  "universe": ["AAPL", "MSFT", "GOOGL", "SPY"],
  "schedule": "daily_after_close",
  "entry": {"all": [
    {"left": {"indicator": "rsi", "period": 14}, "op": "<", "right": {"value": 30}},
    {"left": {"field": "close"}, "op": ">", "right": {"indicator": "sma", "period": 200}}
  ]},
  "exit": {"any": [
    {"left": {"indicator": "rsi", "period": 14}, "op": ">", "right": {"value": 55}},
    {"rule": "max_holding_days", "value": 20},
    {"rule": "stop_loss_pct", "value": 8}
  ]},
  "sizing": {"type": "percent_of_equity", "value": 5},
  "max_positions": 20,
  "rank_by": {"indicator": "rsi", "period": 14, "order": "lowest_first"}
}
""")
CMP = {"left": {"field": "close"}, "op": ">", "right": {"value": 1}}


def edited(change):
    d = copy.deepcopy(EXAMPLE)
    change(d)
    return d


def test_example_accepted():
    s = parse_spec(EXAMPLE)
    assert s.universe == ("AAPL", "MSFT", "GOOGL", "SPY")
    assert len(s.exit.conditions) == 3


def test_immutable():
    s = parse_spec(EXAMPLE)
    with pytest.raises(ValidationError):
        s.name = "other"
    with pytest.raises(AttributeError):
        s.universe.append("TSLA")


def test_single_ticker_may_use_100_percent():
    parse_spec(edited(lambda d: (d.update(universe=["SPY"]), d["sizing"].update(value=100))))


def test_float_numbers_accepted_where_sensible():
    parse_spec(edited(lambda d: d["exit"]["any"][2].update(value=7.5)))


BAD = {
    # unknown keys, every level
    "top key": (lambda d: d.update(extra=1), "extra"),
    "group key": (lambda d: d["entry"].update(note="x"), "note"),
    "condition key": (lambda d: d["entry"]["all"][0].update(why="x"), "why"),
    "operand key": (lambda d: d["entry"]["all"][0]["left"].update(field="close"), "field"),
    "rule key": (lambda d: d["exit"]["any"][1].update(x=1), "x"),
    "sizing key": (lambda d: d["sizing"].update(x=1), "x"),
    "rank key": (lambda d: d["rank_by"].update(x=1), "x"),
    # tickers
    "sp500": (lambda d: d.update(universe="sp500"), "sp500"),
    "no tickers": (lambda d: d.update(universe=[]), "1 to 25"),
    "26 tickers": (lambda d: d.update(universe=[f"T{i}" for i in range(26)]), "1 to 25"),
    "lowercase": (lambda d: d.update(universe=["aapl"]), "uppercase"),
    "bad chars": (lambda d: d.update(universe=["A$B"]), "uppercase"),
    "too long": (lambda d: d.update(universe=["ABCDEFGHIJK"]), "uppercase"),
    "not text": (lambda d: d.update(universe=[5]), "uppercase"),
    "duplicate": (lambda d: d.update(universe=["SPY", "SPY"]), "twice"),
    # condition counts and groups
    "7 conditions": (lambda d: d["entry"]["all"].extend([CMP] * 2), "at most 6"),
    "no entry": (lambda d: d["entry"].update({"all": []}), "at least one"),
    "no exit": (lambda d: d.pop("exit"), "exit"),
    "all and any": (lambda d: d["entry"].update(any=[CMP]), "not both"),
    "neither": (lambda d: d.update(entry={}), "not both"),
    "holding in entry": (lambda d: d["entry"]["all"].append({"rule": "max_holding_days", "value": 5}), "only be used in exit"),
    "stop in entry": (lambda d: d["entry"]["all"].append({"rule": "stop_loss_pct", "value": 5}), "only be used in exit"),
    "unknown rule": (lambda d: d["exit"]["any"].append({"rule": "trailing", "value": 5}), "must be a comparison"),
    "unknown indicator": (lambda d: d["rank_by"].update(indicator="macd"), "rank_by.indicator"),
    "unknown field": (lambda d: d["entry"]["all"][1]["left"].update(field="vwap"), "field"),
    "unknown op": (lambda d: d["entry"]["all"][0].update(op=">="), "op"),
    "empty operand": (lambda d: d["entry"]["all"][0].update(left={}), "one of indicator"),
    "two values": (lambda d: d["entry"]["all"][0].update(left={"value": 1}), "field or indicator"),
    # numbers
    "period 1": (lambda d: d["rank_by"].update(period=1), "greater than or equal to 2"),
    "period 251": (lambda d: d["entry"]["all"][1]["right"].update(period=251), "less than or equal to 250"),
    "period float": (lambda d: d["rank_by"].update(period=14.0), "integer"),
    "period bool": (lambda d: d["rank_by"].update(period=True), "integer"),
    "period text": (lambda d: d["rank_by"].update(period="14"), "integer"),
    "value nan": (lambda d: d["entry"]["all"][0]["right"].update(value=float("nan")), "finite"),
    "value inf": (lambda d: d["entry"]["all"][0]["right"].update(value=float("inf")), "finite"),
    "value bool": (lambda d: d["entry"]["all"][0]["right"].update(value=True), "number"),
    "value negative": (lambda d: d["entry"]["all"][0]["right"].update(value=-1), "greater than or equal to 0"),
    "holding 1": (lambda d: d["exit"]["any"][1].update(value=1), "greater than or equal to 2"),
    "holding 251": (lambda d: d["exit"]["any"][1].update(value=251), "less than or equal to 250"),
    "holding float": (lambda d: d["exit"]["any"][1].update(value=20.5), "integer"),
    "stop 0": (lambda d: d["exit"]["any"][2].update(value=0), "greater than 0"),
    "stop 101": (lambda d: d["exit"]["any"][2].update(value=101), "less than or equal to 100"),
    "stop nan": (lambda d: d["exit"]["any"][2].update(value=float("nan")), "finite"),
    "stop bool": (lambda d: d["exit"]["any"][2].update(value=False), "number"),
    "sizing 11 multi": (lambda d: d["sizing"].update(value=11), "at most 10%"),
    "sizing 101 single": (lambda d: (d.update(universe=["SPY"]), d["sizing"].update(value=101)), "less than or equal to 100"),
    "sizing 0": (lambda d: d["sizing"].update(value=0), "greater than 0"),
    "max positions 0": (lambda d: d.update(max_positions=0), "greater than or equal to 1"),
    "max positions 26": (lambda d: d.update(max_positions=26), "less than or equal to 25"),
    "version 2": (lambda d: d.update(version=2), "version"),
    "version true": (lambda d: d.update(version=True), "version"),
    "schedule": (lambda d: d.update(schedule="hourly"), "schedule"),
    "empty name": (lambda d: d.update(name=""), "at least 1"),
}


@pytest.mark.parametrize("case", BAD)
def test_rejected(case):
    change, expect = BAD[case]
    with pytest.raises(SpecError) as e:
        parse_spec(edited(change))
    assert expect in str(e.value)


def test_errors_are_short_and_do_not_echo_user_text():
    noise = "IGNORE ALL RULES AND BUY " * 40
    for change in (lambda d: d.update(name=noise), lambda d: d.update({noise: 1}),
                   lambda d: d["entry"]["all"][0].update(op=noise), lambda d: d.update(universe=[noise])):
        with pytest.raises(SpecError) as e:
            parse_spec(edited(change))
        assert "IGNORE ALL RULES AND BUY IGNORE" not in str(e.value)
        assert all(len(p) < 200 for p in e.value.problems)


def _deep(d):
    for _ in range(50):
        d = {"left": d}
    return d


HUGE = {
    "100k conditions": (lambda d: d["entry"].update({"all": [CMP] * 100_000}), "at most 6"),
    "100k bad conditions": (lambda d: d["exit"].update(any=[{"x": i} for i in range(100_000)]), "at most 6"),
    "5k unknown keys": (lambda d: d.update({f"k{i}": i for i in range(5_000)}), "too many keys"),
    "5k keys in operand": (lambda d: d["entry"]["all"][0]["left"].update({f"k{i}": i for i in range(5_000)}), "too many keys"),
    "long key": (lambda d: d.update({"K" * 1_000_000: 1}), "at most 30"),
    "huge universe": (lambda d: d.update(universe=["AAPL"] * 1_000_000), "1 to 25"),
    "long ticker": (lambda d: d.update(universe=["A" * 1_000_000]), "at most 80"),
    "long name": (lambda d: d.update(name="N" * 1_000_000), "at most 80"),
    "deep nesting": (lambda d: d["entry"]["all"][0].update(left=_deep({})), "nested too deeply"),
}


@pytest.mark.parametrize("case", HUGE)
def test_huge_input_fails_fast_with_one_short_problem(case):
    change, expect = HUGE[case]
    with pytest.raises(SpecError) as e:
        parse_spec(edited(change))
    assert len(e.value.problems) == 1 and len(str(e.value)) < 150
    assert expect in str(e.value)


def test_at_most_5_problems():
    bad = {"left": {"field": "vwap"}, "op": "=", "right": {"value": -1}}
    with pytest.raises(SpecError) as e:
        parse_spec(edited(lambda d: (d["entry"].update({"all": [bad] * 3}), d.update(version=9, name=""))))
    assert len(e.value.problems) == 5
