"""Sharing a case with a lawyer. Only the owner shares, only a verified lawyer with a confirmed consultation
reads, and access ends at once when the owner revokes it or the time runs out.
"""

import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.core_auth import Principal
from separ_api.core_client import CoreError, get_core_client
from separ_api.crypto import cipher_for
from separ_api.errors import Problem
from separ_api.models import (
    Case,
    CaseDocument,
    CaseShare,
    Clause,
    Consultation,
    Flag,
    Lawyer,
    Opinion,
    Review,
    ShareAccess,
)
from separ_api.services import reviews
from separ_api.services.cases import documents, file_link, owned_case
from separ_api.services.common import not_found, notify, now, queue_cleanup

DEFAULT_DAYS = timedelta(days=7)
MAX_DAYS = timedelta(days=30)


async def consultation_with(session: AsyncSession, user_id: str, lawyer_id: uuid.UUID) -> Consultation | None:
    """The person's confirmed consultation with this lawyer that is ahead, or ended less than 30 days ago."""
    return await session.scalar(
        select(Consultation)
        .where(
            Consultation.user_id == user_id,
            Consultation.lawyer_id == lawyer_id,
            Consultation.status == "confirmed",
            Consultation.end_time > now() - MAX_DAYS,
        )
        .order_by(Consultation.end_time.desc())
        .limit(1)
    )


def _live() -> tuple[Any, ...]:
    return CaseShare.revoked_at.is_(None), CaseShare.expires_at > now()


async def plan(
    session: AsyncSession,
    user_id: str,
    *,
    case_id: uuid.UUID,
    lawyer_id: uuid.UUID,
    scope: str,
    document_ids: list[uuid.UUID],
    expires_at: datetime | None,
) -> tuple[Case, Lawyer, Consultation, datetime]:
    """Check everything a share needs, without making it."""
    case = await owned_case(session, user_id, case_id)
    lawyer = await session.scalar(select(Lawyer).where(Lawyer.id == lawyer_id, Lawyer.status == "verified"))
    if lawyer is None:
        raise not_found("Lawyer")
    consultation = await consultation_with(session, user_id, lawyer.id)
    if consultation is None:
        raise Problem(409, "consultation-required", "Book a consultation the lawyer confirms before sharing")
    known = {d.id for d in await documents(session, case)}
    if scope == "selected" and not document_ids:
        raise Problem(422, "validation-error", "Choose the documents to share")
    if not set(document_ids) <= known:
        raise not_found("Document")
    end = expires_at or max(consultation.end_time, now()) + DEFAULT_DAYS
    if not now() < end <= max(consultation.end_time, now()) + MAX_DAYS:
        raise Problem(422, "validation-error", "Access can last at most 30 days after the consultation")
    return case, lawyer, consultation, end


async def add(
    session: AsyncSession,
    *,
    case: Case,
    lawyer: Lawyer,
    consultation: Consultation,
    scope: str,
    document_ids: list[uuid.UUID] | None = None,
    allow_download: bool = False,
    expires_at: datetime | None = None,
    share_id: uuid.UUID | None = None,
    grant_id: str | None = None,
) -> CaseShare:
    """Create the share in the caller's transaction, in place of an earlier one with the same lawyer."""
    await session.get_one(Case, case.id, with_for_update=True)
    await revoke_where(session, CaseShare.case_id == case.id, CaseShare.lawyer_id == lawyer.id, reason="replaced")
    share = CaseShare(
        id=share_id or uuid.uuid4(),
        case_id=case.id,
        lawyer_id=lawyer.id,
        consultation_id=consultation.id,
        user_id=case.user_id,
        scope=scope,
        document_ids=[str(d) for d in document_ids or []] if scope == "selected" else [],
        allow_download=allow_download,
        expires_at=expires_at or consultation.end_time + DEFAULT_DAYS,
        grant_id=grant_id,
    )
    session.add(share)
    await session.flush()
    return share


async def _grant(share_id: uuid.UUID, case: Case, scope: str, org_id: str) -> str | None:
    """Record the consent in Core, which can only keep one inside a workspace that has Separ installed.
    Without one the share itself is the record. Core being down stops the share."""
    try:
        grant = await get_core_client().call(
            "POST",
            "/grants",
            org_id=org_id,
            key=f"separ-share-{share_id}",
            json={
                "org_id": org_id,
                "purpose": "lawyer_share",
                "user_id": case.user_id,
                "resource": f"separ:case:{case.id}",
                "scope": [scope],
            },
        )
    except CoreError as exc:
        if exc.status in (403, 404):
            return None
        raise
    return str(grant["grant_id"])


async def create(
    session: AsyncSession,
    principal: Principal,
    *,
    case_id: uuid.UUID,
    lawyer_id: uuid.UUID,
    scope: str,
    document_ids: list[uuid.UUID],
    allow_download: bool,
    expires_at: datetime | None,
) -> CaseShare:
    case, lawyer, consultation, end = await plan(
        session,
        principal.sub,
        case_id=case_id,
        lawyer_id=lawyer_id,
        scope=scope,
        document_ids=document_ids,
        expires_at=expires_at,
    )
    share_id = uuid.uuid4()
    await session.commit()  # no connection and no lock is held while Core records the consent
    grant_id = await _grant(share_id, case, scope, principal.org_id) if principal.org_id else None
    try:
        share = await add(
            session,
            case=case,
            lawyer=lawyer,
            consultation=consultation,
            scope=scope,
            document_ids=document_ids,
            allow_download=allow_download,
            expires_at=end,
            share_id=share_id,
            grant_id=grant_id,
        )
        await session.commit()
    except Exception:
        await session.rollback()
        queue_cleanup(session, "grant", grant_id)
        await session.commit()
        raise
    if lawyer.user_id:
        await notify(
            lawyer.user_id,
            "case_shared",
            fa="یک پرونده با شما به اشتراک گذاشته شد.",
            en="A case was shared with you.",
            path="/desk",
            key=f"separ-case-shared-{share.id}",
        )
    return share


async def revoke_where(session: AsyncSession, *where: Any, reason: str) -> int:
    """Close the matching live shares in the caller's transaction."""
    rows = (await session.scalars(select(CaseShare).where(CaseShare.revoked_at.is_(None), *where))).all()
    for share in rows:
        share.revoked_at, share.revoke_reason = now(), reason
        queue_cleanup(session, "grant", share.grant_id)
    await session.flush()
    return len(rows)


async def revoke(session: AsyncSession, principal: Principal, share_id: uuid.UUID) -> None:
    share = await session.scalar(select(CaseShare).where(CaseShare.id == share_id, CaseShare.user_id == principal.sub))
    if share is None:
        raise not_found("Share")
    await revoke_where(session, CaseShare.id == share.id, reason="revoked_by_owner")
    await session.commit()


def owner_view(share: CaseShare, lawyer: Lawyer, seen: list[ShareAccess]) -> dict[str, Any]:
    active = share.revoked_at is None and share.expires_at > now()
    return {
        "id": share.id,
        "case_id": share.case_id,
        "lawyer_id": share.lawyer_id,
        "lawyer_name": lawyer.full_name,
        "scope": share.scope,
        "document_ids": share.document_ids,
        "allow_download": share.allow_download,
        "expires_at": share.expires_at,
        "status": "active" if active else "revoked" if share.revoked_at else "expired",
        "accesses": [{"action": a.action, "document_id": a.document_id, "at": a.created_at} for a in seen],
    }


async def for_case(session: AsyncSession, user_id: str, case_id: uuid.UUID) -> list[dict[str, Any]]:
    case = await owned_case(session, user_id, case_id)
    rows = (
        await session.execute(
            select(CaseShare, Lawyer)
            .join(Lawyer, Lawyer.id == CaseShare.lawyer_id)
            .where(CaseShare.case_id == case.id)
            .order_by(CaseShare.created_at.desc())
        )
    ).all()
    seen = (
        await session.scalars(
            select(ShareAccess)
            .where(ShareAccess.share_id.in_([s.id for s, _ in rows]))
            .order_by(ShareAccess.created_at.desc())
        )
    ).all()
    return [owner_view(share, lawyer, [a for a in seen if a.share_id == share.id]) for share, lawyer in rows]


# ---- the lawyer's side ---------------------------------------------------------------------------


async def _shared(session: AsyncSession, principal: Principal, share_id: uuid.UUID) -> CaseShare:
    share = await session.scalar(
        select(CaseShare)
        .join(Lawyer, Lawyer.id == CaseShare.lawyer_id)
        .where(CaseShare.id == share_id, Lawyer.user_id == principal.sub)
    )
    if share is None:
        raise not_found("Share")
    lawyer = await session.get_one(Lawyer, share.lawyer_id)
    if share.revoked_at is not None or share.expires_at <= now() or lawyer.status != "verified":
        raise Problem(403, "share-inactive", "Access to this case has ended")
    return share


async def _opened(session: AsyncSession, principal: Principal, share_id: uuid.UUID) -> CaseShare:
    share = await _shared(session, principal, share_id)
    if share.no_conflict_at is None:
        raise Problem(428, "conflict-declaration-required", "Declare that you have no conflict of interest first")
    return share


async def with_lawyer(session: AsyncSession, principal: Principal) -> list[dict[str, Any]]:
    rows = await session.scalars(
        select(CaseShare)
        .join(Lawyer, Lawyer.id == CaseShare.lawyer_id)
        .where(Lawyer.user_id == principal.sub, Lawyer.status == "verified", *_live())
        .order_by(CaseShare.created_at.desc())
    )
    return [
        {
            "id": s.id,
            "scope": s.scope,
            "allow_download": s.allow_download,
            "expires_at": s.expires_at,
            "conflict_declared": s.no_conflict_at is not None,
        }
        for s in rows
    ]


async def declare_no_conflict(session: AsyncSession, principal: Principal, share_id: uuid.UUID) -> None:
    share = await _shared(session, principal, share_id)
    share.no_conflict_at = share.no_conflict_at or now()
    await session.commit()


def _shows(share: CaseShare, document: CaseDocument) -> bool:
    return share.scope == "full" or (share.scope == "selected" and str(document.id) in share.document_ids)


async def _shown_reviews(session: AsyncSession, share: CaseShare, everything: list[CaseDocument]) -> list[Review]:
    """The latest finished review of each document the lawyer sees; for ``summary`` that of the newest document."""
    out = []
    for document in everything[:1] if share.scope == "summary" else [d for d in everything if _shows(share, d)]:
        review = await session.scalar(
            select(Review)
            .where(Review.document_id == document.id, Review.status == "completed")
            .order_by(Review.created_at.desc())
            .limit(1)
        )
        if review is not None:
            out.append(review)
    return out


async def give_opinion(
    session: AsyncSession,
    principal: Principal,
    share_id: uuid.UUID,
    flag_id: uuid.UUID,
    verdict: str | None,
    note: str | None,
) -> None:
    """The lawyer's view of one finding, or its withdrawal when ``verdict`` is None. The owner keeps it after the
    access ends."""
    share = await _opened(session, principal, share_id)
    case = await session.get_one(Case, share.case_id)
    shown = [r.id for r in await _shown_reviews(session, share, await documents(session, case))]
    if await session.scalar(select(Flag.id).where(Flag.id == flag_id, Flag.review_id.in_(shown))) is None:
        raise not_found("Flag")
    opinion = await session.scalar(
        select(Opinion).where(Opinion.flag_id == flag_id, Opinion.lawyer_id == share.lawyer_id).with_for_update()
    )
    if verdict is None:
        if opinion is not None:
            await session.delete(opinion)
        await session.commit()
        return
    if opinion is None:
        opinion = Opinion(id=uuid.uuid4(), flag_id=flag_id, lawyer_id=share.lawyer_id)
        session.add(opinion)
    opinion.verdict = verdict
    opinion.note_enc = (await cipher_for(session, case.user_id)).seal(note) if note else None
    await session.commit()
    await notify(
        case.user_id,
        "lawyer_opinion",
        fa="وکیل دربارهٔ یکی از یافته‌های بررسی شما نظر داد.",
        en="A lawyer gave an opinion on a finding in your review.",
        path=f"/cases/{case.id}",
        key=f"separ-opinion-{share.id}-{now():%Y%m%d%H}",  # one an hour, however many findings
    )


async def opinions_given(session: AsyncSession, lawyer_id: uuid.UUID) -> list[dict[str, Any]]:
    """For the lawyer's own export: what they wrote, without whose case it was."""
    rows = await session.execute(
        select(Opinion, Review.user_id)
        .join(Flag, Flag.id == Opinion.flag_id)
        .join(Review, Review.id == Flag.review_id)
        .where(Opinion.lawyer_id == lawyer_id)
        .order_by(Opinion.created_at)
    )
    return [
        {
            "verdict": o.verdict,
            "note": (await cipher_for(session, owner)).open(o.note_enc) if o.note_enc else None,
            "at": o.updated_at,
        }
        for o, owner in rows.all()
    ]


async def shared_case(session: AsyncSession, principal: Principal, share_id: uuid.UUID) -> dict[str, Any]:
    """What the owner chose. ``summary`` is findings without the contract's words; the title may name the
    employer, so it comes only with ``full``."""
    share = await _opened(session, principal, share_id)
    case = await session.get_one(Case, share.case_id)
    cipher = await cipher_for(session, case.user_id)
    everything = await documents(session, case)
    visible = [d for d in everything if _shows(share, d)]
    out: dict[str, Any] = {
        "id": share.id,
        "scope": share.scope,
        "expires_at": share.expires_at,
        "allow_download": share.allow_download,
        "kind": case.kind,
        "coverage": case.coverage,
        "title": cipher.open(case.title_enc) if share.scope == "full" else None,
        "documents": [
            {"id": d.id, "version": d.version, "content_type": d.content_type, "status": d.status} for d in visible
        ],
        "reviews": [],
    }
    for review in await _shown_reviews(session, share, everything):
        view = await reviews.view(session, review, clause_text=share.scope != "summary")
        said = await reviews.opinions(session, [f["id"] for f in view["flags"]], cipher)
        for flag in view["flags"]:
            # each lawyer answers without seeing what another one said
            flag["opinions"] = [o for o in said.get(flag["id"], []) if o["lawyer_id"] == share.lawyer_id]
        out["reviews"].append({k: v for k, v in view.items() if k not in ("case_id", "negotiation_text")})
    session.add(ShareAccess(share_id=share.id, action="opened"))
    await session.commit()
    return out


async def shared_document(
    session: AsyncSession, principal: Principal, share_id: uuid.UUID, document_id: uuid.UUID
) -> dict[str, Any]:
    """The document's text; the file itself only when the owner allowed downloading."""
    share = await _opened(session, principal, share_id)
    document = await session.scalar(
        select(CaseDocument).where(CaseDocument.id == document_id, CaseDocument.case_id == share.case_id)
    )
    if document is None or not _shows(share, document):
        raise not_found("Document")
    cipher = await cipher_for(session, share.user_id)
    review = await session.scalar(
        select(Review.id)
        .where(Review.document_id == document.id, Review.status == "completed")
        .order_by(Review.created_at.desc())
        .limit(1)
    )
    clauses = await session.scalars(
        select(Clause).where(Clause.review_id == review).order_by(Clause.position)
        if review
        else select(Clause).limit(0)
    )
    read = [{"label": c.label, "text": cipher.open(c.text_enc)} for c in clauses]
    out = {
        "id": document.id,
        "clauses": read,
        "download_url": await file_link(document, download=True) if share.allow_download else None,
    }
    action = "download" if share.allow_download else "document"
    session.add(ShareAccess(share_id=share.id, action=action, document_id=document.id))
    await session.commit()
    return out
