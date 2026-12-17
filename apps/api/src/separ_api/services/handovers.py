"""An offer from another Resana product. The person clicks there, checks the form here, and only then is it kept."""

import uuid
from datetime import date
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field, SecretStr, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.core_auth import Principal
from separ_api.errors import Problem
from separ_api.models import Case
from separ_api.services import cases, reminders
from separ_api.services.calculations import Rials
from separ_api.services.common import now
from separ_api.services.offers import Benefit, Terms
from separ_api.services.reference import today
from separ_api.siblings import get_siblings

Sender = Literal["jooya", "jaryan"]


def _cut(limit: int) -> BeforeValidator:
    """A longer text than Separ keeps is cut, so that one long field does not lose the offer. Empty means not known."""
    return BeforeValidator(lambda value: value.strip()[:limit].strip() or None if isinstance(value, str) else value)


class Ref(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product: Sender
    id: uuid.UUID
    token: SecretStr | None = Field(default=None, max_length=8000)  # the person's, for the product that sent it


class Offer(BaseModel):
    """What the other product knows; it leaves the rest empty and nothing here fills it in."""

    title: Annotated[str, _cut(255)]
    company: Annotated[str | None, _cut(120)] = None
    job_title: Annotated[str | None, _cut(120)] = None
    city: Annotated[str | None, _cut(60)] = None
    monthly_gross_irr: Rials | None = None
    weekly_hours: int | None = Field(default=None, ge=1, le=100)
    contract_months: int | None = Field(default=None, ge=1, le=600)
    probation_months: int | None = Field(default=None, ge=0, le=24)
    leave_days: int | None = Field(default=None, ge=0, le=100)
    remote_days: int | None = Field(default=None, ge=0, le=7)
    starts_on: date | None = None
    notice_days: int | None = Field(default=None, ge=0, le=365)
    benefits: list[Benefit] | None = Field(default=None, max_length=10)
    answer_by: date | None = None


class _Handover(BaseModel):
    user_id: str
    expires_at: AwareDatetime
    offer: Offer


async def read(principal: Principal, ref: Ref) -> Offer:
    if ref.token is None:  # Core did not give one; the id alone must not open an offer
        raise Problem(503, "sender-unavailable", "The other product cannot be asked now")
    path = f"/v1/offer-handovers/{ref.id}"
    status, body = await get_siblings().read(ref.product, path, token=ref.token.get_secret_value())
    if status == 404:
        raise _gone()
    if status != 200:
        raise Problem(503, "sender-unavailable", "The other product did not answer")
    try:
        found = _Handover.model_validate(body)
    except ValidationError as exc:
        raise Problem(502, "sender-unavailable", "The other product sent an offer Separ cannot read") from exc
    if found.user_id != principal.sub or found.expires_at <= now():
        raise _gone()  # someone else's looks missing
    return found.offer


def _gone() -> Problem:
    return Problem(404, "handover-gone", "This offer is no longer available. Send it again from the other product")


async def keep(
    session: AsyncSession,
    principal: Principal,
    *,
    title: str,
    terms: Terms,
    answer_by: date | None,
    ref: Ref | None,
) -> uuid.UUID:
    if ref:
        mine = select(Case.id).where(Case.handover_id == ref.id, Case.user_id == principal.sub)
        kept = await session.scalar(mine)
        if kept:
            return kept
        await read(principal, ref)  # only an offer that was really sent to this person carries the other product's name
    try:
        case = await cases.create(
            session,
            principal,
            title=title,
            kind="offer",
            employment_type="unknown",
            source=ref.product if ref else "direct",
            terms=terms.model_dump(mode="json"),
            handover_id=ref.id if ref else None,
        )
    except IntegrityError:  # sent twice at the same moment
        await session.rollback()
        kept = await session.scalar(mine) if ref else None
        if kept is None:
            raise
        return kept
    case_id = case.id
    if answer_by and answer_by >= today():
        await reminders.add(
            session, principal, topic="answer_offer", due_on=answer_by, days_before=2, note=None, case_id=case_id
        )
    return case_id
