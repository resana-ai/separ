"""Dates to remember, news from other products, and where those products are."""

import uuid
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from separ_api.api.history import ReminderSearch
from separ_api.core_auth import Principal, require_person
from separ_api.db import Db
from separ_api.services import reminders
from separ_api.siblings import get_siblings

Offset = Annotated[int, Query(ge=0, le=100_000)]
router = APIRouter()

Reader = Annotated[Principal, Depends(require_person("separ.cases:read", human_only=True))]
Writer = Annotated[Principal, Depends(require_person("separ.cases:write", human_only=True))]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ReminderIn(Body):
    topic: reminders.Topic
    due_on: date
    days_before: int = Field(default=2, ge=0, le=60)
    note: str | None = Field(default=None, max_length=300)
    case_id: uuid.UUID | None = None
    require_open_case: bool = Field(default=False, description="Reject a case archived since it was selected.")


@router.get("/reminders", tags=["reminders"])
async def list_reminders(
    principal: Reader,
    db: Db,
    case_id: uuid.UUID | None = None,
    offset: Offset = 0,
    week: Annotated[int | None, Query(ge=-52, le=52)] = None,
) -> dict[str, Any]:
    """Filter before paging by Tehran weeks from Saturday through Friday. Zero means this week."""
    return {"items": await reminders.listing(db, principal.sub, case_id, offset=offset, week=week)}


@router.post("/reminders/search", tags=["reminders"])
async def search_reminders(body: ReminderSearch, principal: Reader, db: Db) -> dict[str, Any]:
    """Find your reminders by topic, source, date or note. Optionally restrict to one case."""
    return (
        await reminders.search_history(db, principal.sub, body.q, body.cursor, body.limit, body.case_id, week=body.week)
    ).body()


@router.get("/reminders/calendar", tags=["reminders"])
async def calendar_file(
    principal: Reader, db: Db, lang: Literal["fa", "en"] = "fa", case_id: uuid.UUID | None = None
) -> Response:
    """The open dates as an iCalendar file."""
    data = await reminders.calendar(db, principal, english=lang == "en", case_id=case_id)
    headers = {"Content-Disposition": 'attachment; filename="separ.ics"', "Cache-Control": "no-store"}
    return Response(data, media_type="text/calendar; charset=utf-8", headers=headers)


@router.post("/reminders", status_code=201, tags=["reminders"])
async def add_reminder(body: ReminderIn, principal: Writer, db: Db) -> dict[str, uuid.UUID]:
    return {"id": await reminders.add(db, principal, **body.model_dump())}


class ReminderPatch(Body):
    status: Literal["open", "done"]


class Reschedule(Body):
    due_on: date
    days_before: int = Field(ge=0, le=60)
    revision: int = Field(ge=0)
    approve: bool = Field(strict=True)


@router.post("/reminders/{reminder_id}/reschedule", status_code=204, tags=["reminders"])
async def reschedule(reminder_id: uuid.UUID, body: Reschedule, principal: Writer, db: Db) -> Response:
    """Approve a replacement deadline. Use the previous schedule_history length as the revision."""
    if not body.approve:
        from separ_api.errors import Problem

        raise Problem(422, "approval-required", "Approve the new reminder date.")
    await reminders.reschedule(db, principal, reminder_id, body.due_on, body.days_before, body.revision)
    return Response(status_code=204)


@router.patch("/reminders/{reminder_id}", status_code=204, tags=["reminders"])
async def update_reminder(reminder_id: uuid.UUID, body: ReminderPatch, principal: Writer, db: Db) -> Response:
    await reminders.set_status(db, principal, reminder_id, body.status)
    return Response(status_code=204)


@router.delete("/reminders/{reminder_id}", status_code=204, tags=["reminders"])
async def delete_reminder(reminder_id: uuid.UUID, principal: Writer, db: Db) -> Response:
    await reminders.remove(db, principal, reminder_id)
    return Response(status_code=204)


@router.get("/neighbours", tags=["reminders"])
async def neighbours() -> dict[str, str | None]:
    """The addresses of the products Separ's pages send people to, as Core's registry has them."""
    out: dict[str, str | None] = {}
    for product in ("shafaf", "tajrobe", "sohbat"):
        found = await get_siblings().find(product)
        out[product] = found.web if found else None
    return out
