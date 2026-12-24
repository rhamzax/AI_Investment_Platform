"""The one place that decides which model every agent uses.

AGENT_MODEL sets all agents. STRATEGIST_MODEL and RESEARCH_MODEL (bull, bear, judge) override it.
The value is "provider:model", e.g. "anthropic:claude-opus-5-6". Switching needs no code change.
No call here sends temperature, thinking or forced tool use: models differ on those, so each
provider's defaults are used.
"""
import logging
import os
from dataclasses import dataclass
from decimal import Decimal

from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel

log = logging.getLogger(__name__)

DEFAULT_MODEL = "google_genai:gemini-3.5-flash-lite"
KEY_ENV = {"anthropic": "ANTHROPIC_API_KEY", "google_genai": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY"}
# 2026-12-24: gemini-3.8-flash answered 503 on every try, this one built every idea. It has no listed price, so price_for
# counts it at the highest price in PRICES.
FALLBACK_DEFAULT = "google_genai:gemini-3.5-flash"
ROLE_SETTING = {"strategist": "STRATEGIST_MODEL", "research": "RESEARCH_MODEL"}


class LLMConfigError(Exception):
    """A model setting is wrong. The message names the setting and is safe to show."""


def _setting(role: str) -> tuple[str, str]:
    """(setting name, value) that decides the model for this role."""
    for name in (ROLE_SETTING[role], "AGENT_MODEL"):
        if (value := os.environ.get(name, "").strip()):
            return name, value
    return "default", DEFAULT_MODEL


def fallback_model() -> str | None:
    """The Strategist's second model, or None when it is off. Unset means the default; set but empty means off."""
    value = os.environ.get("STRATEGIST_FALLBACK_MODEL", FALLBACK_DEFAULT).strip()
    return value if value and value != _setting("strategist")[1] else None


def get_configured_llm(role: str, *, model: str | None = None, **kwargs) -> BaseChatModel:
    """The chat model for "strategist" or "research", from the settings above. `model` is the fallback's name."""
    setting, value = ("STRATEGIST_FALLBACK_MODEL", model) if model else _setting(role)
    provider, _, model = value.partition(":")
    if provider not in KEY_ENV or not model.strip():
        raise LLMConfigError(f'{setting} is "{value}". Use provider:model, with provider one of: {", ".join(KEY_ENV)}.')
    key_name = KEY_ENV[provider]
    if not (key := os.environ.get(key_name, "").strip()):
        raise LLMConfigError(f"{setting} uses {provider}, but {key_name} is not set.")
    log.info("LLM for %s: %s (from %s)", role, value, setting)  # never the key
    return get_llm(value, api_key=key, **kwargs)


def get_agent_llm() -> BaseChatModel:
    """The model every Bull/Bear/Judge node uses."""
    return get_configured_llm("research")


def get_llm(model: str, **kwargs) -> BaseChatModel:
    """Return a configured LangChain chat model for any supported provider.

    `model` uses LangChain's "provider:model_name" convention, e.g.:
      - get_llm("anthropic:claude-opus-5-6")
      - get_llm("openai:gpt-4o")

    For OpenAI-compatible-but-not-OpenAI providers (e.g. Kimi/Moonshot),
    pass model_provider="openai" plus a base_url/api_key override — kwargs
    are forwarded straight to the underlying model class.

    Agents should use get_configured_llm, which reads the settings. Nodes must not import a
    provider SDK directly.
    """
    return init_chat_model(model, **kwargs)


# ---- Prices, for spend counting ----

@dataclass(frozen=True)
class ModelPrice:
    input_per_mtok: Decimal  # US dollars per million tokens
    output_per_mtok: Decimal


# Keyed by "provider:model". Add a row only from the provider's published price list.
# From https://ai.google.dev/gemini-api/docs/pricing, read 2026-12-24.
PRICES: dict[str, ModelPrice] = {
    "google_genai:gemini-3.5-flash-lite": ModelPrice(Decimal("0.30"), Decimal("2.50")),
    "google_genai:gemini-3.8-flash": ModelPrice(Decimal("1.50"), Decimal("7.50")),  # the price from 2027-01-01
}


def price_for(model: str, prices: dict[str, ModelPrice] | None = None) -> ModelPrice:
    """The price of `model`. An unknown model gets the highest input and output price in the table,
    so a new or mistyped model can never make the daily limit be passed unseen."""
    table = PRICES if prices is None else prices
    if model in table:
        return table[model]
    if not table:
        # Failing closed: guessing a price here could undercount spend.
        raise LLMConfigError("No model prices are set in agents/llm.py PRICES, so spend cannot be counted.")
    return ModelPrice(max(p.input_per_mtok for p in table.values()), max(p.output_per_mtok for p in table.values()))
