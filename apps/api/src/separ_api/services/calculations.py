"""The calculators, and the results a person chose to keep."""

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.core_auth import Principal
from separ_api.crypto import cipher_for
from separ_api.domain.calc import (
    FORMULAS_SIGNED_OFF,
    Table,
    compute_eidi,
    compute_net_pay,
    compute_scenario,
    compute_severance,
)
from separ_api.domain.jalali import parts, year_start
from separ_api.models import Calculation, RuleSet
from separ_api.services.cases import owned_case
from separ_api.services.common import Page, newest, not_found
from separ_api.services.reference import rule_set_for

Rials = Annotated[int, Field(gt=0, le=10**13)]
Year = Annotated[int | None, Field(ge=1300, le=1600)]


class NetPayIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gross_salary: Rials
    children_count: int = Field(default=0, ge=0, le=20)
    year: Year = None


class SeveranceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base_salary: Rials
    days_worked: int = Field(gt=0, le=365 * 60)


class EidiIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base_salary: Rials
    days_worked: int = Field(gt=0, le=366)
    year: Year = None


class ScenarioIn(BaseModel):
    """What changes, and from which day. The yearly table in force on ``on`` is used."""

    model_config = ConfigDict(extra="forbid")
    monthly_pay: Rials
    base_salary: Rials | None = None  # what severance, bonus and overtime are counted on; the whole pay when unknown
    children_count: int = Field(default=0, ge=0, le=20)
    weekly_hours: int = Field(default=44, ge=1, le=60)
    on: date
    raise_percent: Decimal = Field(default=Decimal(0), ge=-90, le=500)
    new_weekly_hours: int | None = Field(default=None, ge=1, le=60)
    overtime_hours: int = Field(default=0, ge=0, le=200)
    started_on: date | None = None  # given when the person leaves on ``on``

    @model_validator(mode="after")
    def _dates(self) -> "ScenarioIn":
        if self.started_on and not 0 <= (self.on - self.started_on).days < 365 * 60:
            raise ValueError("started_on must be before the last day of work")
        if self.base_salary and self.base_salary > self.monthly_pay:
            raise ValueError("base_salary cannot be more than monthly_pay")
        return self


CalcType = Literal["net_pay", "severance", "eidi", "scenario"]
INPUTS: dict[str, type[BaseModel]] = {
    "net_pay": NetPayIn,
    "severance": SeveranceIn,
    "eidi": EidiIn,
    "scenario": ScenarioIn,
}


async def compute(
    session: AsyncSession, inputs: BaseModel, as_of: date | None = None
) -> tuple[dict[str, Any], RuleSet | None]:
    if isinstance(inputs, SeveranceIn):
        result = compute_severance(inputs.base_salary, inputs.days_worked)
        return result | {"formulas_signed_off": FORMULAS_SIGNED_OFF}, None
    if isinstance(inputs, NetPayIn):
        rules, table = await rule_set_for(session, year=inputs.year, as_of=as_of)
        result = compute_net_pay(inputs.gross_salary, inputs.children_count, table)
    elif isinstance(inputs, EidiIn):
        rules, table = await rule_set_for(session, year=inputs.year, as_of=as_of)
        result = compute_eidi(inputs.base_salary, min(inputs.days_worked, 365), table)
    elif isinstance(inputs, ScenarioIn):
        rules, table = await rule_set_for(session, as_of=inputs.on)
        result = _scenario(inputs, table)
    else:
        raise TypeError(type(inputs))
    source = {
        "version": rules.core_pack_version,
        "source": rules.source_ref,
        "effective_from": rules.effective_from.isoformat(),
    }
    return result | {"ruleset": source, "formulas_signed_off": FORMULAS_SIGNED_OFF}, rules


def _scenario(inputs: ScenarioIn, table: Table) -> dict[str, Any]:
    worked = None
    if inputs.started_on:
        first = max(inputs.started_on, year_start(inputs.on))
        worked = ((inputs.on - inputs.started_on).days + 1, (inputs.on - first).days + 1)
    result = compute_scenario(
        monthly_pay=inputs.monthly_pay,
        base_salary=inputs.base_salary or inputs.monthly_pay,
        weekly_hours=inputs.weekly_hours,
        children_count=inputs.children_count,
        raise_percent=inputs.raise_percent,
        new_weekly_hours=inputs.new_weekly_hours or inputs.weekly_hours,
        overtime_hours=inputs.overtime_hours,
        worked=worked,
        table=table,
    )
    # a date in a year whose table is not approved yet is counted with the last one, and that is said
    return result | {"on": inputs.on.isoformat(), "older_table": parts(inputs.on)[0] > table.year}


async def save(
    session: AsyncSession,
    principal: Principal,
    calc_type: CalcType,
    inputs: BaseModel,
    case_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    """Computed again here: a result the browser sends is never stored."""
    if case_id:
        await owned_case(session, principal.sub, case_id)
    result, rules = await compute(session, inputs)
    cipher = await cipher_for(session, principal.sub)
    data = {"inputs": inputs.model_dump(mode="json"), "result": result}
    row = Calculation(
        id=uuid.uuid4(),
        user_id=principal.sub,
        calc_type=calc_type,
        data_enc=cipher.seal_json(data),
        rule_set_id=rules.id if rules else None,
        case_id=case_id,
    )
    session.add(row)
    await session.commit()
    return {"id": row.id, "type": calc_type, "case_id": case_id, **data}


async def saved(
    session: AsyncSession,
    user_id: str,
    case_id: uuid.UUID | None = None,
    *,
    only: uuid.UUID | None = None,
    cursor: str | None = None,
    limit: int | None = None,
) -> Page:
    query = select(Calculation).where(Calculation.user_id == user_id)
    if case_id:
        query = query.where(Calculation.case_id == case_id)
    if only:
        query = query.where(Calculation.id == only)
    rows, following = await newest(session, query, Calculation.created_at, cursor, limit)
    if not rows:
        return Page([], None)
    cipher = await cipher_for(session, user_id)
    items = [
        {
            "id": r.id,
            "type": r.calc_type,
            "case_id": r.case_id,
            "created_at": r.created_at,
            **cipher.open_json(r.data_enc),
        }
        for r in rows
    ]
    return Page(items, following)


async def remove(session: AsyncSession, principal: Principal, calculation_id: uuid.UUID) -> None:
    row = await session.scalar(
        select(Calculation).where(Calculation.id == calculation_id, Calculation.user_id == principal.sub)
    )
    if row is None:
        raise not_found("Calculation")
    await session.delete(row)
    await session.commit()
