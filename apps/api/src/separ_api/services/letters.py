"""Letters made from templates and a person's own fields. One goes out only when the person sends it."""

import hashlib
import json
import uuid
from datetime import timedelta
from typing import Any

from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.core_auth import Principal
from separ_api.core_client import CoreError, core_id, get_core_client
from separ_api.crypto import Cipher, cipher_for
from separ_api.domain.jalali import jalali
from separ_api.domain.letters import BASIS, FIELDS, LETTERS_DATE, LETTERS_SIGNED_OFF, Certificate, Resignation, render
from separ_api.domain.text import search_text
from separ_api.errors import Problem
from separ_api.models import Letter, UsageEntry
from separ_api.services import quota
from separ_api.services.cases import owned_case
from separ_api.services.common import Page, lock, newest, not_found, now
from separ_api.services.history import newest_matches
from separ_api.services.reference import TEHRAN

DAILY_LETTERS = 10


def templates() -> dict[str, Any]:
    return {
        "items": [{"kind": kind, "citation": b.citation, "note": b.note} for kind, b in BASIS.items()],
        "written_on": LETTERS_DATE,
        "signed_off": LETTERS_SIGNED_OFF,
    }


def _proof(*parts: str) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def _review_id(row: Letter, data: dict[str, Any]) -> str:
    """The exact saved text and sender name on the review page, independent of delivery state."""
    return _proof(str(row.id), data["fields"]["full_name"], data["text"])


def _view(row: Letter, cipher: Cipher) -> dict[str, Any]:
    data = cipher.open_json(row.data_enc)
    return {
        "id": row.id,
        "kind": row.kind,
        "case_id": row.case_id,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
        "sent": [],
        **data,
        "review_id": _review_id(row, data),
        "basis": {"citation": BASIS[row.kind].citation, "note": BASIS[row.kind].note} if row.kind in BASIS else None,
        "signed_off": LETTERS_SIGNED_OFF,
    }


async def owned(session: AsyncSession, user_id: str, letter_id: uuid.UUID, *, for_update: bool = False) -> Letter:
    query = select(Letter).where(Letter.id == letter_id, Letter.user_id == user_id)
    if for_update:
        # An agent might have read the letter before waiting for an approval.
        query = query.with_for_update().execution_options(populate_existing=True)
    row = await session.scalar(query)
    if row is None:
        raise not_found("Letter")
    return row


async def write(
    session: AsyncSession, principal: Principal, kind: str, values: dict[str, Any], case_id: uuid.UUID | None
) -> dict[str, Any]:
    try:
        fields = FIELDS[kind].model_validate(values)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    if isinstance(fields, Resignation) and fields.last_day < fields.written_on:
        raise Problem(422, "dates-out-of-order", "The last day of work is before the letter's date")
    if isinstance(fields, Certificate) and fields.started_on > (fields.ended_on or fields.written_on):
        raise Problem(422, "dates-out-of-order", "The first day of work is after the last one")
    if case_id:
        await owned_case(session, principal.sub, case_id)
    cipher = await cipher_for(session, principal.sub)
    row = Letter(
        id=uuid.uuid4(),
        user_id=principal.sub,
        kind=kind,
        data_enc=cipher.seal_json({"fields": fields.model_dump(mode="json"), "text": render(kind, fields)}),
        case_id=case_id,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return _view(row, cipher)


async def listing(session: AsyncSession, user_id: str, *, cursor: str | None = None, limit: int | None = None) -> Page:
    query = select(Letter).where(Letter.user_id == user_id)
    rows, following = await newest(session, query, Letter.created_at, cursor, limit)
    if not rows:
        return Page([], None)
    cipher = await cipher_for(session, user_id)
    return Page([_view(row, cipher) for row in rows], following)


async def search_history(session: AsyncSession, user_id: str, query: str, cursor: uuid.UUID | None, limit: int) -> Page:
    cipher = await cipher_for(session, user_id)
    labels = {
        "resignation": "استعفا",
        "certificate": "درخواست گواهی کار Request for a certificate",
        "objection": "اعتراض",
        "offer_reply": "پاسخ به آفر Reply to an offer",
    }

    def describe(row: Letter) -> tuple[str, dict[str, Any]]:
        data = cipher.open_json(row.data_enc)
        employer = data["fields"].get("employer")
        day = row.created_at.astimezone(TEHRAN).date()
        text = search_text(employer, row.kind, labels.get(row.kind), data["text"], str(day), jalali(day))
        # Search edited wording, never delivery addresses or hidden draft fields.
        return text, {"id": row.id, "kind": row.kind, "created_at": row.created_at, "fields": {"employer": employer}}

    owned = select(Letter).where(Letter.user_id == user_id)
    return await newest_matches(session, owned, Letter.created_at, query, cursor, limit, describe)


async def one(session: AsyncSession, principal: Principal, letter_id: uuid.UUID) -> dict[str, Any]:
    row = await owned(session, principal.sub, letter_id)
    return _view(row, await cipher_for(session, principal.sub))


async def edit(session: AsyncSession, principal: Principal, letter_id: uuid.UUID, text: str) -> None:
    row = await owned(session, principal.sub, letter_id, for_update=True)
    cipher = await cipher_for(session, principal.sub)
    row.data_enc = cipher.seal_json(cipher.open_json(row.data_enc) | {"text": text})
    await session.commit()


async def with_delivery(letter: dict[str, Any]) -> dict[str, Any]:
    """Adds what Core knows about the last e-mail: it may still be on its way, or have come back."""
    if letter["sent"]:
        last = letter["sent"][-1]
        try:
            last["status"] = (
                await get_core_client().call("GET", f"/messages/{core_id('message_id', last['message_id'])}")
            )["status"]
        except (CoreError, KeyError, TypeError):
            last["status"] = None  # not known; the page then says only when it was sent
    return letter


async def send(
    session: AsyncSession,
    principal: Principal,
    letter_id: uuid.UUID,
    *,
    to: str,
    reply_to: str,
    subject: str,
    review_id: str,
) -> dict[str, Any]:
    """Check the reviewed version before reserving quota. Only the checked snapshot can go out."""
    row = await owned(session, principal.sub, letter_id, for_update=True)
    cipher = await cipher_for(session, principal.sub)
    data = cipher.open_json(row.data_enc)
    if review_id != _review_id(row, data):
        raise Problem(409, "letter-changed", "The letter has changed. Read the saved version before sending.")
    sent = data.get("sent", [])
    # Existing receipts did not record a reply address. Never send a second
    # copy or label that old receipt as proof of a particular reply address.
    legacy = hashlib.sha256("\n".join([str(row.id), to.lower(), subject, data["text"]]).encode()).hexdigest()
    if any(one["digest"] == legacy for one in sent):
        raise Problem(409, "letter-already-sent", "This letter was sent earlier. Check its delivery history.")
    digest = _proof(review_id, to.lower(), reply_to, subject)
    if any(one["digest"] == digest for one in sent):
        return _view(row, cipher)
    await lock(session, f"letters-out:{principal.sub}")
    today = await session.scalar(
        select(func.count())
        .select_from(UsageEntry)
        .where(
            UsageEntry.user_id == principal.sub,
            UsageEntry.kind == "letter_sent",
            UsageEntry.created_at > now() - timedelta(days=1),
        )
    )
    if (today or 0) >= DAILY_LETTERS:
        raise Problem(429, "too-many-letters", f"Separ sends at most {DAILY_LETTERS} letters a day")
    use = uuid.uuid4()
    session.add(UsageEntry(user_id=principal.sub, kind="letter_sent", ref=use))
    await session.commit()  # counted, and no lock or connection is held while Core sends
    name = data["fields"]["full_name"]
    note = f"این نامه را {name} با سپر فرستاده است. جواب را به {reply_to} بفرستید."
    try:
        # the key makes Core send once, when two requests bring the same letter at the same moment
        message = await get_core_client().send_email(
            to=to, subject=subject, body=f"{data['text']}\n\n--\n{note}", from_name=name, key=f"separ-letter-{digest}"
        )
    except CoreError as exc:
        await quota.refund(session, "letter_sent", use)
        await session.commit()
        if exc.status == 403:  # Core has not allowed Separ to send
            raise Problem(503, "email-off", "Sending by e-mail is not switched on for Separ") from exc
        if exc.status in (400, 422):
            raise Problem(422, "address-refused", "This address cannot receive the letter") from exc
        raise
    row = await owned(session, principal.sub, letter_id, for_update=True)
    await session.refresh(row)
    data = cipher.open_json(row.data_enc)
    if any(one["digest"] == digest for one in data.get("sent", [])):
        await quota.refund(session, "letter_sent", use)
    else:
        entry = {
            "to": to,
            "at": now().isoformat(),
            "message_id": message["message_id"],
            "digest": digest,
            "review_id": review_id,
        }
        row.data_enc = cipher.seal_json(data | {"sent": [*data.get("sent", []), entry]})
    await session.commit()
    await session.refresh(row)
    return _view(row, cipher)


async def remove(session: AsyncSession, principal: Principal, letter_id: uuid.UUID) -> None:
    await session.delete(await owned(session, principal.sub, letter_id))
    await session.commit()
