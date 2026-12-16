"""Events from Core and sibling products. Each one's id is recorded with its effect, so a repeat does nothing, and a handler that
fails leaves no trace and is run again.
"""

from collections.abc import Awaitable, Callable
from datetime import date, datetime
from typing import Any

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from separ_api import open_work
from separ_api.core_client import CoreError, get_core_client, privacy_request_id, privacy_user_id
from separ_api.events import PRODUCT, loads, topic_of
from separ_api.models import CaseShare, OrgPlan, ProcessedEvent, UserKey
from separ_api.services import privacy, reminders, shares
from separ_api.services.common import log


async def _dsr_requested(session: AsyncSession, event: dict[str, Any]) -> None:
    data = event["data"]
    dsr_id = privacy_request_id(data)
    if dsr_id is None:
        return
    # Separ stores no email or phone number, so a request without an account id cannot match anything here
    user_id = (data.get("subject") or {}).get("user_id")
    summary: dict[str, Any] = {"found": False}
    file_id = None
    if user_id and data["kind"] == "delete":
        counts = await privacy.erase(session, user_id, reason="dsr")
        summary = {"found": any(counts.values()), "deleted": counts}
    elif user_id and await session.get(UserKey, user_id):
        file_id = await privacy.store_export(session, user_id)
        summary = {"found": True}
    answer: dict[str, Any] = {"dsr_id": dsr_id, "summary": summary, "export_file_id": file_id}
    try:
        await get_core_client().dsr_result(**answer)
    except CoreError as exc:
        if data["kind"] != "delete":
            raise
        # the person's data is gone and stays gone; only the answer is still owed
        await open_work.owe(session, open_work.RESULT, dsr_id, answer, exc)


async def _user_deleted(session: AsyncSession, event: dict[str, Any]) -> None:
    data = event["data"]
    await privacy.erase(session, privacy_user_id(data["user_id"]), reason="account_deleted")


async def _consent_revoked(session: AsyncSession, event: dict[str, Any]) -> None:
    data = event["data"]
    await shares.revoke_where(session, CaseShare.grant_id == data["grant_id"], reason="consent_revoked")


async def _entitlement_changed(session: AsyncSession, event: dict[str, Any]) -> None:
    data = event["data"]
    if data.get("product") == PRODUCT:
        await session.execute(delete(OrgPlan).where(OrgPlan.org_id == data["org_id"]))


async def _application_submitted(session: AsyncSession, event: dict[str, Any]) -> None:
    data = event["data"]
    if data.get("core_application_id"):  # one sent outside Resana never gets a stage from Core
        await reminders.link_application(session, application_id=data["core_application_id"], user_id=data["user_id"])


async def _application_status_changed(session: AsyncSession, event: dict[str, Any]) -> None:
    data = event["data"]
    await reminders.application_moved(
        session, application_id=data["application_id"], status=data["status"], at=datetime.fromisoformat(event["time"])
    )


async def _offer_accepted(session: AsyncSession, event: dict[str, Any]) -> None:
    data = event["data"]
    if data.get("resana_user_id"):  # Pazira also takes people without a Resana account
        await reminders.offer_accepted(
            session,
            new_hire_id=data["new_hire_id"],
            user_id=data["resana_user_id"],
            start_date=date.fromisoformat(data["start_date"]),
            at=datetime.fromisoformat(data["accepted_at"]),
        )


HANDLERS: dict[str, Callable[[AsyncSession, dict[str, Any]], Awaitable[None]]] = {
    "core.dsr.requested": _dsr_requested,
    "core.user.deleted": _user_deleted,
    "core.consent.revoked": _consent_revoked,
    "core.entitlement.changed": _entitlement_changed,
    "core.application.status_changed": _application_status_changed,
    "jooya.application.submitted": _application_submitted,
    "pazira.offer.accepted": _offer_accepted,
}
TOPICS = sorted({topic_of(type_) for type_ in HANDLERS})


async def handle(maker: async_sessionmaker[AsyncSession], raw: bytes) -> bool:
    """False for an event that is a repeat, not for Separ, or not an event at all."""
    try:
        event = loads(raw)
    except ValueError:
        log.error("skipped a message that is not an event")
        return False
    handler = HANDLERS.get(event["type"])
    if handler is None:
        return False
    async with maker() as session, session.begin():
        new = await session.scalar(
            insert(ProcessedEvent)
            .values(event_id=event["id"])
            .on_conflict_do_nothing()
            .returning(ProcessedEvent.event_id)
        )
        if new is None:
            return False
        await handler(session, event)
    log.info("handled %s %s", event["type"], event["id"])
    return True
