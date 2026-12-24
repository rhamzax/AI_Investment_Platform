"""M1-18 fix 1: a capped reply, an idea kept after a timeout, and no stored history with a hole. No network."""
from decimal import Decimal as D

from agents import strategist as agent
from agents.llm import PRICES, price_for
from agents.strategist import BUSY_MESSAGE, MODEL_ERROR_MESSAGE, Failed, run_strategist
from routes import strategist
from strategy.spec import parse_spec
from test_m1_16 import FakeTable, START, END, Busy, Counting, models, new  # noqa: F401 (models: autouse fixture)
from test_m1_routes import ME, SPEC, client, db  # noqa: F401 (fixtures)
from test_strategist import FakeLLM, GOOD, RESULTS


# ---- the reservation ----

def test_longest_input_and_capped_output_fit_in_the_default_reservation():
    worst = price_for("google_genai:not-in-the-table")  # the highest input and output price in PRICES
    assert worst.input_per_mtok == max(p.input_per_mtok for p in PRICES.values())
    answers = tuple(agent.Answer(question="?" * 200, answer="&" * 300) for _ in range(2))  # "&" grows 5x when escaped
    inp = agent._Input(request="&" * 1000, answers=answers, current_spec=parse_spec(SPEC), in_sample=RESULTS)
    chars = len(agent.STRATEGIST_SYSTEM_PROMPT) + len(agent._user_message(inp))
    tokens = chars // 4 + 1  # the usual 4 characters a token. At 3 the total is over 5 cents: the margin is thin, see the report
    cents = (tokens * worst.input_per_mtok + agent.MAX_OUTPUT_TOKENS * worst.output_per_mtok) / 10_000
    assert agent.MAX_OUTPUT_TOKENS == 5000 and cents <= strategist.reserve_cents() == D(5)


def test_reservation_no_longer_scales_with_the_fallback(monkeypatch):
    monkeypatch.setenv("STRATEGIST_FALLBACK_MODEL", "google_genai:unknown")
    assert strategist.reserve_cents() == D(5)


def test_both_models_are_built_with_the_output_limit(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-key")  # builds the real class, makes no call
    assert agent.get_strategist_llm().max_output_tokens == agent.MAX_OUTPUT_TOKENS
    assert agent.get_strategist_fallback_llm().max_output_tokens == agent.MAX_OUTPUT_TOKENS


# ---- a timeout may have been billed ----

def test_a_timeout_is_not_busy():
    res = run_strategist(FakeLLM(TimeoutError("timed out")), "idea")
    assert res.outcome == Failed("model_error", MODEL_ERROR_MESSAGE)


def test_a_timeout_then_a_refusal_is_not_busy():
    res = run_strategist(FakeLLM(TimeoutError("x")), "idea", fallback_llm=FakeLLM(Busy(503)))
    assert res.outcome == Failed("model_error", MODEL_ERROR_MESSAGE)


def test_all_refused_is_still_busy():
    res = run_strategist(FakeLLM(Busy(429)), "idea", fallback_llm=FakeLLM(Busy(503)))
    assert res.outcome == Failed("model_error", BUSY_MESSAGE)


def test_route_after_a_timeout_keeps_the_idea_and_the_reservation(client, db, monkeypatch):
    monkeypatch.setattr(strategist, "get_strategist_llm", lambda: FakeLLM(TimeoutError("x")))
    monkeypatch.setattr(strategist, "get_strategist_fallback_llm", lambda: FakeLLM(Busy(503)))
    client.post("/strategist/runs", json={"idea": "Buy AAA when oversold"})
    run = db.tables["agent_runs"][0]
    assert run["status"] == "failed" and run["error"] == MODEL_ERROR_MESSAGE
    assert not [c for c in db.rpc_calls if c[0] == "refund_quota" and c[1]["p_kind"] == "strategist"]  # the idea counts
    assert D(str(run["cost_cents"])) == strategist.reserve_cents()  # the timed-out call kept its reservation (the refused one did not)


# ---- a hole in the stored history ----

def test_stored_history_with_a_hole_in_the_middle_is_downloaded_again():
    table = FakeTable()
    new(table)[0].get_bars("AAA", START, END)
    dates = sorted(r["date"] for r in table.rows)
    hole = set(dates[300:360])  # about two months of days gone, as after two downloads of different ranges
    table.rows[:] = [r for r in table.rows if r["date"] not in hole]
    again, inner = new(table)
    assert len(again.get_bars("AAA", START, END)) == len(dates) and inner.calls == 1
