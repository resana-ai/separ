"""The next steps for a person, worked out by rules from what they saved. No model is asked."""

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.core_auth import Principal
from separ_api.crypto import cipher_for
from separ_api.models import Case, DismissedAdvice, Flag, NegotiationDraft, Reminder, Review
from separ_api.services import negotiation
from separ_api.services.reference import today

SHOWN = 4
SOON = timedelta(days=7)


async def steps(session: AsyncSession, principal: Principal, case_id: uuid.UUID | None) -> list[dict[str, Any]]:
    """Most pressing first. Each names the rows it comes from, so the page can show why and link to them."""
    query = select(Case).where(Case.user_id == principal.sub, Case.status == "open").order_by(Case.updated_at.desc())
    cases = list(await session.scalars(query.where(Case.id == case_id) if case_id else query.limit(50)))
    cipher = await cipher_for(session, principal.sub)
    found: list[dict[str, Any]] = []

    def step(kind: str, key: object, case: Case | None = None, **evidence: Any) -> None:
        title = cipher.open(case.title_enc) if case else None
        found.append(
            {"key": f"{kind}:{key}", "kind": kind, "case_id": case.id if case else None, "case_title": title}
            | {"count": None, "date": None, "topic": None, "case_ids": []}
            | evidence
        )

    by_id = {case.id: case for case in cases}
    due = select(Reminder).where(
        Reminder.user_id == principal.sub,
        Reminder.kind == "deadline",
        Reminder.status == "open",
        Reminder.due_on.between(today(), today() + SOON),
    )
    for row in await session.scalars(
        (due.where(Reminder.case_id == case_id) if case_id else due).order_by(Reminder.due_on)
    ):
        about = by_id.get(row.case_id) if row.case_id else None
        step("deadline", row.id, about, date=row.due_on, topic=row.topic)

    latest = {
        review.case_id: review
        for review in await session.scalars(
            select(Review)
            .where(Review.case_id.in_(by_id), Review.status == "completed")
            .ext(distinct_on(Review.case_id))
            .order_by(Review.case_id, Review.created_at.desc())
        )
    }
    ids = [review.id for review in latest.values()]
    risks = await session.execute(
        select(Flag.review_id, func.count())
        .where(Flag.review_id.in_(ids), Flag.user_status == "open", Flag.severity.in_(("conflict", "high_risk")))
        .group_by(Flag.review_id)
    )
    risky = {review_id: count for review_id, count in risks}
    written = set(await session.scalars(select(NegotiationDraft.review_id).where(NegotiationDraft.review_id.in_(ids))))
    for case in cases:
        review = latest.get(case.id)
        if review and review.id in risky and review.id not in written:
            step("open_risks", review.id, case, count=risky[review.id], date=review.completed_at)
        plan = await negotiation.stored(session, case)
        if plan and not plan["message"]:
            step("write_message", case.id, case, date=case.updated_at)
        if case.kind == "offer" and case.terms_enc is None:
            step("enter_terms", case.id, case, date=case.created_at)
    offers = [case for case in cases if case.kind == "offer" and case.terms_enc][:4]
    if case_id is None and len(offers) > 1:
        key = uuid.uuid5(uuid.NAMESPACE_URL, ",".join(sorted(str(case.id) for case in offers)))
        step("compare_offers", key, count=len(offers), case_ids=[case.id for case in offers])

    dismissed = set(await session.scalars(select(DismissedAdvice.key).where(DismissedAdvice.user_id == principal.sub)))
    return [item for item in found if item["key"] not in dismissed]


async def dismiss(session: AsyncSession, principal: Principal, key: str) -> None:
    await session.execute(insert(DismissedAdvice).values(user_id=principal.sub, key=key).on_conflict_do_nothing())
    await session.commit()
