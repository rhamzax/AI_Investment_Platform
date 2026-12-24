"""M1-21: the Strategist prompt teaches trading words. Fake LLM, no network."""
import json

from agents.prompts import STRATEGIST_SYSTEM_PROMPT as PROMPT
from agents.strategist import Answer, Built, Questions, _Input, _user_message, run_strategist
from strategy.spec import parse_spec
from test_strategist import FakeLLM

SIZING = {"type": "percent_of_equity", "value": 100}


def spec(**kw):
    return {"version": 1, "name": "T", "sizing": SIZING, "max_positions": 1, **kw}


def reply(s):
    return {"kind": "spec", "spec": json.dumps(s)}


def objects(text, start):
    """Every balanced {...} in text that begins with `start`."""
    out, i = [], text.find(start)
    while i != -1:
        depth, j = 0, i
        while True:
            depth += {"{": 1, "}": -1}.get(text[j], 0)
            j += 1
            if depth == 0:
                break
        out.append(text[i:j])
        i = text.find(start, j)
    return out


def test_every_json_piece_in_the_prompt_is_accepted():
    comparisons = objects(PROMPT, '{"left"')
    assert len(comparisons) == 3
    for c in comparisons:
        parse_spec(spec(universe=["SPY"], schedule="overnight", entry={"all": [json.loads(c)]}))
    example = json.loads(objects(PROMPT, '{"kind"')[0])
    assert example["kind"] == "spec"
    built = parse_spec(json.loads(example["spec"]))
    assert built.schedule == "overnight" and built.entry is None and built.exit is None


def test_prompt_teaches_the_new_words():
    for w in ("gain_target_pct", "days_ago", "times", '"of"', "open_to_close", "overnight", "unsupported",
              "stop loss", "number of days", "pre-market", "leverage", "P/E", "gap", "Swing trade"):
        assert w in PROMPT or w.lower() in PROMPT.lower(), w
    assert len(PROMPT) < 3500


def test_drops_5_percent_is_a_drop_rule_with_no_stop_loss():
    llm = FakeLLM(reply(spec(
        universe=["AAPL"], schedule="daily_after_close",
        entry={"all": [{"left": {"field": "close"}, "op": "<", "right": {"field": "close", "days_ago": 1, "times": 0.95}}]},
        exit={"any": [{"left": {"indicator": "rsi", "period": 14}, "op": ">", "right": {"value": 55}}]})))
    res = run_strategist(llm, "Buy apple whenever it drops more than 5%, sell when it recovers")
    assert isinstance(res.outcome, Built)
    right = res.outcome.spec.entry.conditions[0].right
    assert (right.days_ago, right.times) == (1, 0.95)
    assert "gain_target_pct" in llm.calls[0][0]["content"]


def test_micron_every_day_is_overnight_with_no_entry_or_exit():
    llm = FakeLLM(reply(spec(universe=["MU"], schedule="overnight")))
    res = run_strategist(llm, "Buy Micron everyday at close and sell it at the open everyday")
    assert isinstance(res.outcome, Built)
    assert res.outcome.spec.schedule == "overnight" and res.outcome.spec.entry is None and res.outcome.spec.exit is None


def test_koru_asks_the_span_then_builds_the_answer():
    ask = {"kind": "questions", "questions": ["Drops 30% in one day, or below its highest close of the last month or year?"]}
    llm = FakeLLM(ask)
    res = run_strategist(llm, "Buying KORU anytime it drops 30% and selling it whenver we have a profit of 50%")
    assert isinstance(res.outcome, Questions)
    built = spec(universe=["KORU"], schedule="daily_after_close",
                 entry={"all": [{"left": {"field": "close"}, "op": "<",
                                 "right": {"indicator": "highest", "period": 21, "times": 0.7}}]},
                 exit={"any": [{"rule": "gain_target_pct", "value": 50}]})
    llm = FakeLLM(reply(built))
    answers = [Answer(question="Drop over what span?", answer="Below its highest close of the last month")]
    res = run_strategist(llm, "Buying KORU anytime it drops 30%, sell at a 50% gain", answers=answers)
    assert isinstance(res.outcome, Built)
    assert res.outcome.spec.exit.conditions[0].value == 50


def test_current_spec_is_sent_without_null_keys():
    s = parse_spec(spec(universe=["SPY"], schedule="overnight"))
    msg = _user_message(_Input(request="change it", current_spec=s))
    assert "null" not in msg and "entry" not in msg and "rank_by" not in msg
