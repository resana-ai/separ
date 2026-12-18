"""Exporting and erasing everything Separ holds about a person."""

import json
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api import open_work
from separ_api.core_client import get_core_client
from separ_api.crypto import cipher_for
from separ_api.models import (
    AgentCall,
    Calculation,
    Case,
    CaseDocument,
    CaseShare,
    Consultation,
    DismissedAdvice,
    Lawyer,
    Letter,
    LinkedApplication,
    NegotiationDraft,
    OfferWeights,
    Question,
    RateWindow,
    Reminder,
    Review,
    ShareApproval,
    UsageEntry,
    UserKey,
)
from separ_api.services import (
    calculations,
    cases,
    lawyers,
    letters,
    negotiation,
    offers,
    questions,
    reminders,
    reviews,
    shares,
)


async def export(session: AsyncSession, user_id: str) -> dict[str, Any]:
    cipher = await cipher_for(session, user_id)
    out: dict[str, Any] = {"user_id": user_id, "cases": []}
    for case in (await session.scalars(select(Case).where(Case.user_id == user_id).order_by(Case.created_at))).all():
        found = (
            await session.scalars(select(Review).where(Review.case_id == case.id).order_by(Review.created_at))
        ).all()
        drafts = await session.scalars(
            select(NegotiationDraft)
            .join(Review, Review.id == NegotiationDraft.review_id)
            .where(Review.case_id == case.id)
        )
        terms = await offers.terms_of(session, case)
        out["cases"].append(
            await cases.view(session, case)
            | {
                "terms": terms.model_dump() if terms else None,
                "negotiation": await negotiation.stored(session, case),
                "documents": [
                    {"id": d.id, "name": cipher.open(d.name_enc), "version": d.version, "file_id": d.file_id}
                    for d in await cases.documents(session, case)
                ],
                "reviews": [await reviews.view(session, r) for r in found],
                "negotiation_drafts": [cipher.open(d.text_enc) for d in drafts],
                "shares": await shares.for_case(session, user_id, case.id),
            }
        )
    out["questions"] = (await questions.history(session, user_id)).items
    out["calculations"] = (await calculations.saved(session, user_id)).items
    out["letters"] = (await letters.listing(session, user_id)).items
    out["dismissed_advice"] = list(
        await session.scalars(select(DismissedAdvice.key).where(DismissedAdvice.user_id == user_id))
    )
    out["offer_weights"] = (await offers.weights_of(session, user_id)).model_dump()
    out["reminders"] = await reminders.listing(session, user_id, limit=None)
    booked = await session.scalars(select(Consultation).where(Consultation.user_id == user_id))
    out["consultations"] = [
        {
            "id": c.id,
            "start_time": c.start_time,
            "status": c.status,
            "price_irr": c.price_irr,
            "notes": cipher.open(c.notes_enc) if c.notes_enc else None,
        }
        for c in booked
    ]
    profile = await session.scalar(select(Lawyer).where(Lawyer.user_id == user_id))
    out["lawyer_profile"] = lawyers.own_view(profile) if profile else None
    out["opinions_given"] = await shares.opinions_given(session, profile.id) if profile else []
    return out


async def erase(session: AsyncSession, user_id: str, *, reason: str, keep_usage: bool = False) -> dict[str, int]:
    """Delete everything, in the caller's transaction. Files leave Core first, so a file that cannot be deleted
    stops the erasure and it is tried again. Doing it twice changes nothing.

    ``keep_usage`` keeps the count behind the monthly limits, for a person who stays: it holds no content, and
    without it deleting one's data would reset the limits."""
    core = get_core_client()
    files = (
        await session.scalars(
            select(CaseDocument.file_id).join(Case, Case.id == CaseDocument.case_id).where(Case.user_id == user_id)
        )
    ).all()
    for file_id in files:
        await core.delete_file(file_id)
    owned = (await session.scalars(select(Case).where(Case.user_id == user_id).with_for_update())).all()
    for case in owned:
        await cases.purge(session, case, reason)
    await session.flush()
    counts = {"cases": len(owned), "files": len(files)}
    await open_work.forget(session, user_id)
    await session.execute(delete(RateWindow).where(RateWindow.key == f"person:{user_id}"))
    models: list[Any] = [
        AgentCall,
        Question,
        Calculation,
        NegotiationDraft,
        Consultation,
        ShareApproval,
        Reminder,
        LinkedApplication,
        Letter,
        DismissedAdvice,
        OfferWeights,
        UserKey,
    ]
    for model in models if keep_usage else [*models, UsageEntry]:
        done = await session.execute(delete(model).where(model.user_id == user_id).returning(model.user_id))
        counts[model.__tablename__] = len(done.all())
    lawyer = await session.scalar(select(Lawyer).where(Lawyer.user_id == user_id).with_for_update())
    if lawyer is not None:
        # other people's consultations point at the row, so it stays without the person in it
        await shares.revoke_where(session, CaseShare.lawyer_id == lawyer.id, reason="lawyer_left")
        await lawyers.cancel_open(session, Consultation.lawyer_id == lawyer.id)
        await session.execute(
            update(Lawyer)
            .where(Lawyer.id == lawyer.id)
            .values(
                user_id=None,
                full_name="",
                bio=None,
                city=None,
                license_number="",
                license_authority="",
                search_text="",
                status="closed",
                status_reason=None,
                verified_at=None,
            )
        )
        counts["lawyer_profiles"] = 1
    return counts


async def store_export(session: AsyncSession, user_id: str) -> str:
    data = json.dumps(await export(session, user_id), ensure_ascii=False, default=str, indent=1).encode()
    stored = await get_core_client().store_file(
        name="separ-export.json", content_type="application/json", data=data, purpose="dsr_export"
    )
    return str(stored["file_id"])
