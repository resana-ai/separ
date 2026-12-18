"""Reviewing a contract: Core reads the file, the rules in ``domain.rules`` judge it."""

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from separ_api import outbox
from separ_api.core_auth import Principal
from separ_api.core_client import CoreError, get_core_client
from separ_api.crypto import Cipher, cipher_for
from separ_api.domain.changes import compare as compare_lines
from separ_api.domain.negotiation import negotiation_text
from separ_api.domain.rules import (
    BY_ID,
    ITEMS_BY_CODE,
    RULE_PACK_DATE,
    RULE_PACK_SIGNED_OFF,
    RULE_PACK_VERSION,
    analyze,
)
from separ_api.domain.terms_reader import read_terms
from separ_api.errors import Problem
from separ_api.models import (
    Case,
    CaseDocument,
    Clause,
    Flag,
    Lawyer,
    MissingItem,
    NegotiationDraft,
    Opinion,
    Provision,
    Review,
)
from separ_api.services import quota
from separ_api.services.cases import owned_case, queue_review
from separ_api.services.common import DISCLAIMER, log, not_found, notify, now

_LEASE = timedelta(minutes=5)  # longer than Core may take to read a file
_GIVE_UP = timedelta(hours=6)


async def owned_review(session: AsyncSession, user_id: str, review_id: uuid.UUID) -> Review:
    review = await session.scalar(select(Review).where(Review.id == review_id, Review.user_id == user_id))
    if review is None:
        raise not_found("Review")
    return review


async def latest(session: AsyncSession, case: Case, document_id: uuid.UUID | None = None) -> Review:
    query = select(Review).where(Review.case_id == case.id).order_by(Review.created_at.desc()).limit(1)
    review = await session.scalar(query.where(Review.document_id == document_id) if document_id else query)
    if review is None:
        raise not_found("Review")
    return review


async def rerun(session: AsyncSession, principal: Principal, case_id: uuid.UUID) -> Review:
    await owned_case(session, principal.sub, case_id)
    await quota.prepare(session, principal)
    case = await owned_case(session, principal.sub, case_id, for_update=True)
    document = await session.scalar(
        select(CaseDocument).where(CaseDocument.case_id == case.id).order_by(CaseDocument.version.desc()).limit(1)
    )
    if document is None:
        raise Problem(409, "no-document", "Upload a document first")
    busy = select(Review.id).where(Review.document_id == document.id, Review.status.in_(("queued", "running")))
    if await session.scalar(busy.limit(1)):
        raise Problem(409, "review-in-progress", "This document is being reviewed already")
    review = await queue_review(session, principal, document)
    await session.commit()
    return review


async def findings(session: AsyncSession, review: Review) -> tuple[list[tuple[Flag, Clause]], list[str]]:
    flags = await session.execute(
        select(Flag, Clause)
        .join(Clause, Clause.id == Flag.clause_id)
        .where(Flag.review_id == review.id)
        .order_by(Clause.position, Flag.rule_id)
    )
    missing = await session.scalars(select(MissingItem.item_code).where(MissingItem.review_id == review.id))
    return [(flag, clause) for flag, clause in flags], sorted(missing)


async def terms_found(session: AsyncSession, case: Case) -> list[dict[str, Any]]:
    """What the newest document that was read states about pay and time; empty when there is none."""
    review = await session.scalar(
        select(Review)
        .where(Review.case_id == case.id, Review.status == "completed")
        .order_by(Review.created_at.desc())
        .limit(1)
    )
    if review is None:
        return []
    cipher = await cipher_for(session, case.user_id)
    rows = await session.scalars(select(Clause).where(Clause.review_id == review.id).order_by(Clause.position))
    return read_terms([(c.label, cipher.open(c.text_enc)) for c in rows])


async def clauses(session: AsyncSession, review: Review) -> dict[str, Any]:
    """Every clause in order with what was found in it, and the approved legal text behind each article cited."""
    flags, _ = await findings(session, review)
    cipher = await cipher_for(session, review.user_id)
    rows = await session.scalars(select(Clause).where(Clause.review_id == review.id).order_by(Clause.position))
    found: dict[uuid.UUID, list[dict[str, Any]]] = {}
    for flag, clause in flags:
        rule = BY_ID[flag.rule_id]
        found.setdefault(clause.id, []).append(
            {"title": rule.title, "severity": flag.severity, "citation": rule.citation}
        )
    cited = {f["citation"] for items in found.values() for f in items}
    texts = await session.scalars(
        select(Provision).where(Provision.label.in_(cited), Provision.status == "published").order_by(Provision.label)
    )
    return {
        "items": [
            {"id": c.id, "label": c.label, "text": cipher.open(c.text_enc), "findings": found.get(c.id, [])}
            for c in rows
        ],
        "sources": [
            {
                "label": p.label,
                "title": p.title,
                "content": p.content,
                "text_kind": p.text_kind,
                "source": p.source,
                "approved_on": p.updated_at.date(),
            }
            for p in texts
        ],
    }


async def opinions(
    session: AsyncSession, flag_ids: list[uuid.UUID], cipher: Cipher
) -> dict[uuid.UUID, list[dict[str, Any]]]:
    """What lawyers said about each finding. A lawyer who left Separ keeps no name here."""
    rows = await session.execute(
        select(Opinion, Lawyer)
        .join(Lawyer, Lawyer.id == Opinion.lawyer_id)
        .where(Opinion.flag_id.in_(flag_ids))
        .order_by(Opinion.created_at)
    )
    out: dict[uuid.UUID, list[dict[str, Any]]] = {}
    for opinion, lawyer in rows:
        out.setdefault(opinion.flag_id, []).append(
            {
                "lawyer_id": lawyer.id,
                "lawyer_name": lawyer.full_name or None,
                "verdict": opinion.verdict,
                "note": cipher.open(opinion.note_enc) if opinion.note_enc else None,
                "at": opinion.updated_at,
            }
        )
    return out


async def changes(session: AsyncSession, case: Case, before: int | None, after: int | None) -> dict[str, Any]:
    """Two versions of the case's document, by default the last two, with what each version's findings were."""
    rows = (
        await session.execute(
            select(CaseDocument, Review)
            .join(Review, Review.document_id == CaseDocument.id)
            .where(CaseDocument.case_id == case.id, Review.status == "completed")
            .order_by(CaseDocument.version, Review.created_at)
        )
    ).all()
    versions = {document.version: (document, review) for document, review in rows}  # the latest review of each
    if len(versions) < 2:
        raise Problem(409, "one-version", "Two reviewed versions are needed to compare them")
    known = sorted(versions)
    new = after if after is not None else known[-1]
    old = before if before is not None else next((v for v in reversed(known) if v < new), known[0])
    if old not in versions or new not in versions or old == new:
        raise not_found("Version")
    cipher = await cipher_for(session, case.user_id)

    async def read(version: int) -> tuple[list[tuple[str, str]], dict[str, dict[str, Any]]]:
        _, review = versions[version]
        lines = await session.scalars(select(Clause).where(Clause.review_id == review.id).order_by(Clause.position))
        flags, _ = await findings(session, review)
        source = {c.id: (c.label, cipher.open(c.text_enc)) for c in lines}
        rules: dict[str, dict[str, Any]] = {}
        for flag, clause in flags:
            rule = BY_ID[flag.rule_id]
            finding = rules.setdefault(
                flag.rule_id,
                {
                    "title": rule.title,
                    "severity": flag.severity,
                    "citation": rule.citation,
                    "evidence": [],
                },
            )
            label, text = source[clause.id]
            finding["evidence"].append({"version": version, "label": label, "text": text})
        return list(source.values()), rules

    (first, found_first), (second, found_second) = await read(old), await read(new)

    lines = compare_lines(first, second)
    return {
        "versions": known,
        "before": old,
        "after": new,
        "before_review_id": versions[old][1].id,
        "after_review_id": versions[new][1].id,
        "lines": lines,
        "counts": {k: sum(r["kind"] == k for r in lines) for k in ("same", "changed", "added", "removed")},
        "resolved": [found_first[i] for i in sorted(found_first.keys() - found_second.keys())],
        "new_findings": [found_second[i] for i in sorted(found_second.keys() - found_first.keys())],
    }


async def view(session: AsyncSession, review: Review, *, clause_text: bool = True) -> dict[str, Any]:
    """``clause_text=False`` leaves the contract's own words out, for an agent or a lawyer given the summary, and
    with them what a lawyer wrote about it."""
    case = await session.get_one(Case, review.case_id)
    out: dict[str, Any] = {
        "id": review.id,
        "case_id": review.case_id,
        "document_id": review.document_id,
        "status": review.status,
        "error_code": review.error_code,
        "coverage": case.coverage,
        "summary": None,
        "flags": [],
        "missing_items": [],
        "negotiation_text": None,
        "unreadable_pages": review.unreadable_pages,
        "rule_pack_version": review.rule_pack_version,
        "rules_written_on": RULE_PACK_DATE if review.rule_pack_version == RULE_PACK_VERSION else None,
        "rules_signed_off": RULE_PACK_SIGNED_OFF and review.rule_pack_version == RULE_PACK_VERSION,
        "completed_at": review.completed_at,
        "disclaimer": DISCLAIMER,
    }
    if review.status != "completed":
        return out
    flags, missing = await findings(session, review)
    cipher = await cipher_for(session, review.user_id)
    said = await opinions(session, [flag.id for flag, _ in flags], cipher)
    counts = review.counts or {}
    items = [ITEMS_BY_CODE[code] for code in missing]
    out["summary"] = {
        "conflicts": counts["conflict"],
        "high_risk": counts["high_risk"],
        "ambiguous": counts["ambiguous"],
        "info": counts["info"],
        "missing": counts["missing"],
    }
    for flag, clause in flags:
        rule = BY_ID[flag.rule_id]
        out["flags"].append(
            {
                "id": flag.id,
                "rule_id": rule.id,
                "severity": flag.severity,
                "title": rule.title,
                "clause_label": clause.label,
                **({"clause_quote": cipher.open(clause.text_enc)} if clause_text else {}),
                "explanation": rule.explanation,
                "citation": rule.citation,
                "recommendation": rule.recommendation,
                "user_status": flag.user_status,
                "opinions": [o if clause_text else o | {"note": None} for o in said.get(flag.id, [])],
            }
        )
    out["missing_items"] = [
        {"item_code": i.code, "title": i.title, "description": i.description, "citation": i.citation} for i in items
    ]
    out["negotiation_text"] = negotiation_text([BY_ID[f.rule_id] for f, _ in flags if f.user_status == "open"], items)
    return out


async def set_flag(
    session: AsyncSession, principal: Principal, review_id: uuid.UUID, flag_id: uuid.UUID, user_status: str
) -> None:
    review = await owned_review(session, principal.sub, review_id)
    flag = await session.scalar(select(Flag).where(Flag.id == flag_id, Flag.review_id == review.id))
    if flag is None:
        raise not_found("Flag")
    flag.user_status = user_status
    await session.commit()


async def draft(
    session: AsyncSession, principal: Principal, review_id: uuid.UUID, flag_ids: list[uuid.UUID] | None
) -> dict[str, Any]:
    """Save a message about the chosen flags, by default every open conflict and high risk. It is sent to no one."""
    review = await owned_review(session, principal.sub, review_id)
    if review.status != "completed":
        raise Problem(409, "review-not-completed", "The review has not finished")
    flags, missing = await findings(session, review)
    if flag_ids is None:
        chosen = [f for f, _ in flags if f.severity in ("conflict", "high_risk") and f.user_status == "open"]
    else:
        chosen = [f for f, _ in flags if f.id in flag_ids]
        if len(chosen) != len(set(flag_ids)):
            raise not_found("Flag")
    message = negotiation_text([BY_ID[f.rule_id] for f in chosen], [ITEMS_BY_CODE[code] for code in missing])
    if not message:
        raise Problem(409, "nothing-to-negotiate", "The review found nothing to ask the employer about")
    cipher = await cipher_for(session, principal.sub)
    row = NegotiationDraft(
        id=uuid.uuid4(),
        review_id=review.id,
        user_id=principal.sub,
        text_enc=cipher.seal(message),
        flag_ids=[str(f.id) for f in chosen],
    )
    session.add(row)
    await session.commit()
    return {"id": row.id, "review_id": review.id, "text": message, "flag_ids": row.flag_ids, "disclaimer": DISCLAIMER}


async def drafts(session: AsyncSession, principal: Principal, review_id: uuid.UUID) -> list[dict[str, Any]]:
    review = await owned_review(session, principal.sub, review_id)
    cipher = await cipher_for(session, principal.sub)
    rows = await session.scalars(
        select(NegotiationDraft)
        .where(NegotiationDraft.review_id == review.id)
        .order_by(NegotiationDraft.created_at.desc())
    )
    return [
        {"id": d.id, "text": cipher.open(d.text_enc), "flag_ids": d.flag_ids, "created_at": d.created_at} for d in rows
    ]


async def _draft(session: AsyncSession, principal: Principal, draft_id: uuid.UUID) -> NegotiationDraft:
    row = await session.scalar(
        select(NegotiationDraft).where(NegotiationDraft.id == draft_id, NegotiationDraft.user_id == principal.sub)
    )
    if row is None:
        raise not_found("Draft")
    return row


async def edit_draft(session: AsyncSession, principal: Principal, draft_id: uuid.UUID, text: str) -> None:
    (await _draft(session, principal, draft_id)).text_enc = (await cipher_for(session, principal.sub)).seal(text)
    await session.commit()


async def delete_draft(session: AsyncSession, principal: Principal, draft_id: uuid.UUID) -> None:
    await session.delete(await _draft(session, principal, draft_id))
    await session.commit()


# ---- the worker's side ---------------------------------------------------------------------------


async def _claim(maker: async_sessionmaker[AsyncSession]) -> tuple[uuid.UUID, str, str] | None:
    """The next due review, taken for ``_LEASE``. One whose worker died becomes due again when that runs out."""
    async with maker() as session, session.begin():
        review = await session.scalar(
            select(Review)
            .where(
                Review.status.in_(("queued", "running")),
                Review.next_attempt_at <= now(),
            )
            .order_by(Review.next_attempt_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if review is None:
            return None
        document = await session.get_one(CaseDocument, review.document_id)
        review.status, review.attempts, review.next_attempt_at = "running", review.attempts + 1, now() + _LEASE
        return review.id, document.file_id, document.content_type


async def process_next(maker: async_sessionmaker[AsyncSession]) -> bool:
    """Run one due review. False when there is none."""
    claimed = await _claim(maker)
    if claimed is None:
        return False
    review_id, file_id, content_type = claimed
    try:
        if content_type == "text/plain":
            parsed: dict[str, Any] = {"status": "parsed", "text": await get_core_client().text_file(file_id)}
        else:
            parsed = await get_core_client().parse_document(file_id=file_id, kind="contract")
    except CoreError as exc:
        waiting = exc.status >= 500 or exc.status in (401, 408, 429) or exc.code == "scan_pending"
        code = "file-infected" if exc.status == 451 else "document-rejected"
        await _postpone_or_fail(maker, review_id, None if waiting else code)
        return True
    pages = [str(page) for page in parsed.get("pages") or []]
    text = str(parsed.get("text") or "\n\n".join(pages))
    if parsed.get("status") != "parsed" or not text.strip():
        await _postpone_or_fail(maker, review_id, "document-unreadable")
        return True
    await _complete(maker, review_id, text, [n for n, page in enumerate(pages, start=1) if not page.strip()])
    return True


async def _postpone_or_fail(maker: async_sessionmaker[AsyncSession], review_id: uuid.UUID, code: str | None) -> None:
    """``code`` ends the review. Without one it waits and tries again, for up to six hours. A failed review
    does not count towards the monthly limit."""
    async with maker() as session, session.begin():
        review = await session.get(Review, review_id, with_for_update=True)
        if review is None:  # the case was deleted meanwhile
            return
        if code is None and review.created_at > now() - _GIVE_UP:
            review.status = "queued"
            review.next_attempt_at = now() + timedelta(seconds=min(10 * 2**review.attempts, 900))
            return
        review.status, review.error_code = "failed", code or "core-unavailable"
        (await session.get_one(CaseDocument, review.document_id)).status = "failed"
        await quota.refund(session, quota.REVIEW, review.id)
        user_id, case_id = review.user_id, review.case_id
    log.info("review %s failed: %s", review_id, code or "core-unavailable")
    await notify(
        user_id,
        "review_failed",
        fa="بررسی سند شما انجام نشد. برای دیدن دلیل، وارد شوید.",
        en="Your document could not be reviewed. Sign in to see why.",
        path=f"/cases/{case_id}",
        key=f"separ-review-failed-{review_id}",
    )


async def _complete(
    maker: async_sessionmaker[AsyncSession], review_id: uuid.UUID, text: str, unreadable: list[int]
) -> None:
    analysis = analyze(text)
    async with maker() as session, session.begin():
        review = await session.get(Review, review_id, with_for_update=True)
        if review is None or review.status != "running":
            return
        cipher = await cipher_for(session, review.user_id)
        clauses = [
            Clause(id=uuid.uuid4(), review_id=review.id, position=n, label=label, text_enc=cipher.seal(body))
            for n, (label, body) in enumerate(analysis.clauses)
        ]
        session.add_all(clauses)
        await session.flush()
        session.add_all(
            Flag(review_id=review.id, clause_id=clauses[index].id, rule_id=rule.id, severity=rule.severity)
            for rule, index in analysis.flags
        )
        session.add_all(MissingItem(review_id=review.id, item_code=item.code) for item in analysis.missing)
        (await session.get_one(CaseDocument, review.document_id)).status = "parsed"
        finished = now()
        review.status, review.counts, review.completed_at = "completed", analysis.counts, finished
        review.unreadable_pages, review.rule_pack_version = unreadable, RULE_PACK_VERSION
        review.duration_ms = int((finished - review.created_at).total_seconds() * 1000)
        outbox.publish(
            session,
            "separ.review.completed",
            case_id=str(review.case_id),
            subject=f"review/{review.id}",
            data={
                "review_id": str(review.id),
                "case_id": str(review.case_id),
                "user_id": review.user_id,
                "counts": analysis.counts,
                "rule_pack_version": RULE_PACK_VERSION,
                "duration_ms": review.duration_ms,
                "completed_at": finished.isoformat(),
            },
        )
        user_id, case_id = review.user_id, review.case_id
    await notify(
        user_id,
        "review_completed",
        fa="بررسی سند شما آماده است.",
        en="Your document review is ready.",
        path=f"/cases/{case_id}",
        key=f"separ-review-{review_id}",
    )
