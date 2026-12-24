"""M1-22 fix 1: a stop loss and a gain target in an "all" exit can never both happen."""
from agents.prompts import STRATEGIST_SYSTEM_PROMPT
from agents.strategist import Built, run_strategist
from strategy.possible import problems
from strategy.spec import parse_spec
from test_m1_routes import ME, SPEC, client, db, make_version  # noqa: F401 (fixtures)
from test_strategist import FakeLLM

STOP, GAIN = {"rule": "stop_loss_pct", "value": 5}, {"rule": "gain_target_pct", "value": 10}
CLOSE = {"field": "close"}


def _spec(group, *exit_):
    return {**SPEC, "universe": ["AAPL"], "exit": {group: list(exit_)}}


def test_all_stop_and_gain_is_refused_any_is_fine():
    p = problems(parse_spec(_spec("all", GAIN, STOP)))
    assert len(p) == 1 and 'Use "any"' in p[0]
    assert problems(parse_spec(_spec("any", GAIN, STOP))) == []
    # one of them with a day count can both happen
    assert problems(parse_spec(_spec("all", STOP, {"rule": "max_holding_days", "value": 5}))) == []


def test_judge_refuses_then_accepts_the_corrected_reply():
    bad, good = {"kind": "spec", "spec": _spec("all", GAIN, STOP)}, {"kind": "spec", "spec": _spec("any", GAIN, STOP)}
    llm = FakeLLM(bad, good)
    res = run_strategist(llm, "Buy apple whenever it drops more than 5%, sell after a 10% gain or a 5% loss")
    assert isinstance(res.outcome, Built) and res.tries == 2
    assert "Use \"any\"" in llm.calls[1][-1]["content"]  # the model was told why


def test_prompt_is_short_and_mentions_any_and_spy():
    print("len(STRATEGIST_SYSTEM_PROMPT) =", len(STRATEGIST_SYSTEM_PROMPT))
    assert len(STRATEGIST_SYSTEM_PROMPT) < 3500
    assert 'Exits use "any"' in STRATEGIST_SYSTEM_PROMPT and "No stock named" in STRATEGIST_SYSTEM_PROMPT


def test_edit_that_makes_a_rule_impossible_gives_422(client, db):
    spec = {**SPEC, "entry": {"all": [{"left": CLOSE, "op": "<",
                                       "right": {"indicator": "lowest", "period": 2, "days_ago": 1}}]}}
    v = make_version(db, spec=spec)
    r = client.post(f"/strategies/{v['strategy_id']}/versions",
                    json={"base_version": 1, "path": "/entry/all/0/right/days_ago", "value": 0})
    assert r.status_code == 422 and "can never be true" in r.json()["detail"]
    assert len(db.tables["strategy_versions"]) == 1
