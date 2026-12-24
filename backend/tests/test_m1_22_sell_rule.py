"""M1-22 fix 2: a new daily_after_close idea needs a sell rule from the user. Fake LLM, no network."""
import json

from agents.strategist import SELL_QUESTION, Answer, Built, Questions, run_strategist
from test_m1_21_strategist import reply, spec
from test_strategist import FakeLLM

DROP = {"all": [{"left": {"field": "close"}, "op": "<", "right": {"field": "close", "days_ago": 1, "times": 0.95}}]}
ASK = {"kind": "questions", "questions": ["When should it sell?"]}


def daily(*exit_rules):
    return reply(spec(universe=["AAPL"], schedule="daily_after_close", entry=DROP, exit={"any": list(exit_rules)}))


SELL_7 = {"rule": "max_holding_days", "value": 5}
GAIN_50 = {"rule": "gain_target_pct", "value": 50}


def test_apple_idea_is_refused_then_our_own_question():
    llm = FakeLLM(daily(SELL_7), daily(SELL_7))
    res = run_strategist(llm, "Buy apple whenever it drops more than 5%")
    assert res.outcome == Questions(SELL_QUESTION) and len(llm.calls) == 2
    told = llm.calls[1][-1]["content"]
    assert "no sell rule" in told and '"questions"' in told


def test_apple_idea_model_asks_when_told():
    llm = FakeLLM(daily(SELL_7), ASK)
    res = run_strategist(llm, "Buy apple whenever it drops more than 5%")
    assert res.outcome == Questions(("When should it sell?",))


def test_koru_idea_is_accepted():
    llm = FakeLLM(daily(GAIN_50))
    res = run_strategist(llm, "Buying KORU anytime it drops 30% and selling it whenver we have a profit of 50%")
    assert isinstance(res.outcome, Built) and len(llm.calls) == 1


def test_overnight_idea_is_accepted():
    llm = FakeLLM(reply(spec(universe=["MU"], schedule="overnight")))
    assert isinstance(run_strategist(llm, "Buy Micron every day").outcome, Built)


def test_sell_when_it_recovers_is_accepted():
    llm = FakeLLM(daily({"left": {"field": "close"}, "op": ">", "right": {"indicator": "sma", "period": 20}}))
    assert isinstance(run_strategist(llm, "Buy apple when it drops 5%, sell when it recovers").outcome, Built)


def test_number_word_gain_is_accepted():
    llm = FakeLLM(daily({"rule": "gain_target_pct", "value": 10}))
    assert isinstance(run_strategist(llm, "Buy apple when it drops 5%, sell at a ten percent gain").outcome, Built)


def test_week_is_five_days():
    llm = FakeLLM(daily(SELL_7))
    assert isinstance(run_strategist(llm, "Buy apple when it drops 5% and hold for a week").outcome, Built)


def test_made_up_stop_beside_a_real_target_is_refused():
    made_up = {"rule": "stop_loss_pct", "value": 8}
    llm = FakeLLM(daily(GAIN_50, made_up), daily(GAIN_50))
    res = run_strategist(llm, "Buy KORU when it drops 30% and sell at a 50% gain")
    assert isinstance(res.outcome, Built) and len(llm.calls) == 2
    told = llm.calls[1][-1]["content"]
    assert "stop_loss_pct 8" in told and '"questions"' in told


def test_no_check_after_answers_or_for_a_change():
    llm = FakeLLM(daily(SELL_7))
    answers = [Answer(question="When should it sell?", answer="whenever")]
    assert isinstance(run_strategist(llm, "Buy apple whenever it drops more than 5%", answers=answers).outcome, Built)
    s = json.loads(daily(SELL_7)["spec"])
    from strategy.spec import parse_spec
    llm = FakeLLM(daily(SELL_7))
    assert isinstance(run_strategist(llm, "make it bigger", current_spec=parse_spec(s)).outcome, Built)
