"""Monthly limits. Counted here per person, never reported to Core: an employer's workspace must not be able
to see that a member had a contract reviewed.
"""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.core_auth import Principal
from separ_api.core_client import CoreError, get_core_client
from separ_api.errors import Problem
from separ_api.models import OrgPlan, UsageEntry
from separ_api.services import rate
from separ_api.services.common import lock, log, now
from separ_api.settings import get_settings

REVIEW, QUESTION = "review", "question"
_KEYS = {REVIEW: "reviews_per_month", QUESTION: "questions_per_month"}
# the free plan of deploy/resana/product.yaml: everyone has at least this
FREE: dict[str, int | None] = {"reviews_per_month": 2, "questions_per_month": 10}
_FRESH = timedelta(hours=1)


async def _limits(session: AsyncSession, principal: Principal) -> dict[str, int | None]:
    """The plan of the person's workspace. Membership is asked of Core, because the workspace is only a header.
    Asked once per session: ``ensure`` comes before a lock, so ``reserve`` does not wait for Core inside one."""
    org = principal.org_id
    if not org:
        return FREE
    known: dict[str, dict[str, int | None]] = session.info.setdefault("limits", {})
    if org not in known:
        await session.commit()  # gives the connection back while Core is asked
        known[org] = await _plan(session, principal, org)
    return known[org]


async def _plan(session: AsyncSession, principal: Principal, org: str) -> dict[str, int | None]:
    core = get_core_client()
    try:
        answer = await core.call(
            "POST",
            "/authz/check",
            org_id=org,
            retry=True,
            json={"user": principal.sub, "relation": "member", "object": f"org:{org}"},
        )
        if not answer.get("allowed"):
            return FREE
        session.info["company"] = org
        cached = await session.get(OrgPlan, org)
        if cached is not None and cached.fetched_at > now() - _FRESH:
            return cached.limits
        await session.commit()
        limits = dict((await core.entitlements(org))["limits"])
    except CoreError as exc:
        log.info("free limits used, Core answered %s %s", exc.status, exc.code)
        return FREE
    values = {"limits": limits, "fetched_at": now()}
    await session.execute(
        insert(OrgPlan).values(org_id=org, **values).on_conflict_do_update(index_elements=["org_id"], set_=values)
    )
    return limits


def _month() -> tuple[datetime, datetime]:
    start = now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return start, (start + timedelta(days=32)).replace(day=1)


async def usage(session: AsyncSession, principal: Principal, kind: str) -> tuple[int, int | None]:
    used = await session.scalar(
        select(func.count())
        .select_from(UsageEntry)
        .where(UsageEntry.user_id == principal.sub, UsageEntry.kind == kind, UsageEntry.created_at >= _month()[0])
    )
    return used or 0, (await _limits(session, principal)).get(_KEYS[kind], FREE[_KEYS[kind]])


async def ensure(session: AsyncSession, principal: Principal, kind: str) -> None:
    used, limit = await usage(session, principal, kind)
    if limit is not None and used >= limit:
        raise Problem(
            402,
            "quota-exceeded",
            "سهمیه‌ی این دوره تمام شده است",
            quota={"key": f"separ:{_KEYS[kind]}", "limit": limit, "used": used, "resets_at": _month()[1]},
        )


async def prepare(session: AsyncSession, principal: Principal) -> None:
    """Before AI work and before any lock: reads the plan, and counts it for the company of a confirmed member."""
    await _limits(session, principal)
    if company := session.info.get("company"):
        await rate.hit(session, f"company:{company}", get_settings().COMPANY_AI_PER_MINUTE)


async def reserve(session: AsyncSession, principal: Principal, kind: str, ref: uuid.UUID) -> None:
    """Count one use, in the caller's transaction. Two requests at once cannot both take the last one."""
    await lock(session, f"quota:{kind}:{principal.sub}")
    await ensure(session, principal, kind)
    session.add(UsageEntry(user_id=principal.sub, kind=kind, ref=ref))


async def refund(session: AsyncSession, kind: str, ref: uuid.UUID) -> None:
    await session.execute(delete(UsageEntry).where(UsageEntry.kind == kind, UsageEntry.ref == ref))
