"""StrategySpec, exactly as docs/SPEC.md section 5 shows. Specs are data, never code."""
import re
from fractions import Fraction
from typing import Annotated, Literal, Union

from pydantic import (BaseModel, ConfigDict, Discriminator, Field, Tag, TypeAdapter, ValidationError,
                      field_validator, model_validator)

FIELDS = ("open", "high", "low", "close", "volume")
INDICATORS = ("sma", "ema", "rsi", "highest", "lowest")
EXIT_RULES = ("max_holding_days", "stop_loss_pct", "gain_target_pct")
SCHEDULES = ("daily_after_close", "overnight", "open_to_close")
MAX_CONDITIONS = 6
MAX_TICKERS = 25
_TICKER = re.compile(r"[A-Z][A-Z0-9.\-]{0,9}")

# strict=True: no true/false as numbers, no "30" strings. allow_inf_nan=False: no NaN/infinity.
Period = Annotated[int, Field(strict=True, ge=2, le=250)]
Pct = Annotated[float, Field(strict=True, gt=0, le=100, allow_inf_nan=False)]
DaysAgo = Annotated[int, Field(strict=True, ge=0, le=250)]
Times = Annotated[float, Field(strict=True, gt=0, le=100, allow_inf_nan=False)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Value(_Model):
    value: Annotated[float, Field(strict=True, ge=0, le=1e12, allow_inf_nan=False)]

    @property
    def fraction(self) -> Fraction:
        return Fraction(str(self.value))  # "0.1" is exactly 1/10, not the binary float


class _Shifted(_Model):
    """days_ago: the value that many bars earlier. times: the value multiplied, exactly."""
    days_ago: DaysAgo | None = None
    times: Times | None = None

    # A key at its default means the same as leaving it out, so it becomes None: equal specs then
    # store the same JSON (exclude_none drops it) and read the same words.
    @field_validator("days_ago")
    @classmethod
    def _no_shift(cls, v):
        return None if v == 0 else v

    @field_validator("times")
    @classmethod
    def _no_times(cls, v):
        return None if v == 1 else v

    @property
    def times_fraction(self) -> Fraction | None:
        return None if self.times is None else Fraction(str(self.times))


class FieldRef(_Shifted):
    field: Literal[FIELDS]


class Indicator(_Shifted):
    indicator: Literal[INDICATORS]
    period: Period
    of: Literal[FIELDS] | None = None  # None is close

    @field_validator("of")
    @classmethod
    def _of_close(cls, v):
        return None if v == "close" else v


# Tags start with "~" so parse_spec can drop them from error paths without dropping real field names.
def _operand_tag(v):
    if isinstance(v, dict):
        return next(("~" + k for k in ("indicator", "field", "value") if k in v), None)
    return {Indicator: "~indicator", FieldRef: "~field", Value: "~value"}.get(type(v))


Operand = Annotated[
    Union[Annotated[Indicator, Tag("~indicator")], Annotated[FieldRef, Tag("~field")],
          Annotated[Value, Tag("~value")]],
    Discriminator(_operand_tag, custom_error_type="operand",
                  custom_error_message="Each side must have one of indicator, field or value."),
]


class Comparison(_Model):
    left: Operand
    op: Literal["<", ">", "crosses_above", "crosses_below"]
    right: Operand

    @model_validator(mode="after")
    def _not_two_values(self):
        if isinstance(self.left, Value) and isinstance(self.right, Value):
            raise ValueError("A comparison needs a field or indicator on at least one side.")
        return self


class MaxHoldingDays(_Model):
    rule: Literal["max_holding_days"]
    value: Period


class StopLossPct(_Model):
    rule: Literal["stop_loss_pct"]
    value: Pct


class GainTargetPct(_Model):
    rule: Literal["gain_target_pct"]
    value: Annotated[float, Field(strict=True, gt=0, le=1000, allow_inf_nan=False)]


def _condition_tag(v):
    if isinstance(v, dict):
        if "rule" not in v:
            return "~comparison"
        return "~" + v["rule"] if isinstance(v["rule"], str) and v["rule"] in EXIT_RULES else None
    return {Comparison: "~comparison", MaxHoldingDays: "~max_holding_days",
            StopLossPct: "~stop_loss_pct", GainTargetPct: "~gain_target_pct"}.get(type(v))


Condition = Annotated[
    Union[Annotated[Comparison, Tag("~comparison")], Annotated[MaxHoldingDays, Tag("~max_holding_days")],
          Annotated[StopLossPct, Tag("~stop_loss_pct")], Annotated[GainTargetPct, Tag("~gain_target_pct")]],
    Discriminator(_condition_tag, custom_error_type="condition",
                  custom_error_message="Each condition must be a comparison, max_holding_days, stop_loss_pct or gain_target_pct."),
]


class Group(_Model):
    all: tuple[Condition, ...] | None = None
    any: tuple[Condition, ...] | None = None

    @model_validator(mode="after")
    def _exactly_one(self):
        if (self.all is None) == (self.any is None):
            raise ValueError("Use either all or any, not both and not neither.")
        if not self.conditions:
            raise ValueError("Give at least one condition.")
        return self

    @property
    def conditions(self) -> tuple:
        return self.all if self.all is not None else self.any


class Sizing(_Model):
    type: Literal["percent_of_equity"]
    value: Pct


class RankBy(_Model):
    indicator: Literal[INDICATORS]
    period: Period
    order: Literal["lowest_first", "highest_first"]


class StrategySpec(_Model):
    version: Annotated[int, Field(strict=True, ge=1, le=1)]  # Literal[1] would accept True
    name: Annotated[str, Field(strict=True, min_length=1, max_length=80)]
    universe: tuple[str, ...]
    schedule: Literal[SCHEDULES]
    entry: Group | None = None  # None: every day (overnight and open_to_close only)
    exit: Group | None = None  # None for overnight and open_to_close: the schedule is the exit
    sizing: Sizing
    max_positions: Annotated[int, Field(strict=True, ge=1, le=MAX_TICKERS)]
    rank_by: RankBy | None = None

    @field_validator("universe", mode="before")
    @classmethod
    def _universe(cls, v):
        if isinstance(v, str) and v.lower() == "sp500":
            raise ValueError("The sp500 universe is not available yet. List 1 to 25 tickers instead.")
        if not isinstance(v, (list, tuple)) or not 1 <= len(v) <= MAX_TICKERS:
            raise ValueError("universe must be a list of 1 to 25 tickers.")
        seen = set()
        for i, t in enumerate(v):
            if not isinstance(t, str) or not _TICKER.fullmatch(t):
                raise ValueError(f"Ticker {i + 1} is not valid. Use 1 to 10 uppercase letters, digits, '.' or '-', starting with a letter.")
            if t in seen:
                raise ValueError(f"Ticker {t} is listed twice.")
            seen.add(t)
        return tuple(v)

    @model_validator(mode="after")
    def _limits(self):
        if self.schedule == "daily_after_close":
            if self.entry is None or self.exit is None:
                raise ValueError("daily_after_close needs both entry and exit.")
        elif self.exit is not None:
            raise ValueError(f"Leave exit out for {self.schedule}: the schedule decides when to sell.")
        entry = self.entry.conditions if self.entry else ()
        exit_ = self.exit.conditions if self.exit else ()
        if any(not isinstance(c, Comparison) for c in entry):
            raise ValueError("max_holding_days, stop_loss_pct and gain_target_pct can only be used in exit.")
        if len(entry) + len(exit_) > MAX_CONDITIONS:
            raise ValueError("Use at most 6 conditions across entry and exit together.")
        cap = 100 if len(self.universe) == 1 else 10
        if self.sizing.value > cap:
            raise ValueError(f"Sizing can be at most {cap}% of equity per position"
                             + (" when the universe has more than one ticker." if cap == 10 else "."))
        return self


class CorePositionSpec(_Model):
    """Core Position Trading (docs/design/M1-24.md). Only the method's numbers; the rest is fixed in code."""
    version: Annotated[int, Field(strict=True, ge=1, le=1)]
    kind: Literal["core_position"]
    name: Annotated[str, Field(strict=True, min_length=1, max_length=80)]
    ticker: str
    base: Annotated[float, Field(strict=True, ge=500, le=50_000, allow_inf_nan=False)]
    m: Annotated[float, Field(strict=True, gt=0, le=2, allow_inf_nan=False)] = 0.5
    buy_atr: Annotated[float, Field(strict=True, gt=0, le=10, allow_inf_nan=False)] = 2.0
    sell_atr: Annotated[float, Field(strict=True, gt=0, le=10, allow_inf_nan=False)] = 0.5

    @field_validator("ticker")
    @classmethod
    def _ticker(cls, v):
        if not _TICKER.fullmatch(v):
            raise ValueError("Ticker is not valid. Use 1 to 10 uppercase letters, digits, '.' or '-', starting with a letter.")
        return v

    def fraction(self, key: str) -> Fraction:
        return Fraction(str(getattr(self, key)))  # 0.5 is exactly 1/2, not the binary float


def _kind_tag(v):
    if isinstance(v, dict) and "kind" in v:
        return "~core" if v["kind"] == "core_position" else None
    return "~core" if isinstance(v, CorePositionSpec) else "~rules"  # no kind: a rules spec, as before


AnySpec = Annotated[
    Union[Annotated[StrategySpec, Tag("~rules")], Annotated[CorePositionSpec, Tag("~core")]],
    Discriminator(_kind_tag, custom_error_type="kind", custom_error_message="kind must be core_position or left out"),
]
_ANY = TypeAdapter(AnySpec)


class SpecError(ValueError):
    """Short, actionable problems with a spec. Never echoes the user's input."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__(" ".join(problems))


MAX_PROBLEMS = 5
# Sizes no valid spec comes near. Checked on the raw input before validation so a huge input
# fails at once with one short message instead of one problem per item.
_MAX_KEYS, _MAX_KEY_LEN, _MAX_TEXT, _MAX_DEPTH = 12, 30, 80, 6


def _size_problem(data) -> str | None:
    stack = [(data, 0, "")]
    while stack:
        v, depth, where = stack.pop()
        if depth > _MAX_DEPTH:
            return "The spec is nested too deeply."
        if isinstance(v, str) and len(v) > _MAX_TEXT:
            return f"{where[:60] or 'spec'}: text can be at most {_MAX_TEXT} characters."
        if isinstance(v, dict):
            if len(v) > _MAX_KEYS:
                return f"{where[:60] or 'spec'}: too many keys."
            for k, x in v.items():
                if not isinstance(k, str) or len(k) > _MAX_KEY_LEN:
                    return f"{where[:60] or 'spec'}: every key must be text of at most {_MAX_KEY_LEN} characters."
                stack.append((x, depth + 1, f"{where}.{k}" if where else k))
        elif isinstance(v, (list, tuple)):
            last = where.rpartition(".")[2]
            if last in ("all", "any") and len(v) > MAX_CONDITIONS:
                return "Use at most 6 conditions across entry and exit together."
            if len(v) > MAX_TICKERS:
                return ("universe must be a list of 1 to 25 tickers." if where == "universe"
                        else f"{where[:60] or 'spec'}: too many items.")
            stack.extend((x, depth + 1, f"{where}[{i}]") for i, x in enumerate(v))
    return None


def parse_spec(data) -> StrategySpec | CorePositionSpec:
    problem = _size_problem(data)
    if problem:
        raise SpecError([problem])
    try:
        return _ANY.validate_python(data)
    except ValidationError as e:
        problems = []
        for err in e.errors(include_input=False, include_url=False)[:MAX_PROBLEMS]:
            # Unknown keys appear in loc, so cut each part short rather than echo user text.
            where = ".".join(str(p)[:30] for p in err["loc"] if not str(p).startswith("~"))
            msg = err["msg"].removeprefix("Value error, ")
            problems.append(f"{where}: {msg}" if where else msg)
        raise SpecError(problems) from None
