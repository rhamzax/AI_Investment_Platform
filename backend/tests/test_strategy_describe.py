import copy
import json
import random

from strategy.describe import describe
from strategy.spec import parse_spec

# Copied from docs/SPEC.md section 5.
EXAMPLE = json.loads("""
{"version": 1, "name": "Oversold large caps", "universe": ["AAPL", "MSFT", "GOOGL", "SPY"],
 "schedule": "daily_after_close",
 "entry": {"all": [
   {"left": {"indicator": "rsi", "period": 14}, "op": "<", "right": {"value": 30}},
   {"left": {"field": "close"}, "op": ">", "right": {"indicator": "sma", "period": 200}}]},
 "exit": {"any": [
   {"left": {"indicator": "rsi", "period": 14}, "op": ">", "right": {"value": 55}},
   {"rule": "max_holding_days", "value": 20}, {"rule": "stop_loss_pct", "value": 8}]},
 "sizing": {"type": "percent_of_equity", "value": 5}, "max_positions": 20,
 "rank_by": {"indicator": "rsi", "period": 14, "order": "lowest_first"}}
""")


def text(d):
    return describe(parse_spec(d))


def test_example_in_plain_english():
    assert text(EXAMPLE) == (
        "Look at AAPL, MSFT, GOOGL, SPY once a day, after the market closes. "
        "Buy when RSI(14) of the closing price is below 30 and the closing price is above the 200-day average "
        "closing price. "
        "Sell when RSI(14) of the closing price is above 55, the position has been held for 20 days, "
        "or the position is down 8% from its purchase price. "
        "Put 5% of the account in each position. Hold at most 20 positions at once. "
        "If more stocks qualify than there is room for, rank them by RSI(14) of the closing price, lowest first.")


def test_indicators_name_the_closing_price_and_window_includes_today():
    for i in ("sma", "ema", "rsi", "highest", "lowest"):
        d = copy.deepcopy(EXAMPLE)
        d["entry"] = {"all": [{"left": {"indicator": i, "period": 20}, "op": ">", "right": {"field": "volume"}}]}
        t = text(d).split("Buy when ")[1].split(" is above")[0]
        assert "closing price" in t and "volume" not in t
        assert ("including today" in t) == (i in ("highest", "lowest"))


def test_name_is_not_in_the_text():
    renamed = {**EXAMPLE, "name": "Something else"}
    assert text(renamed) == text(EXAMPLE) and "Something else" not in text(renamed)


def test_every_operator_field_indicator_and_rule_has_words():
    seen = set()
    for op in ("<", ">", "crosses_above", "crosses_below"):
        for f in ("open", "high", "low", "close", "volume"):
            d = copy.deepcopy(EXAMPLE)
            d["entry"] = {"all": [{"left": {"field": f}, "op": op, "right": {"value": 1}}]}
            seen.add(text(d))
    for i in ("sma", "ema", "rsi", "highest", "lowest"):
        d = copy.deepcopy(EXAMPLE)
        d["entry"] = {"all": [{"left": {"indicator": i, "period": 20}, "op": ">", "right": {"value": 1}}]}
        seen.add(text(d))
    assert len(seen) == 25
    assert all("_" not in s and "{" not in s for s in seen)


def test_close_pairs_read_differently():
    def one(change):
        d = copy.deepcopy(EXAMPLE)
        change(d)
        return text(d)

    base = text(EXAMPLE)
    variants = [
        one(lambda d: d["entry"].update(any=d["entry"].pop("all"))),                  # all vs any
        one(lambda d: d.update(rank_by=None)),                                      # no rank
        one(lambda d: d["universe"].reverse()),                                     # ticker order
        one(lambda d: d["entry"]["all"].reverse()),                                 # condition order
        one(lambda d: d["entry"]["all"][0]["right"].update(value=30.5)),
        one(lambda d: d["entry"]["all"][0]["right"].update(value=30.25)),
        one(lambda d: d["exit"]["any"][1].update(value=21)),
        one(lambda d: d["rank_by"].update(order="highest_first")),
        one(lambda d: d.update(max_positions=19)),
    ]
    assert len({base, *variants}) == len(variants) + 1


def test_one_condition_all_and_any_differ():
    a = {**EXAMPLE, "entry": {"all": [EXAMPLE["entry"]["all"][0]]}}
    b = {**EXAMPLE, "entry": {"any": [EXAMPLE["entry"]["all"][0]]}}
    assert text(a) != text(b)


def test_numbers_have_no_exponent_or_trailing_zero():
    d = copy.deepcopy(EXAMPLE)
    d["entry"]["all"][0]["right"]["value"] = 1e-7
    d["exit"]["any"][0]["right"]["value"] = 1e12
    t = text(d)
    assert "0.0000001" in t and "1000000000000" in t and "e-" not in t and ".0 " not in t


# ---- many generated specs: different specs never read the same ----

TICKERS = ["SPY", "AAPL", "MSFT", "A", "BRK.B"]
PERIODS = [2, 5, 14, 200]
VALUES = [0, 1, 30, 30.5, 55, 0.1]
FIELDS = ["open", "high", "low", "close", "volume"]
INDS = ["sma", "ema", "rsi", "highest", "lowest"]


def operand(r, allow_value=True):
    k = r.choice(["field", "ind", "value"] if allow_value else ["field", "ind"])
    if k == "field":
        return {"field": r.choice(FIELDS)}
    if k == "ind":
        return {"indicator": r.choice(INDS), "period": r.choice(PERIODS)}
    return {"value": r.choice(VALUES)}


def comparison(r):
    left = operand(r)
    return {"left": left, "op": r.choice(["<", ">", "crosses_above", "crosses_below"]),
            "right": operand(r, allow_value="value" not in left)}


def group(r, n, exit_rules):
    conds = []
    for _ in range(n):
        k = r.random()
        if exit_rules and k < 0.25:
            conds.append({"rule": "max_holding_days", "value": r.choice(PERIODS)})
        elif exit_rules and k < 0.5:
            conds.append({"rule": "stop_loss_pct", "value": r.choice([1, 8, 8.5])})
        else:
            conds.append(comparison(r))
    return {r.choice(["all", "any"]): conds}


def random_spec(r):
    universe = r.sample(TICKERS, r.randint(1, 4))
    spec = {"version": 1, "name": "n", "universe": universe, "schedule": "daily_after_close",
            "entry": group(r, r.randint(1, 3), False), "exit": group(r, r.randint(1, 3), True),
            "sizing": {"type": "percent_of_equity", "value": r.choice([1, 5, 10] + ([100] if len(universe) == 1 else []))},
            "max_positions": r.choice([1, 5, 25])}
    if r.random() < 0.6:
        spec["rank_by"] = {"indicator": r.choice(INDS), "period": r.choice(PERIODS),
                           "order": r.choice(["lowest_first", "highest_first"])}
    return spec


def test_generated_specs_never_read_the_same():
    r = random.Random(1234)
    by_text, specs = {}, set()
    for _ in range(6000):
        s = parse_spec(random_spec(r))
        key = s.model_copy(update={"name": "n"}).model_dump_json()
        specs.add(key)
        assert by_text.setdefault(describe(s), key) == key
    assert len(specs) > 5000  # the sample really is varied
