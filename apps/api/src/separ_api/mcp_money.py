"""Money as an agent sends and reads it: toman, as people say it. Everywhere else Separ counts in rials.

An agent once sent 25 for «۲۵ میلیون تومان». A wrong unit makes a legal calculation wrong by ten or by a million
while it still looks right, so an amount that cannot be meant is refused with what to send instead, and every
answer says the amount it was worked out with in words.
"""

import re
from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from types import NoneType
from typing import Annotated, Any, NamedTuple, get_args, get_origin

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, BeforeValidator, ValidationError, WithJsonSchema, create_model
from pydantic_core import PydanticUndefined

from separ_api.db import sessions
from separ_api.domain.text import normalize, persian_digits
from separ_api.errors import Problem
from separ_api.services import calculations
from separ_api.services.reference import rule_set_for

FULL_WEEK = 44


class Kind(NamedTuple):
    what: str
    least: int  # toman; less cannot be meant
    usual: int  # more needs its unit in words, because it may be rials
    most: int
    may_be_nothing: bool = False


WAGE = Kind("monthly pay", 100_000, 100_000_000, 10**10)
EXTRA = Kind("a year's extra pay", 100_000, 2_000_000_000, 10**11, may_be_nothing=True)
PRICE = Kind("a lawyer's hourly price", 10_000, 20_000_000, 10**9)

# what an agent sends, and what the routes and the calculators call it
SENT = {
    "gross_salary_toman": ("gross_salary", WAGE),
    "base_salary_toman": ("base_salary", WAGE),
    "monthly_pay_toman": ("monthly_pay", WAGE),
    "monthly_gross_toman": ("monthly_gross_irr", WAGE),
    "target_monthly_toman": ("target_monthly_irr", WAGE),
    "yearly_extra_toman": ("yearly_extra_irr", EXTRA),
}
_NAMES = {name: sent for sent, (name, _) in SENT.items()}
_NOT_PAID = {"target_monthly_toman", "yearly_extra_toman"}  # not a wage somebody gets: no minimum applies
# amounts of a calculation; elsewhere the name itself says that it is money
_CALCULATED = set(
    "gross_salary base_salary monthly_pay base_monthly_salary daily_rate severance_amount annual_full_eidi eidi_amount "
    "legal_ceiling social_security_employee taxable_salary tax_amount child_allowance net_pay amount gross net pay "
    "base hourly overtime difference total".split()
)

_SCALE = {"هزار": 10**3, "thousand": 10**3, "میلیون": 10**6, "million": 10**6, "میلیارد": 10**9, "billion": 10**9}
_TOMAN = {"تومان", "تومن", "toman", "tomans"}
_RIAL = {"ریال", "rial", "rials", "irr"}
_AMOUNT = re.compile(r"(\d+(?:\.\d+)?)\s*([^\W\d_]+(?: [^\W\d_]+)*)?")


def _read(value: Any) -> tuple[Decimal, bool]:
    """The amount in toman, and whether its unit was said."""
    text = normalize(str(value)).replace("٫", ".")
    found = _AMOUNT.fullmatch(re.sub(r"(?<=\d)[٬،,](?=\d{3}(?!\d))", "", text))
    words = (found[2] or "").split() if found else []
    unit = words.pop() if words and words[-1] in _TOMAN | _RIAL else None
    if found is None or isinstance(value, bool) or any(word not in _SCALE for word in words):
        raise ValueError(
            "send one amount: digits in toman such as 25000000, or digits with the unit such as «25 میلیون تومان» or "
            "«250000000 ریال». For a range, ask the person which amount to use"
        )
    amount = Decimal(found[1])
    for word in words:
        amount *= _SCALE[word]
    return amount / 10 if unit in _RIAL else amount, unit is not None


def parse(value: Any, kind: Kind) -> int:
    """Whole toman, or a ``ValueError`` that says what to send."""
    amount, said = _read(value)
    if kind.may_be_nothing and amount == 0:
        return 0
    if amount < kind.least:
        raise ValueError(
            f"{amount:,f} toman is too little for {kind.what}. Send the whole amount the person said: 25 million toman "
            "is 25000000 or «25 میلیون تومان», not 25. Do not guess; ask them if it is not clear"
        )
    if amount > kind.most:
        raise ValueError(f"{amount:,f} toman is too much for {kind.what}. Ask the person for the amount and its unit")
    if amount > kind.usual and not said:
        raise ValueError(
            f"{amount:,f} toman is unusually much for {kind.what}: it may be rials. Look at the person's own words, or "
            f"ask them, and send the amount again with its unit: «{amount:f} ریال» or «{amount:f} تومان»"
        )
    return round(amount)


def money(kind: Kind) -> Any:
    says = (
        f"In TOMAN, the whole amount: 25 million toman is 25000000, not 25. Or the amount with the unit the person "
        f"said, such as «25 میلیون تومان» or «250000000 ریال»: Separ converts it. This is {kind.what}."
    )
    return Annotated[
        int,
        BeforeValidator(lambda value: parse(value, kind)),
        WithJsonSchema({"anyOf": [{"type": "integer"}, {"type": "string"}], "description": says}),
    ]


def typed(name: str, annotation: Any) -> tuple[str, Any]:
    """An input of a route as the tool takes it."""
    if name in _NAMES:
        sent = _NAMES[name]
        kind = money(SENT[sent][1])
        bare = get_args(annotation)[0] if get_origin(annotation) is Annotated else annotation
        return sent, kind | None if NoneType in get_args(bare) else kind
    if (
        isinstance(annotation, type)
        and issubclass(annotation, BaseModel)
        and set(annotation.model_fields) & set(_NAMES)
    ):
        return name, for_agent(annotation)
    return name, annotation


def for_agent(model: type[BaseModel]) -> type[BaseModel]:
    fields: dict[str, Any] = {}
    for name, info in model.model_fields.items():
        known = name in _NAMES
        kind = Annotated[(info.annotation, *info.metadata)] if info.metadata and not known else info.annotation
        sent, kind = typed(name, kind)
        default = info.get_default(call_default_factory=True)
        fields[sent] = (kind, ... if default is PydanticUndefined else default)
    return create_model(f"{model.__name__}Toman", __config__=model.model_config, **fields)


INPUTS = {name: for_agent(model) for name, model in calculations.INPUTS.items()}


def calculator_inputs(kind: str, inputs: Mapping[str, Any]) -> dict[str, Any]:
    """The inputs of a calculator, checked, still in toman."""
    try:
        return INPUTS[kind].model_validate(inputs).model_dump(mode="json", exclude_unset=True)
    except ValidationError as exc:
        raise ToolError(f"invalid_calculator_input: {_wrong(exc)}") from exc


def in_rials(kind: str, sent: Mapping[str, Any]) -> BaseModel:
    try:
        return calculations.INPUTS[kind].model_validate(to_rials(sent))
    except ValidationError as exc:
        raise ToolError(f"invalid_calculator_input: {_wrong(exc)}") from exc


def _wrong(exc: ValidationError) -> str:
    return "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())


def to_rials(value: Any) -> Any:
    if isinstance(value, list):
        return [to_rials(item) for item in value]
    if not isinstance(value, Mapping):
        return value
    out = {}
    for key, item in value.items():
        if key in SENT:
            out[SENT[key][0]] = item if item is None else item * 10
        else:
            out[key] = to_rials(item)
    return out


def to_toman(value: Any, *, calculated: bool = False) -> Any:
    """What a tool answers: every amount in toman, under a name that says so."""
    if isinstance(value, list):
        return [to_toman(item, calculated=calculated) for item in value]
    if not isinstance(value, Mapping):
        return value
    out = {}
    for key, item in value.items():
        name = _toman_name(str(key), calculated)
        if name and (item is None or (isinstance(item, int | float | Decimal) and not isinstance(item, bool))):
            out[name] = None if item is None else round(Decimal(str(item)) / 10)
        else:
            out[key] = to_toman(item, calculated=calculated or key in ("inputs", "result"))
    return out


def _toman_name(key: str, calculated: bool) -> str | None:
    if key.endswith("_irr"):
        return f"{key.removesuffix('_irr')}_toman"
    if key == "hourlyRate" or key.endswith("Irr"):
        return f"{key.removesuffix('Irr')}Toman"
    return f"{key}_toman" if calculated and key in _CALCULATED else None


def in_words(toman: int) -> str:
    """«۲۵ میلیون و ۵۰۰ هزار تومان», and the same in English."""
    parts, rest = [], toman
    for size, fa, en in ((10**9, "میلیارد", "billion"), (10**6, "میلیون", "million"), (10**3, "هزار", "thousand")):
        if rest >= size:
            parts.append((rest // size, fa, en))
            rest %= size
    if rest or not parts:
        parts.append((rest, "", ""))
    persian = " و ".join(f"{persian_digits(count)} {fa}".strip() for count, fa, _ in parts)
    return f"{persian} تومان ({' '.join(f'{count} {en}'.strip() for count, _, en in parts)} toman)"


def _amounts(value: Any) -> dict[str, int]:
    found: dict[str, int] = {}
    if isinstance(value, Mapping):
        for key, item in value.items():
            if key in SENT and item is not None:
                found[key] = item
            else:
                found |= _amounts(item)
    return found


def _hours(value: Any) -> int | None:
    if not isinstance(value, Mapping):
        return None
    return value.get("weekly_hours") or next((h for v in value.values() if (h := _hours(v))), None)


async def entered(
    sent: Any, *, hours: int | None = None, year: int | None = None, as_of: date | None = None
) -> dict[str, Any]:
    """The amounts a tool was given, in words, for the agent to say before the result. Pay below the legal minimum
    is not refused, because that can be the person's very problem: it is pointed out."""
    amounts = _amounts(sent)
    if not amounts:
        return {}
    out: dict[str, Any] = {
        "entered": {name: in_words(toman) for name, toman in amounts.items()},
        "how_to_tell": "Before the result, repeat the entered amount to the person in these words with its unit.",
    }
    wages = [toman for name, toman in amounts.items() if name not in _NOT_PAID]
    if wages and (note := await _minimum(min(wages), hours or _hours(sent), year, as_of)):
        out["minimum_wage"] = note
    return out


async def _minimum(toman: int, hours: int | None, year: int | None, as_of: date | None) -> str | None:
    async with sessions()() as session:
        try:
            _, table = await rule_set_for(session, year=year, as_of=as_of)
        except Problem:
            return "Not compared with the legal minimum wage: no approved table covers this date. Say so."
    part = min(Decimal(1), Decimal(hours or FULL_WEEK) / FULL_WEEK)
    least = round(Decimal(table.minimum_monthly_wage) * part / 10)
    if toman >= least:
        return None
    share = f", in proportion to {hours} hours a week" if part < 1 else " for full-time work"
    return (
        f"The entered pay is below the minimum monthly wage of {table.year} in Separ's table, {in_words(least)}{share}. "
        "Tell the person: it can be the problem itself. If the pay is from another year or for fewer hours, this "
        "comparison does not apply."
    )
