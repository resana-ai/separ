"""Staff only: Core issues the ``separ.console:*`` scopes to Resana staff and to nobody else."""

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from separ_api.core_auth import Principal, require_person
from separ_api.db import Db
from separ_api.models import Lawyer, Provision, RuleSet
from separ_api.services import lawyers, reference

router = APIRouter(prefix="/console", tags=["console"])

Viewer = Annotated[Principal, Depends(require_person("separ.console:read", human_only=True))]
Editor = Annotated[Principal, Depends(require_person("separ.console:write", human_only=True))]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


@router.get("/rule-sets")
async def all_rule_sets(principal: Viewer, db: Db) -> dict[str, Any]:
    rows = (await db.scalars(select(RuleSet).order_by(RuleSet.effective_from.desc(), RuleSet.revision.desc()))).all()
    signed = await reference.reviews_of(db, principal, rows)
    return {"items": [reference.rule_set_view(row) | seen for row, seen in zip(rows, signed, strict=True)]}


@router.post("/rule-sets/import")
async def import_rule_sets(
    _: Editor, db: Db, year: Annotated[int | None, Query(ge=1300, le=1600)] = None
) -> dict[str, Any]:
    """Copy the labour-law packs Core has published, as drafts."""
    return {"items": [reference.rule_set_view(row) for row in await reference.import_packs(db, year)]}


@router.post("/rule-sets/{rule_set_id}/sign-off")
async def sign_off_rule_set(rule_set_id: uuid.UUID, principal: Editor, db: Db) -> dict[str, Any]:
    """The second reviewer's sign-off publishes the table."""
    row = await reference.publish(db, principal, RuleSet, rule_set_id)
    return {"id": row.id, "status": row.status}


@router.post("/rule-sets/{rule_set_id}/withdraw", status_code=204)
async def withdraw_rule_set(rule_set_id: uuid.UUID, _: Editor, db: Db) -> Response:
    await reference.withdraw(db, RuleSet, rule_set_id)
    return Response(status_code=204)


class ProvisionIn(Body):
    label: str = Field(min_length=2, max_length=255)
    title: str = Field(min_length=2, max_length=255)
    keywords: list[Annotated[str, Field(min_length=2, max_length=60)]] = Field(min_length=1, max_length=30)
    content: str = Field(min_length=10, max_length=10_000)
    text_kind: Literal["summary", "official"]
    source: str = Field(min_length=3, max_length=1024)


@router.get("/provisions")
async def provisions(principal: Viewer, db: Db) -> dict[str, Any]:
    rows = (await db.scalars(select(Provision).order_by(Provision.label))).all()
    signed = await reference.reviews_of(db, principal, rows)
    return {"items": [reference.provision_view(row) | seen for row, seen in zip(rows, signed, strict=True)]}


@router.post("/provisions", status_code=201)
async def create_provision(body: ProvisionIn, _: Editor, db: Db) -> dict[str, Any]:
    return reference.provision_view(await reference.save_provision(db, body.model_dump(), None))


@router.put("/provisions/{provision_id}")
async def change_provision(provision_id: uuid.UUID, body: ProvisionIn, _: Editor, db: Db) -> dict[str, Any]:
    """A changed provision is a draft again and needs both sign-offs again."""
    return reference.provision_view(await reference.save_provision(db, body.model_dump(), provision_id))


@router.post("/provisions/{provision_id}/sign-off")
async def sign_off_provision(provision_id: uuid.UUID, principal: Editor, db: Db) -> dict[str, Any]:
    row = await reference.publish(db, principal, Provision, provision_id)
    return {"id": row.id, "status": row.status}


@router.post("/provisions/{provision_id}/withdraw", status_code=204)
async def withdraw_provision(provision_id: uuid.UUID, _: Editor, db: Db) -> Response:
    await reference.withdraw(db, Provision, provision_id)
    return Response(status_code=204)


@router.get("/lawyers")
async def lawyer_applications(
    principal: Viewer,
    db: Db,
    status: Literal["pending", "verified", "rejected", "suspended"] = "pending",
) -> dict[str, Any]:
    rows = (await db.scalars(select(Lawyer).where(Lawyer.status == status).order_by(Lawyer.created_at))).all()
    signed = await reference.reviews_of(db, principal, rows)
    return {"items": [lawyers.own_view(row) | seen for row, seen in zip(rows, signed, strict=True)]}


@router.post("/lawyers/{lawyer_id}/sign-off")
async def verify_lawyer(lawyer_id: uuid.UUID, principal: Editor, db: Db) -> dict[str, Any]:
    """The second reviewer's sign-off lists the lawyer."""
    return lawyers.own_view(await lawyers.verify(db, principal, lawyer_id))


class ReasonIn(Body):
    reason: str = Field(min_length=3, max_length=500)


@router.post("/lawyers/{lawyer_id}/reject")
async def reject_lawyer(lawyer_id: uuid.UUID, body: ReasonIn, _: Editor, db: Db) -> dict[str, Any]:
    return lawyers.own_view(await lawyers.stop(db, lawyer_id, "rejected", body.reason))


@router.post("/lawyers/{lawyer_id}/suspend")
async def suspend_lawyer(lawyer_id: uuid.UUID, body: ReasonIn, _: Editor, db: Db) -> dict[str, Any]:
    return lawyers.own_view(await lawyers.stop(db, lawyer_id, "suspended", body.reason))
