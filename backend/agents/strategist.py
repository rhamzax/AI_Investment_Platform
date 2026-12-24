"""The Strategist: an idea (or a change request) in, one checked result out.

A plain function. It never saves anything and never touches quotas: callers pass `before_call` for that.
The model proposes, parse_spec decides. Held-out results cannot get in: the only results this function
accepts are InSample, which refuses any key it does not know.
"""
import json
import logging
import os
import re
from dataclasses import dataclass
from decimal import Decimal
from html import escape
from typing import Annotated, Callable, Literal, Sequence

from pydantic import BaseModel, ConfigDict, Field, ValidationError, WithJsonSchema, field_validator, model_validator

from agents.llm import get_configured_llm
from agents.prompts import STRATEGIST_SYSTEM_PROMPT
from strategy.describe import describe
from strategy.spec import SpecError, StrategySpec, parse_spec

log = logging.getLogger(__name__)

MAX_TRIES = 3
CALL_TIMEOUT = 30  # seconds for one attempt
CALL_ATTEMPTS = 2  # one try plus one retry, so one model call takes at most 60 s
WORST_CALL_SECONDS = CALL_TIMEOUT * CALL_ATTEMPTS
INVALID_MESSAGE = "We couldn't build that idea. Try describing it more simply."
MODEL_ERROR_MESSAGE = "The assistant is unavailable right now. Try again in a few minutes."


def get_strategist_llm():
    # Model name and timeout are settings, not code. Nothing is bound to the model, so it has no tools.
    return get_configured_llm("strategist", timeout=CALL_TIMEOUT, max_retries=CALL_ATTEMPTS - 1)  # Gemini is often briefly overloaded (503)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# ---- Inputs (all validated before any model call) ----

class Answer(_Strict):
    question: Annotated[str, Field(min_length=1, max_length=200)]
    answer: Annotated[str, Field(min_length=1, max_length=300)]


Number = int | float | Decimal  # the validator below rejects strings and bools


class InSample(_Strict):
    """In-sample results only. Unknown keys (such as held_out) are an error, not ignored."""
    # Names match the backtester. Win rate and Sharpe can be None (no trades, too little data).
    return_pct: Number
    max_drawdown_pct: Number
    trades: Number
    win_rate_pct: Number | None
    sharpe: Number | None

    @field_validator("*", mode="before")
    @classmethod
    def _plain_finite_number(cls, v):
        if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float, Decimal))
                              or not Decimal(v).is_finite()):
            raise ValueError("Results must be finite numbers.")
        return v


class _Input(_Strict):
    request: Annotated[str, Field(min_length=1, max_length=1000)]
    answers: Annotated[tuple[Answer, ...], Field(min_length=1, max_length=2)] | None = None
    current_spec: StrategySpec | None = None
    in_sample: InSample | None = None

    @model_validator(mode="after")
    def _in_sample_needs_spec(self):
        if self.in_sample is not None and self.current_spec is None:
            raise ValueError("in_sample only goes with a current_spec.")
        return self


# ---- What the model returns ----

# shortcut: a short word list, not a full filter. Extend it when a real reply slips through.
_FORBIDDEN = re.compile(r"verif|profit|safe|recommend|guarantee|://|www\.|\]\(|\b\w+\.(?:com|org|net|io|ai)\b", re.I)

class StrategistReply(_Strict):
    kind: Literal["questions", "spec", "unsupported"]
    questions: list[Annotated[str, Field(min_length=1, max_length=200)]] | None = Field(None, max_length=2)
    # Asked for as JSON text: Gemini fills a free-form object with broken pieces. The validator below parses it.
    spec: Annotated[dict | None, WithJsonSchema({"anyOf": [{"type": "string"}, {"type": "null"}],
                                                 "description": "The StrategySpec, written as JSON text"})] = None
    missing: Annotated[str, Field(min_length=1, max_length=300)] | None = None

    @field_validator("spec", mode="before")
    @classmethod
    def _spec_may_arrive_as_json_text(cls, v):
        # Some models fill a free-form `dict` field with JSON text. parse_spec still checks the content.
        if isinstance(v, str):
            try:
                v = json.loads(v)
            except ValueError:
                raise ValueError("spec must be a JSON object.")
        return v

    @field_validator("questions", "missing")
    @classmethod
    def _no_claims_or_links(cls, v):
        # Hard rule 9: this text is shown to users, so it may not call a strategy verified, profitable, safe or recommended.
        for text in (v if isinstance(v, list) else [v]) if v is not None else []:
            if _FORBIDDEN.search(text):
                raise ValueError("Text must not call a strategy verified, profitable, safe or recommended, or hold a link.")
        return v

    @model_validator(mode="after")
    def _fields_match_kind(self):
        need = {"questions": {"questions"}, "spec": {"spec"}, "unsupported": {"missing"}}[self.kind]
        given = {k for k in ("questions", "spec", "missing") if getattr(self, k) is not None}
        if self.kind == "unsupported":
            given -= {"spec"}  # the closest spec is optional
        if given != need or (self.kind == "questions" and not self.questions):
            raise ValueError(f'kind "{self.kind}" needs {", ".join(sorted(need))} and nothing else.')
        return self


# ---- What the function returns ----

@dataclass(frozen=True)
class Questions:
    questions: tuple[str, ...]


@dataclass(frozen=True)
class Built:
    spec: StrategySpec
    rules_text: str


@dataclass(frozen=True)
class Unsupported:
    missing: str
    closest: StrategySpec | None = None


@dataclass(frozen=True)
class Failed:
    reason: Literal["invalid", "model_error"]
    message: str


@dataclass(frozen=True)
class Usage:
    input_tokens: int | None  # None means unknown (the provider sent no usage), never 0
    output_tokens: int | None


@dataclass(frozen=True)
class StrategistResult:
    outcome: Questions | Built | Unsupported | Failed
    usage: tuple[Usage, ...]  # one per model call made
    tries: int


# ---- Prompt building ----

def _tag(name: str, text: str) -> str:
    # Escaping < and & means nothing inside can write "</idea>" or open a new tag.
    return f"<{name}>{escape(text, quote=False)}</{name}>"


def _user_message(inp: _Input) -> str:
    parts = [_tag("change" if inp.current_spec else "idea", inp.request)]
    if inp.current_spec:
        parts.append(_tag("current_spec", inp.current_spec.model_dump_json()))
    if inp.in_sample:
        parts.append(_tag("in_sample", inp.in_sample.model_dump_json(exclude_none=True)))
    if inp.answers:
        parts.append(_tag("answers", "\n".join(f"Q: {a.question}\nA: {a.answer}" for a in inp.answers)))
    return "\n".join(parts)


def _short_errors(e: ValidationError) -> list[str]:
    out = []
    for err in e.errors(include_input=False, include_url=False):
        where = ".".join(str(p)[:30] for p in err["loc"])
        out.append(f"{where}: {err['msg'].removeprefix('Value error, ')}"[:200])
    return out[:5]


def _usage(raw) -> Usage:
    u = getattr(raw, "usage_metadata", None) or {}
    def count(k):
        v = u.get(k)
        return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None
    return Usage(count("input_tokens"), count("output_tokens"))


def _previous_output(out) -> str:
    parsed = out.get("parsed")
    if isinstance(parsed, BaseModel):
        return parsed.model_dump_json(exclude_none=True)[:4000]
    if parsed is not None:
        return json.dumps(parsed, default=str)[:4000]
    return "The previous reply could not be parsed."


def _judge(out, asked: bool) -> Questions | Built | Unsupported | list[str]:
    """The checked outcome, or the short error sentences for the next try."""
    err = out.get("parsing_error")
    if err is not None and not isinstance(err, ValidationError):
        err = err.__cause__ or err  # LangChain wraps the real validation error, which says what to fix
    if err is not None or out.get("parsed") is None:
        return _short_errors(err) if isinstance(err, ValidationError) else ["The reply did not match the reply format."]
    try:
        reply = out["parsed"] if isinstance(out["parsed"], StrategistReply) else StrategistReply.model_validate(out["parsed"])
    except ValidationError as e:
        return _short_errors(e)
    if reply.kind == "questions":
        if asked:
            return ["You already asked questions. Do not ask again: build the spec or say unsupported."]
        return Questions(tuple(reply.questions))
    try:
        spec = parse_spec(reply.spec) if reply.spec is not None else None
    except SpecError as e:
        if reply.kind == "spec":
            return [p[:200] for p in e.problems[:5]]
        spec = None  # a bad "closest" spec is dropped. The missing part is still true
    if reply.kind == "spec":
        return Built(spec, describe(spec))
    return Unsupported(reply.missing, spec)


def run_strategist(llm, request: str, *, answers: Sequence[Answer] | None = None,
                   current_spec: StrategySpec | None = None, in_sample: InSample | dict | None = None,
                   before_call: Callable[[], None] | None = None) -> StrategistResult:
    """`request` is the idea, or the change request when `current_spec` is given.

    `answers` means questions were already asked this run, so asking again is refused.
    `before_call` runs before every model call. If it raises (a quota says no), the error goes to the caller
    with `.usage` set to the tokens already used by earlier tries.
    Raises pydantic.ValidationError for bad input, before any model call.
    """
    inp = _Input(request=request, answers=tuple(answers) if answers is not None else None,
                 current_spec=current_spec, in_sample=in_sample)
    base = [{"role": "system", "content": STRATEGIST_SYSTEM_PROMPT},
            {"role": "user", "content": _user_message(inp)}]
    structured = llm.with_structured_output(StrategistReply, include_raw=True)
    messages, usage = base, []
    for n in range(1, MAX_TRIES + 1):
        if before_call:
            try:
                before_call()
            except Exception as e:
                e.usage = tuple(usage)  # tokens already spent must not be lost when a retry is refused
                raise
        try:
            out = structured.invoke(messages)
        except Exception:  # timeout, rate limit, provider error: the user gets a fixed message, the log gets the detail
            log.exception("Strategist model call failed")
            usage.append(Usage(None, None))  # the call was made, so its tokens are unknown, not zero
            return StrategistResult(Failed("model_error", MODEL_ERROR_MESSAGE), tuple(usage), n)
        if not isinstance(out, dict):
            out = {"parsed": out}
        usage.append(_usage(out.get("raw")))
        verdict = _judge(out, inp.answers is not None)
        if not isinstance(verdict, list):
            return StrategistResult(verdict, tuple(usage), n)
        messages = base + [{"role": "assistant", "content": _previous_output(out)},
                           {"role": "user", "content": _tag("errors", "\n".join(verdict))}]
    return StrategistResult(Failed("invalid", INVALID_MESSAGE), tuple(usage), MAX_TRIES)
