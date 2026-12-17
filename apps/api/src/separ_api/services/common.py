import base64
import logging
import uuid
from datetime import UTC, datetime
from typing import Any, NamedTuple

from sqlalchemy import Select, func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api import open_work
from separ_api.db import sessions
from separ_api.errors import Problem
from separ_api.models import CoreCleanup
from separ_api.settings import get_settings

log = logging.getLogger(__name__)

DISCLAIMER = "اطلاعات حقوقی، نه وکالت"


def now() -> datetime:
    return datetime.now(UTC)


def not_found(what: str) -> Problem:
    """The same answer for a missing row and for someone else's."""
    return Problem(404, "not-found", f"{what} not found")


def parse_id(value: str, what: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise not_found(what) from exc


PAGE = 50


class Page(NamedTuple):
    items: list[dict[str, Any]]
    next_cursor: str | None

    def body(self) -> dict[str, Any]:
        return {"items": self.items} | ({"next_cursor": self.next_cursor} if self.next_cursor else {})


async def newest[T](
    session: AsyncSession, query: Select[T], at: Any, cursor: str | None, limit: int | None, *, oldest: bool = False
) -> tuple[list[T], str | None]:
    """One page of ``query``, newest (or ``oldest``) first by the column ``at``, and where the next page starts. No ``limit`` means
    all of it, for an export."""
    key = at.class_.id
    if cursor:
        try:
            moment, last = base64.urlsafe_b64decode(cursor).decode().split("|")
            passed, place = tuple_(at, key), (datetime.fromisoformat(moment), uuid.UUID(last))
            query = query.where(passed > place if oldest else passed < place)
        except ValueError as exc:
            raise Problem(422, "validation-error", "This page address is not valid") from exc
    query = query.order_by(at, key) if oldest else query.order_by(at.desc(), key.desc())
    rows = list(await session.scalars(query.limit(limit + 1) if limit else query))
    if not limit or len(rows) <= limit:
        return rows, None
    end: Any = rows[limit - 1]
    return rows[:limit], base64.urlsafe_b64encode(f"{getattr(end, at.key).isoformat()}|{end.id}".encode()).decode()


def queue_cleanup(session: AsyncSession, kind: str, ref: str | None) -> None:
    if ref:
        session.add(CoreCleanup(kind=kind, ref=ref))


async def lock(session: AsyncSession, name: str) -> None:
    """Held to the end of the transaction."""
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(name, 0))))


async def notify(user_id: str, kind: str, *, fa: str, en: str, path: str, key: str) -> None:
    """In Core's inbox, without case details: a phone may show it on a locked screen. Never fails the caller, and
    waits in ``open_work`` while Core is away."""
    body: dict[str, Any] = {
        "title": {"fa": "سپر", "en": "Separ"},
        "body": {"fa": fa, "en": en},
        "link": f"{get_settings().SEPAR_WEB_URL.rstrip('/')}{path}",
    }
    await open_work.notify(sessions(), user_id=user_id, kind=kind, key=key, **body)
