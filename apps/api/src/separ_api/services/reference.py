"""Yearly tables and legal provisions. Nothing is used before two different reviewers sign it off."""

import json
import uuid
from collections.abc import Sequence
from datetime import date
from importlib import resources
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.core_auth import Principal
from separ_api.core_client import CoreError, get_core_client
from separ_api.domain.calc import IncompleteTable, Table, table_from
from separ_api.errors import Problem
from separ_api.models import Lawyer, Provision, RuleSet, SignOff
from separ_api.services.common import not_found, now

TEHRAN = ZoneInfo("Asia/Tehran")
REVIEWERS = 2


def today() -> date:
    return now().astimezone(TEHRAN).date()


async def sign_off(session: AsyncSession, principal: Principal, target: Lawyer | Provision | RuleSet) -> bool:
    """Record this reviewer's approval of a locked row. True once two different people have approved it."""
    where = {"target_type": target.__tablename__, "target_id": target.id}
    await session.execute(
        insert(SignOff).values(id=uuid.uuid4(), reviewer_id=principal.sub, **where).on_conflict_do_nothing()
    )
    count = await session.scalar(select(func.count()).select_from(SignOff).filter_by(**where))
    return (count or 0) >= REVIEWERS


async def reviews_of(
    session: AsyncSession, principal: Principal, targets: Sequence[Lawyer | Provision | RuleSet]
) -> list[dict[str, Any]]:
    """For staff: how many reviewers approved each row, and whether this one did."""
    if not targets:
        return []
    rows = await session.execute(
        select(SignOff.target_id, SignOff.reviewer_id).where(
            SignOff.target_type == targets[0].__tablename__, SignOff.target_id.in_([t.id for t in targets])
        )
    )
    signed: dict[uuid.UUID, set[str]] = {}
    for target_id, reviewer in rows:
        signed.setdefault(target_id, set()).add(reviewer)
    return [
        {
            "approvals": len(signed.get(t.id, ())),
            "approvals_needed": REVIEWERS,
            "approved_by_me": principal.sub in signed.get(t.id, ()),
        }
        for t in targets
    ]


async def clear_sign_offs(session: AsyncSession, target: Lawyer | Provision | RuleSet) -> None:
    await session.execute(
        delete(SignOff).where(SignOff.target_type == target.__tablename__, SignOff.target_id == target.id)
    )


# ---- yearly tables -------------------------------------------------------------------------------


async def rule_set_for(
    session: AsyncSession, *, year: int | None = None, as_of: date | None = None
) -> tuple[RuleSet, Table]:
    query = select(RuleSet).where(RuleSet.status == "published")
    query = query.where(RuleSet.year == year) if year else query.where(RuleSet.effective_from <= (as_of or today()))
    row = await session.scalar(query.order_by(RuleSet.effective_from.desc(), RuleSet.revision.desc()).limit(1))
    if row is None:
        raise Problem(422, "no-ruleset-for-date", "No approved table of yearly figures covers this date")
    return row, table_from(row.values, year=row.year, source=row.source_ref)


def rule_set_view(row: RuleSet) -> dict[str, Any]:
    return {
        "id": row.id,
        "version": row.core_pack_version,
        "year": row.year,
        "revision": row.revision,
        "effective_from": row.effective_from,
        "source_ref": row.source_ref,
        "values": row.values,
        "status": row.status,
    }


async def published_rule_sets(session: AsyncSession) -> list[RuleSet]:
    query = select(RuleSet).where(RuleSet.status == "published")
    return list(await session.scalars(query.order_by(RuleSet.effective_from.desc(), RuleSet.revision.desc())))


async def import_packs(session: AsyncSession, year: int | None) -> list[RuleSet]:
    """Copy Core's labour-law packs here as drafts. A pack already copied is left as it is."""
    try:
        answer = await get_core_client().call(
            "GET", "/reference/labor-law/packs", params={"year": year} if year else None
        )
    except CoreError as exc:
        if exc.status == 404:
            raise Problem(404, "no-published-pack", "Core has not published a labour-law pack for this") from exc
        raise
    versions = []
    for pack in answer["items"]:
        try:
            table_from(pack["values"], year=int(pack["year"]), source=str(pack["source_ref"]))
        except IncompleteTable as exc:
            raise Problem(422, "incomplete-pack", f"Pack {pack['version']} cannot be used", detail=str(exc)) from exc
        versions.append(str(pack["version"]))
        await session.execute(
            insert(RuleSet)
            .values(
                id=uuid.uuid4(),
                core_pack_version=str(pack["version"]),
                year=int(pack["year"]),
                revision=int(pack["revision"]),
                effective_from=date.fromisoformat(pack["effective_from"]),
                source_ref=str(pack["source_ref"]),
                values=pack["values"],
                status="draft",
            )
            .on_conflict_do_nothing(index_elements=["core_pack_version"])
        )
    await session.commit()
    rows = await session.scalars(select(RuleSet).where(RuleSet.core_pack_version.in_(versions)))
    return sorted(rows, key=lambda r: r.effective_from, reverse=True)


# ---- provisions ----------------------------------------------------------------------------------


def provision_view(row: Provision) -> dict[str, Any]:
    return {
        "id": row.id,
        "label": row.label,
        "title": row.title,
        "keywords": row.keywords,
        "content": row.content,
        "text_kind": row.text_kind,
        "source": row.source,
        "status": row.status,
    }


async def save_provision(session: AsyncSession, values: dict[str, Any], provision_id: uuid.UUID | None) -> Provision:
    """A new provision, or a change to one. Either way it is a draft until two reviewers approve this text."""
    if provision_id is None:
        if await session.scalar(select(Provision.id).where(Provision.label == values["label"])):
            raise Problem(409, "conflict", "A provision with this label exists")
        row = Provision(id=uuid.uuid4(), status="draft", **values)
        session.add(row)
    else:
        found = await session.get(Provision, provision_id, with_for_update=True)
        if found is None:
            raise not_found("Provision")
        row = found
        for key, value in values.items():
            setattr(row, key, value)
        row.status = "draft"
        await clear_sign_offs(session, row)
    await session.commit()
    return row


async def import_provisions(session: AsyncSession) -> int:
    """Load the summaries shipped with Separ as drafts (``python -m separ_api.import_provisions``)."""
    raw = resources.files("separ_api").joinpath("data/provisions.json").read_text(encoding="utf-8")
    added = 0
    for item in json.loads(raw):
        done = await session.execute(
            insert(Provision)
            .values(id=uuid.uuid4(), status="draft", text_kind="summary", **item)
            .on_conflict_do_nothing(index_elements=["label"])
            .returning(Provision.id)
        )
        added += done.scalar_one_or_none() is not None
    await session.commit()
    return added


async def publish[M: (Provision, RuleSet)](
    session: AsyncSession, principal: Principal, model: type[M], row_id: uuid.UUID
) -> M:
    row = await session.get(model, row_id, with_for_update=True)
    if row is None:
        raise not_found("Item")
    if row.status == "withdrawn":
        raise Problem(409, "conflict", "This was withdrawn")
    if await sign_off(session, principal, row):
        row.status = "published"
    await session.commit()
    return row


async def withdraw[M: (Provision, RuleSet)](session: AsyncSession, model: type[M], row_id: uuid.UUID) -> None:
    row = await session.get(model, row_id, with_for_update=True)
    if row is None:
        raise not_found("Item")
    row.status = "withdrawn"
    await clear_sign_offs(session, row)
    await session.commit()
