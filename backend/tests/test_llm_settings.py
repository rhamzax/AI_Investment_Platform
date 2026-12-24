from decimal import Decimal

import pytest

from agents import llm
from agents.llm import LLMConfigError, ModelPrice, get_agent_llm, price_for
from agents.prompts import STRATEGIST_SYSTEM_PROMPT
from agents.strategist import StrategistReply, get_strategist_llm
from strategy.spec import parse_spec

SETTINGS = ("AGENT_MODEL", "STRATEGIST_MODEL", "RESEARCH_MODEL", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY")


@pytest.fixture
def env(monkeypatch):
    for name in SETTINGS:
        monkeypatch.delenv(name, raising=False)
    calls = []
    monkeypatch.setattr(llm, "get_llm", lambda model, **kw: calls.append((model, kw)) or "fake-llm")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a-key")
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    return monkeypatch, calls


def test_default_is_gemini_for_both(env):
    _, calls = env
    get_agent_llm(); get_strategist_llm()
    assert [c[0] for c in calls] == ["google_genai:gemini-3.5-flash-lite"] * 2  # Hamza, 2026-12-24


def test_agent_model_sets_all_and_specific_settings_override(env):
    mp, calls = env
    mp.setenv("AGENT_MODEL", "anthropic:cheap")
    get_agent_llm(); get_strategist_llm()
    mp.setenv("STRATEGIST_MODEL", "openai:s"); mp.setenv("OPENAI_API_KEY", "o-key")
    get_strategist_llm(); get_agent_llm()
    mp.setenv("RESEARCH_MODEL", "google_genai:r")
    get_agent_llm()
    assert [c[0] for c in calls] == ["anthropic:cheap", "anthropic:cheap", "openai:s", "anthropic:cheap", "google_genai:r"]


def test_a_setting_without_its_key_is_never_swapped_for_another_model(env):
    mp, calls = env
    mp.delenv("ANTHROPIC_API_KEY")
    mp.setenv("AGENT_MODEL", "anthropic:x")
    with pytest.raises(LLMConfigError, match="AGENT_MODEL"):
        get_agent_llm()
    assert not calls


@pytest.mark.parametrize("value", ["claude-opus", "nope:model", "anthropic:", ":m"])
def test_bad_value_names_the_setting(env, value):
    mp, calls = env
    mp.setenv("STRATEGIST_MODEL", value)
    with pytest.raises(LLMConfigError, match="STRATEGIST_MODEL"):
        get_strategist_llm()
    assert not calls


def test_missing_key_names_setting_and_key_but_not_other_keys(env):
    mp, _ = env
    mp.setenv("RESEARCH_MODEL", "openai:gpt")
    with pytest.raises(LLMConfigError) as e:
        get_agent_llm()
    assert "RESEARCH_MODEL" in str(e.value) and "OPENAI_API_KEY" in str(e.value) and "a-key" not in str(e.value)


def test_key_is_never_logged(env, caplog):
    caplog.set_level("INFO")
    get_agent_llm()
    assert "g-key" not in caplog.text and "gemini-3.5-flash-lite" in caplog.text


def test_unknown_price_counts_at_the_highest():
    table = {"a:1": ModelPrice(Decimal("3"), Decimal("15")), "a:2": ModelPrice(Decimal("5"), Decimal("10"))}
    assert price_for("a:1", table) == table["a:1"]
    assert price_for("a:new", table) == ModelPrice(Decimal("5"), Decimal("15"))


def test_empty_price_table_fails_closed():
    with pytest.raises(LLMConfigError):
        price_for("a:1", {})


def test_spec_as_json_text_is_accepted_and_bad_text_is_not():
    ok = StrategistReply.model_validate({"kind": "spec", "spec": '{"a": 1}'})
    assert ok.spec == {"a": 1}
    with pytest.raises(ValueError):
        StrategistReply.model_validate({"kind": "spec", "spec": "not json"})


def test_the_model_is_asked_for_the_spec_as_json_text():
    # A free-form object made Gemini return broken specs (2026-12-24).
    kinds = {t["type"] for t in StrategistReply.model_json_schema()["properties"]["spec"]["anyOf"]}
    assert kinds == {"string", "null"}


def test_the_example_in_the_prompt_is_a_valid_reply():
    line = next(x for x in STRATEGIST_SYSTEM_PROMPT.splitlines() if x.startswith('{"kind"'))
    parse_spec(StrategistReply.model_validate_json(line).spec)
