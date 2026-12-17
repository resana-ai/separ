"""A person's cases and the contracts in them."""

import hashlib
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Select, func, literal, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api import outbox
from separ_api.core_auth import Principal
from separ_api.core_client import CoreError, get_core_client
from separ_api.crypto import cipher_for
from separ_api.domain.text import search_text, search_words
from separ_api.errors import Problem
from separ_api.models import Case, CaseDocument, CaseShare, Reminder, Review
from separ_api.services import quota
from separ_api.services.common import PAGE, Page, newest, not_found, now, queue_cleanup
from separ_api.services.history import newest_matches
from separ_api.services.reference import TEHRAN

MAX_BYTES = 15 * 1024 * 1024  # Core's own limit
CONTENT_TYPES = {
    "application/pdf": "pdf",
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
    "text/plain": "txt",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
}
# labour law covers employees; article 188 leaves state employment out, and a contractor is not a worker
_COVERAGE = {"employee": "labor_law", "contractor": "not_covered", "government": "not_covered"}


async def owned_case(session: AsyncSession, user_id: str, case_id: uuid.UUID, *, for_update: bool = False) -> Case:
    query = select(Case).where(Case.id == case_id, Case.user_id == user_id)
    case = await session.scalar(query.with_for_update() if for_update else query)
    if case is None:
        raise not_found("Case")
    return case


async def create(
    session: AsyncSession,
    principal: Principal,
    *,
    title: str,
    kind: str,
    employment_type: str,
    reminder_id: uuid.UUID | None = None,
    source: str = "direct",
    terms: dict[str, Any] | None = None,
    handover_id: uuid.UUID | None = None,
) -> Case:
    """``reminder_id`` names the news of another product this case answers; that news is then done."""
    cipher = await cipher_for(session, principal.sub)
    news = None
    if reminder_id:
        mine = select(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == principal.sub)
        news = await session.scalar(mine.where(Reminder.kind != "deadline").with_for_update())
        if news is None:
            raise not_found("Reminder")
    case = Case(
        id=uuid.uuid4(),
        user_id=principal.sub,
        kind=kind,
        title_enc=cipher.seal(title),
        status="open",
        employment_type=employment_type,
        coverage=_COVERAGE.get(employment_type, "unknown"),
        source=news.source if news else source,
        terms_enc=cipher.seal_json(terms) if terms else None,
        handover_id=handover_id,
    )
    session.add(case)
    if news:
        await session.flush()
        news.case_id, news.status = case.id, "done"
    outbox.publish(
        session,
        "separ.case.created",
        case_id=str(case.id),
        subject=f"case/{case.id}",
        data={
            "case_id": str(case.id),
            "user_id": case.user_id,
            "kind": case.kind,
            "employment_type": case.employment_type,
            "coverage": case.coverage,
            "source": case.source,
            "created_at": now().isoformat(),
        },
    )
    await session.commit()
    return case


def _chosen(user_id: str, kind: str | None, status: str | None) -> Select[Case]:
    query = select(Case).where(Case.user_id == user_id)
    if kind:
        query = query.where(Case.kind == kind)
    if status:
        query = query.where(Case.status == status)
    return query


async def options(session: AsyncSession, user_id: str, query: str | None, cursor: uuid.UUID | None, limit: int) -> Page:
    cipher = await cipher_for(session, user_id)
    owned = _chosen(user_id, None, "open")

    def describe(row: Case) -> tuple[str, dict[str, Any]]:
        title = cipher.open(row.title_enc)
        return search_text(title), {"id": row.id, "title": title}

    return await newest_matches(session, owned, Case.updated_at, query, cursor, limit, describe)


async def count(session: AsyncSession, user_id: str, *, kind: str | None = None, status: str | None = None) -> int:
    return await session.scalar(select(func.count()).select_from(_chosen(user_id, kind, status).subquery())) or 0


async def named(
    session: AsyncSession, user_id: str, words: str, *, kind: str | None = None, status: str | None = None
) -> list[uuid.UUID]:
    """All of the person's cases whose title has the words. Titles are kept encrypted, so the database cannot look
    into them; they are opened here, every one of the person's and nobody else's."""
    wanted = search_words(words)
    cipher = await cipher_for(session, user_id)
    rows = await session.execute(_chosen(user_id, kind, status).with_only_columns(Case.id, Case.title_enc))
    found = []
    for case_id, sealed in rows:
        title = search_text(cipher.open(sealed))
        if all(word in title for word in wanted):
            found.append(case_id)
    return found


def neutral_title(created: datetime) -> str:
    """What an agent calls a case: the person's own title may name an employer or the dispute."""
    return f"پروندهٔ {created.astimezone(TEHRAN):%Y-%m-%d}"


async def search(
    session: AsyncSession, user_id: str, words: str, limit: int, *, own_words: bool, offset: int = 0
) -> tuple[int, list[tuple[uuid.UUID, str]]]:
    """Number and newest of the person's cases with these words in the title shown: their own, or the neutral one."""
    wanted = search_words(words)
    if not wanted or not any(c.isalnum() for c in words):
        return 0, []
    # A delegated search needs neither a decryption key nor stored titles.
    cipher = await cipher_for(session, user_id) if own_words else None
    rows = await session.stream(
        _chosen(user_id, None, None)
        .with_only_columns(Case.id, Case.title_enc if own_words else literal(None), Case.created_at)
        .order_by(Case.updated_at.desc(), Case.id)
        .execution_options(yield_per=500)
    )
    total = 0
    found: list[tuple[uuid.UUID, str]] = []
    async for case_id, sealed, created in rows:
        title = cipher.open(sealed) if cipher is not None and sealed is not None else neutral_title(created)
        spelled = search_text(title)
        if all(word in spelled for word in wanted):
            if offset <= total < offset + limit:
                found.append((case_id, title))
            total += 1
    return total, found


async def listing(
    session: AsyncSession,
    user_id: str,
    *,
    kind: str | None = None,
    status: str | None = None,
    oldest: bool = False,
    cursor: str | None = None,
    limit: int = PAGE,
    ids: list[uuid.UUID] | None = None,
) -> tuple[list[tuple[Case, Review | None]], str | None]:
    query = _chosen(user_id, kind, status)
    if ids is not None:
        query = query.where(Case.id.in_(ids))
    cases, following = await newest(session, query, Case.updated_at, cursor, limit, oldest=oldest)
    latest = await session.scalars(
        select(Review)
        .where(Review.case_id.in_([c.id for c in cases]))
        .ext(distinct_on(Review.case_id))
        .order_by(Review.case_id, Review.created_at.desc())
    )
    reviews = {review.case_id: review for review in latest}
    return [(case, reviews.get(case.id)) for case in cases], following


async def view(session: AsyncSession, case: Case, review: Review | None = None) -> dict[str, Any]:
    cipher = await cipher_for(session, case.user_id)
    return {
        "id": case.id,
        "title": cipher.open(case.title_enc),
        "kind": case.kind,
        "status": case.status,
        "employment_type": case.employment_type,
        "coverage": case.coverage,
        "source": case.source,
        "has_terms": case.terms_enc is not None,
        "created_at": case.created_at,
        "updated_at": case.updated_at,
        "latest_review": {"id": review.id, "status": review.status, "counts": review.counts} if review else None,
    }


async def documents(session: AsyncSession, case: Case) -> list[CaseDocument]:
    return list(
        await session.scalars(
            select(CaseDocument).where(CaseDocument.case_id == case.id).order_by(CaseDocument.version.desc())
        )
    )


async def add_document(
    session: AsyncSession, principal: Principal, case_id: uuid.UUID, *, name: str, content_type: str, data: bytes
) -> CaseDocument:
    """Keep the file in Core and queue its review. The same file again is the same document."""
    case = await owned_case(session, principal.sub, case_id)
    if content_type not in CONTENT_TYPES:
        raise Problem(422, "unsupported-file", "PDF, DOCX, text or a PNG, JPEG or WebP picture is needed")
    if not data:
        raise Problem(422, "document-unreadable", "The file is empty")
    if len(data) > MAX_BYTES:
        raise Problem(413, "file-too-large", "The file is larger than 15 MB")
    digest = hashlib.sha256(data).hexdigest()
    same = select(CaseDocument).where(CaseDocument.case_id == case.id, CaseDocument.sha256 == digest)
    if existing := await session.scalar(same):
        return existing
    await quota.prepare(session, principal)
    await quota.ensure(session, principal, quota.REVIEW)
    cipher = await cipher_for(session, principal.sub)
    await session.commit()  # a file of 15 MB takes a while; no connection waits for it
    core = get_core_client()
    # a neutral name and no workspace: the file name may hold the employer's, and the case is the person's own
    stored = await core.store_file(
        name=f"document.{CONTENT_TYPES[content_type]}", content_type=content_type, data=data, purpose="separ_case"
    )
    file_id = str(stored["file_id"])
    try:
        if stored.get("scan") == "infected":
            raise Problem(422, "file-infected", "The virus scan rejected this file")
        await owned_case(session, principal.sub, case_id, for_update=True)
        if existing := await session.scalar(same):
            queue_cleanup(session, "file", file_id)
            await session.commit()
            return existing
        last = await session.scalar(select(func.max(CaseDocument.version)).where(CaseDocument.case_id == case.id))
        document = CaseDocument(
            id=uuid.uuid4(),
            case_id=case.id,
            file_id=file_id,
            name_enc=cipher.seal(name),
            content_type=content_type,
            size=len(data),
            sha256=digest,
            version=(last or 0) + 1,
            status="uploaded",
        )
        session.add(document)
        await session.flush()
        await queue_review(session, principal, document)
        case.updated_at = now()
        await session.commit()
    except Exception:
        await session.rollback()
        queue_cleanup(session, "file", file_id)
        await session.commit()
        raise
    return document


async def queue_review(session: AsyncSession, principal: Principal, document: CaseDocument) -> Review:
    review = Review(
        id=uuid.uuid4(),
        case_id=document.case_id,
        document_id=document.id,
        user_id=principal.sub,
        status="queued",
        attempts=0,
        unreadable_pages=[],
    )
    await quota.reserve(session, principal, quota.REVIEW, review.id)
    session.add(review)
    return review


async def purge(session: AsyncSession, case: Case, reason: str) -> None:
    """Delete the case with everything under it, in the caller's transaction. Lawyers lose access with it,
    and Core's files and grants are queued for deletion."""
    files = await session.scalars(select(CaseDocument.file_id).where(CaseDocument.case_id == case.id))
    grants = await session.scalars(select(CaseShare.grant_id).where(CaseShare.case_id == case.id))
    for file_id in files:
        queue_cleanup(session, "file", file_id)
    for grant_id in grants:
        queue_cleanup(session, "grant", grant_id)
    outbox.publish(
        session,
        "separ.case.deleted",
        case_id=str(case.id),
        subject=f"case/{case.id}",
        data={"case_id": str(case.id), "user_id": case.user_id, "reason": reason, "deleted_at": now().isoformat()},
    )
    await session.delete(case)


async def file_link(document: CaseDocument, *, download: bool = False) -> str:
    try:
        return await get_core_client().file_url(document.file_id, ttl=300, download=download)
    except CoreError as exc:
        if exc.status == 404:
            raise not_found("File") from exc
        raise
