"""Lawyers' profiles, the verification by staff, and consultations."""

import uuid
from datetime import date, datetime, time, timedelta
from typing import Any, Literal

from sqlalchemy import Select, func, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.core_auth import Principal
from separ_api.crypto import cipher_for, load_ciphers
from separ_api.domain.jalali import jalali
from separ_api.domain.text import search_text, search_words
from separ_api.errors import Problem
from separ_api.models import CaseShare, Consultation, Lawyer
from separ_api.services import shares
from separ_api.services.cases import owned_case
from separ_api.services.common import PAGE, Page, lock, not_found, notify, now
from separ_api.services.reference import TEHRAN, clear_sign_offs, sign_off

SLOT = timedelta(minutes=30)
_FURTHEST = timedelta(days=90)

type Sort = Literal["verified", "price"]


def public_view(row: Lawyer) -> dict[str, Any]:
    return {
        "id": row.id,
        "fullName": row.full_name,
        "bio": row.bio,
        "city": row.city,
        "hourlyRate": row.hourly_rate_irr,
        "isVerified": row.status == "verified",
        "licenseAuthority": row.license_authority,
        "verifiedAt": row.verified_at,
    }


def own_view(row: Lawyer) -> dict[str, Any]:
    return public_view(row) | {
        "licenseNumber": row.license_number,
        "status": row.status,
        "statusReason": row.status_reason,
    }


async def verified(session: AsyncSession, lawyer_id: uuid.UUID) -> Lawyer:
    row = await session.scalar(select(Lawyer).where(Lawyer.id == lawyer_id, Lawyer.status == "verified"))
    if row is None:
        raise not_found("Lawyer")
    return row


def _verified(city: str | None, max_price: int | None, query: str | None) -> Select[Lawyer]:
    chosen = select(Lawyer).where(Lawyer.status == "verified")
    for word in search_words(f"{city or ''} {query or ''}"):
        chosen = chosen.where(Lawyer.search_text.contains(word, autoescape=True))
    if max_price is not None:
        chosen = chosen.where(Lawyer.hourly_rate_irr <= max_price)
    return chosen


async def count(
    session: AsyncSession, city: str | None = None, max_price: int | None = None, query: str | None = None
) -> int:
    return await session.scalar(select(func.count()).select_from(_verified(city, max_price, query).subquery())) or 0


async def listing(
    session: AsyncSession,
    *,
    city: str | None = None,
    max_price: int | None = None,
    query: str | None = None,
    sort: Sort = "verified",
    after: uuid.UUID | None = None,
    limit: int = PAGE,
    offset: int = 0,
) -> list[Lawyer]:
    """Those verified first come first, or the lowest price. ``after`` is the last one of the page before."""
    by: Any = Lawyer.hourly_rate_irr if sort == "price" else Lawyer.verified_at
    chosen = _verified(city, max_price, query).order_by(by, Lawyer.id).limit(limit)
    if after:
        since = await session.scalar(select(by).where(Lawyer.id == after))
        if since is None:
            raise not_found("Page")
        chosen = chosen.where(tuple_(by, Lawyer.id) > (since, after))
    return list(await session.scalars(chosen.offset(offset) if offset else chosen))


async def mine(session: AsyncSession, user_id: str) -> Lawyer:
    row = await session.scalar(select(Lawyer).where(Lawyer.user_id == user_id))
    if row is None:
        raise not_found("Lawyer profile")
    return row


async def apply(session: AsyncSession, principal: Principal, values: dict[str, Any]) -> Lawyer:
    """Create or change the caller's own profile. A new name or licence has to be verified again."""
    await lock(session, f"lawyer:{principal.sub}")
    row = await session.scalar(select(Lawyer).where(Lawyer.user_id == principal.sub).with_for_update())
    if row is None:
        row = Lawyer(id=uuid.uuid4(), user_id=principal.sub, status="pending", **values)
        session.add(row)
    elif row.status == "suspended":
        raise Problem(409, "lawyer-suspended", "This profile is suspended")
    else:
        identity = ("full_name", "license_number", "license_authority")
        if row.status == "rejected" or any(getattr(row, key) != values[key] for key in identity):
            row.status, row.status_reason, row.verified_at = "pending", None, None
            await clear_sign_offs(session, row)
        for key, value in values.items():
            setattr(row, key, value)
    await session.commit()
    return row


# ---- staff ---------------------------------------------------------------------------------------


async def _locked(session: AsyncSession, lawyer_id: uuid.UUID) -> Lawyer:
    row = await session.get(Lawyer, lawyer_id, with_for_update=True)
    if row is None:
        raise not_found("Lawyer")
    return row


async def verify(session: AsyncSession, principal: Principal, lawyer_id: uuid.UUID) -> Lawyer:
    row = await _locked(session, lawyer_id)
    if row.user_id == principal.sub:
        raise Problem(403, "forbidden", "Nobody can verify their own profile")
    if row.status not in ("pending", "verified"):
        raise Problem(409, "conflict", f"This profile is {row.status}")
    if await sign_off(session, principal, row) and row.status == "pending":
        row.status, row.verified_at = "verified", now()
    await session.commit()
    return row


async def stop(session: AsyncSession, lawyer_id: uuid.UUID, status: str, reason: str) -> Lawyer:
    """Reject an application or suspend a lawyer. Every case shared with them closes at once."""
    row = await _locked(session, lawyer_id)
    row.status, row.status_reason, row.verified_at = status, reason, None
    await clear_sign_offs(session, row)
    await shares.revoke_where(session, CaseShare.lawyer_id == row.id, reason="lawyer_not_verified")
    await cancel_open(session, Consultation.lawyer_id == row.id)
    await session.commit()
    return row


# ---- consultations -------------------------------------------------------------------------------


async def cancel_open(session: AsyncSession, *where: Any) -> None:
    await session.execute(
        update(Consultation)
        .where(*where, Consultation.status.in_(("requested", "confirmed")), Consultation.end_time > now())
        .values(status="cancelled", share_case_id=None)
    )


def _view(row: Consultation, lawyer: Lawyer) -> dict[str, Any]:
    return {
        "id": row.id,
        "lawyerId": row.lawyer_id,
        "lawyerName": lawyer.full_name,
        "status": row.status,
        "startTime": row.start_time,
        "endTime": row.end_time,
        "priceIrr": row.price_irr,
        # Core takes payments only from an organisation, so Separ cannot charge a person yet
        "payment": "unavailable",
        "sharesCaseWhenConfirmed": row.share_case_id is not None,
    }


def slot(day: date, at: time) -> datetime:
    """The start of a consultation, given in Tehran time."""
    start = datetime.combine(day, at.replace(tzinfo=None), tzinfo=TEHRAN)
    if not now() < start <= now() + _FURTHEST:
        raise Problem(422, "validation-error", "Choose a time within the next 90 days")
    return start


async def request(
    session: AsyncSession,
    principal: Principal,
    *,
    lawyer_id: uuid.UUID,
    day: date,
    at: time,
    notes: str | None,
    share_case_id: uuid.UUID | None,
) -> dict[str, Any]:
    """Ask for a 30-minute slot, in Tehran time. The lawyer accepts it before anything is shared."""
    lawyer = await verified(session, lawyer_id)
    if lawyer.user_id == principal.sub:
        raise Problem(422, "validation-error", "You cannot book yourself")
    start = slot(day, at)
    if share_case_id is not None:
        await owned_case(session, principal.sub, share_case_id)
    await lock(session, f"calendar:{lawyer.id}")
    if await _taken(session, lawyer.id, start, principal.sub):
        raise Problem(409, "slot-unavailable", "This time is taken")
    row = Consultation(
        id=uuid.uuid4(),
        lawyer_id=lawyer.id,
        user_id=principal.sub,
        start_time=start,
        end_time=start + SLOT,
        status="requested",
        price_irr=lawyer.hourly_rate_irr // 2,
        notes_enc=(await cipher_for(session, principal.sub)).seal(notes) if notes else None,
        share_case_id=share_case_id,
    )
    session.add(row)
    await session.commit()
    if lawyer.user_id:
        await notify(
            lawyer.user_id,
            "consultation_requested",
            fa="یک درخواست مشاوره دارید.",
            en="You have a consultation request.",
            path="/desk",
            key=f"separ-consultation-requested-{row.id}",
        )
    return _view(row, lawyer)


async def _taken(session: AsyncSession, lawyer_id: uuid.UUID, start: datetime, user_id: str | None) -> bool:
    """A confirmed booking holds the time; an unanswered request blocks only the person who sent it."""
    held = Consultation.status == "confirmed"
    if user_id:
        held |= (Consultation.status == "requested") & (Consultation.user_id == user_id)
    query = select(Consultation.id).where(
        Consultation.lawyer_id == lawyer_id,
        Consultation.start_time < start + SLOT,
        Consultation.end_time > start,
        held,
    )
    return await session.scalar(query.limit(1)) is not None


async def booked(session: AsyncSession, user_id: str, offset: int = 0) -> list[dict[str, Any]]:
    rows = await session.execute(
        select(Consultation, Lawyer)
        .join(Lawyer, Lawyer.id == Consultation.lawyer_id)
        .where(Consultation.user_id == user_id)
        .order_by(Consultation.start_time.desc(), Consultation.id)
        .limit(200)
        .offset(offset)
    )
    return [_view(row, lawyer) for row, lawyer in rows]


async def search_booked(session: AsyncSession, user_id: str, query: str, cursor: uuid.UUID | None, limit: int) -> Page:
    """Match the identity and date shown to the person who booked, without opening private notes."""
    wanted = search_words(query)
    own = Consultation.user_id == user_id
    stmt = select(Consultation, Lawyer).join(Lawyer, Lawyer.id == Consultation.lawyer_id).where(own)
    if cursor:
        at = await session.scalar(select(Consultation.start_time).where(own, Consultation.id == cursor))
        if at is None:
            raise Problem(422, "validation-error", "This page address is not valid")
        stmt = stmt.where(
            (Consultation.start_time < at) | ((Consultation.start_time == at) & (Consultation.id > cursor))
        )
    stmt = stmt.order_by(Consultation.start_time.desc(), Consultation.id)
    rows = await session.stream(stmt.execution_options(yield_per=64))
    matches: list[dict[str, Any]] = []
    try:
        async for row, lawyer in rows:
            start = row.start_time.astimezone(TEHRAN)
            text = search_text(lawyer.full_name, f"{start:%Y-%m-%d %H:%M}", jalali(start.date()))
            if all(word in text for word in wanted):
                if len(matches) == limit:
                    return Page(matches, str(matches[-1]["id"]))
                matches.append(_view(row, lawyer))
    finally:
        await rows.close()
    return Page(matches, None)


async def received(session: AsyncSession, principal: Principal, offset: int = 0) -> list[dict[str, Any]]:
    """The lawyer's calendar, with what each person wrote to them. The person's account id stays out."""
    lawyer = await mine(session, principal.sub)
    rows = (
        await session.scalars(
            select(Consultation)
            .where(Consultation.lawyer_id == lawyer.id)
            .order_by(Consultation.start_time.desc(), Consultation.id)
            .limit(200)
            .offset(offset)
        )
    ).all()
    await load_ciphers(session, {row.user_id for row in rows})
    out = []
    for row in rows:
        live = row.status in ("requested", "confirmed")
        notes = (await cipher_for(session, row.user_id)).open(row.notes_enc) if row.notes_enc and live else None
        out.append(_view(row, lawyer) | {"notes": notes})
    return out


async def _for_lawyer(
    session: AsyncSession, principal: Principal, consultation_id: uuid.UUID
) -> tuple[Consultation, Lawyer]:
    found = (
        await session.execute(
            select(Consultation, Lawyer)
            .join(Lawyer, Lawyer.id == Consultation.lawyer_id)
            .where(Consultation.id == consultation_id, Lawyer.user_id == principal.sub)
            .with_for_update(of=Consultation)
        )
    ).one_or_none()
    if found is None:
        raise not_found("Consultation")
    return found[0], found[1]


async def answer(
    session: AsyncSession, principal: Principal, consultation_id: uuid.UUID, *, accept: bool
) -> dict[str, Any]:
    row, lawyer = await _for_lawyer(session, principal, consultation_id)
    if row.status != "requested" or row.start_time <= now():
        raise Problem(409, "conflict", "This request can no longer be answered")
    if accept:
        if lawyer.status != "verified":
            raise Problem(403, "forbidden", "Your profile is not verified")
        await lock(session, f"calendar:{lawyer.id}")
        if await _taken(session, lawyer.id, row.start_time, None):
            raise Problem(409, "slot-unavailable", "You have another consultation at this time")
        row.status = "confirmed"
        if row.share_case_id:
            # what the person asked for when booking; a workspace is never involved
            await shares.add(
                session,
                case=await owned_case(session, row.user_id, row.share_case_id),
                lawyer=lawyer,
                consultation=row,
                scope="full",
            )
    else:
        row.status = "declined"
    row.share_case_id = None
    await session.commit()
    await notify(
        row.user_id,
        "consultation_answered",
        fa="وکیل به درخواست مشاورهٔ شما جواب داد.",
        en="The lawyer answered your consultation request.",
        path="/consultations",
        key=f"separ-consultation-answered-{row.id}",
    )
    return _view(row, lawyer)


async def cancel(session: AsyncSession, principal: Principal, consultation_id: uuid.UUID) -> dict[str, Any]:
    """By the person or the lawyer. A case shared because of this consultation closes with it."""
    found = (
        await session.execute(
            select(Consultation, Lawyer)
            .join(Lawyer, Lawyer.id == Consultation.lawyer_id)
            .where(
                Consultation.id == consultation_id,
                (Consultation.user_id == principal.sub) | (Lawyer.user_id == principal.sub),
            )
            .with_for_update(of=Consultation)
        )
    ).one_or_none()
    if found is None:
        raise not_found("Consultation")
    row, lawyer = found
    if row.status not in ("requested", "confirmed"):
        raise Problem(409, "conflict", f"This consultation is {row.status}")
    row.status, row.share_case_id = "cancelled", None
    await shares.revoke_where(session, CaseShare.consultation_id == row.id, reason="consultation_cancelled")
    await session.commit()
    return _view(row, lawyer)
