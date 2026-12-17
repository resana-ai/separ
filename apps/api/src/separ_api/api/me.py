"""The signed-in person: who they are here, and their own data."""

import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import select

from separ_api.core_auth import CurrentPrincipal, Principal, require_person
from separ_api.core_client import get_core_client
from separ_api.db import Db
from separ_api.models import Lawyer
from separ_api.services import privacy

router = APIRouter(prefix="/me", tags=["me"])


class Workspace(BaseModel):
    id: str
    name: str


class MeResponse(BaseModel):
    id: str
    name: str
    email: str | None  # their own address, to suggest where an answer to their letter goes
    org_id: str | None  # the workspace in use; its plan sets the limits
    orgs: list[Workspace]
    is_lawyer: bool  # has a lawyer's profile, whatever its status
    is_staff: bool


@router.get("", response_model=MeResponse)
async def me(principal: CurrentPrincipal, db: Db) -> MeResponse:
    if not principal.is_human:
        raise HTTPException(403, "Only a person can do this")
    user = await get_core_client().user(principal.sub)
    orgs = [Workspace(id=str(o["id"]), name=str(o["name"])) for o in user.get("orgs", [])]
    chosen = principal.org_id if any(o.id == principal.org_id for o in orgs) else None
    lawyer = await db.scalar(select(Lawyer.id).where(Lawyer.user_id == principal.sub))
    return MeResponse(
        id=principal.sub,
        name=str(user.get("name") or principal.name or ""),
        email=user.get("email"),
        org_id=chosen or (orgs[0].id if orgs else None),
        orgs=orgs,
        is_lawyer=lawyer is not None,
        is_staff=(
            principal.is_human
            and "separ.console:read" in principal.scopes
            and await get_core_client().staff_permitted(principal.token, principal.sub, "separ.console:read")
        ),
    )


@router.get("/export")
async def export(
    principal: Annotated[Principal, Depends(require_person("separ.cases:read", human_only=True))], db: Db
) -> Response:
    """Everything Separ holds about the person, as one JSON file."""
    data = json.dumps(await privacy.export(db, principal.sub), ensure_ascii=False, default=str, indent=1)
    await db.commit()
    return Response(
        data, media_type="application/json", headers={"Content-Disposition": 'attachment; filename="separ.json"'}
    )


@router.delete("/data")
async def delete_data(
    principal: Annotated[Principal, Depends(require_person("separ.cases:write", human_only=True))], db: Db
) -> dict[str, Any]:
    """Delete everything Separ holds about the person. The Resana account itself stays, in Core, and
    so does the count behind the monthly limits."""
    deleted = await privacy.erase(db, principal.sub, reason="user_request", keep_usage=True)
    await db.commit()
    return {"deleted": deleted}
