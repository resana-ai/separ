"""How often a person or a company may write in one minute."""

from fastapi import HTTPException, Request
from sqlalchemy import case, func, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.core_auth import TOOL, bearer, verify
from separ_api.db import Db
from separ_api.errors import Problem
from separ_api.models import RateWindow
from separ_api.settings import get_settings


async def hit(session: AsyncSession, key: str, limit: int) -> None:
    """Counts one and commits. Call it before taking a lock."""
    over = RateWindow.started_at < func.now() - text("interval '1 minute'")
    count = await session.scalar(
        insert(RateWindow)
        .values(key=key, started_at=func.now(), count=1)
        .on_conflict_do_update(
            index_elements=["key"],
            set_={
                "started_at": case((over, func.now()), else_=RateWindow.started_at),
                "count": case((over, 1), else_=RateWindow.count + 1),
            },
        )
        .returning(RateWindow.count)
    )
    await session.commit()
    if (count or 0) > limit:
        raise Problem(429, "too-many-requests", "Too many requests, try again in a minute", retry_after=60)


async def person(session: AsyncSession, user_id: str) -> None:
    await hit(session, f"person:{user_id}", get_settings().PERSON_WRITES_PER_MINUTE)


async def paced(request: Request, db: Db) -> None:
    """For every route that changes something. Calls without a token are for the gateway to limit."""
    # read here and not with ``Depends(bearer)``, which would mark the open routes as closed in the API description
    creds = await bearer(request)
    if creds is None or request.method in ("GET", "HEAD", "OPTIONS") or TOOL in request.scope:
        return  # a tool was counted when it was called
    try:
        principal = await verify(creds.credentials)
    except HTTPException:
        return  # the route itself refuses it, if it needs a person
    await person(db, principal.sub)
