"""Letters to an employer or the labour office."""

import re
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response
from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from separ_api.api.history import HistorySearch
from separ_api.core_auth import Principal, require_person
from separ_api.db import Db
from separ_api.domain.docx_file import docx
from separ_api.domain.letters import Kind
from separ_api.services import letters, report
from separ_api.services.common import PAGE

router = APIRouter(prefix="/letters", tags=["letters"])

Reader = Annotated[Principal, Depends(require_person("separ.cases:read", human_only=True))]
Writer = Annotated[Principal, Depends(require_person("separ.letters:write", human_only=True))]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LetterIn(Body):
    kind: Kind
    fields: dict[str, Any]
    case_id: uuid.UUID | None = None


@router.get("/templates")
async def templates() -> dict[str, Any]:
    """The kinds of letter, the article each rests on, and whether a lawyer has signed the wording off."""
    return letters.templates()


@router.get("")
async def list_letters(
    principal: Reader,
    db: Db,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = PAGE,
) -> dict[str, Any]:
    return (await letters.listing(db, principal.sub, cursor=cursor, limit=limit)).body()


@router.post("/search")
async def search_letters(body: HistorySearch, principal: Reader, db: Db) -> dict[str, Any]:
    """Find your letters by employer, kind or wording. Only summaries are returned."""
    return (await letters.search_history(db, principal.sub, body.q, body.cursor, body.limit)).body()


@router.post("", status_code=201)
async def write_letter(body: LetterIn, principal: Writer, db: Db) -> dict[str, Any]:
    """Written in Persian from the fields alone, and kept as a draft the person can edit."""
    return await letters.write(db, principal, body.kind, body.fields, body.case_id)


@router.get("/{letter_id}")
async def get_letter(letter_id: uuid.UUID, principal: Reader, db: Db) -> dict[str, Any]:
    letter = await letters.one(db, principal, letter_id)
    await db.commit()  # no connection is held while Core is asked about the e-mail
    return await letters.with_delivery(letter)


class LetterText(Body):
    text: str = Field(min_length=10, max_length=8000)


@router.put("/{letter_id}", status_code=204)
async def edit_letter(letter_id: uuid.UUID, body: LetterText, principal: Writer, db: Db) -> Response:
    await letters.edit(db, principal, letter_id, body.text)
    return Response(status_code=204)


@router.delete("/{letter_id}", status_code=204)
async def delete_letter(letter_id: uuid.UUID, principal: Writer, db: Db) -> Response:
    await letters.remove(db, principal, letter_id)
    return Response(status_code=204)


def _address(value: str) -> str:
    if not re.fullmatch(r"[^\s@<>,;:\"]+@[^\s@<>,;:\"]+\.[^\s@<>,;:\".]+", value):
        raise ValueError("not an e-mail address")
    return value


Address = Annotated[str, Field(max_length=254), AfterValidator(_address)]


class LetterOut(Body):
    to: Address
    reply_to: Address  # goes into the letter's last line; Core's own reply address reaches no person
    subject: Annotated[str, Field(min_length=3, max_length=160, pattern=r"^[^\r\n]+$")]


class ReviewedLetter(LetterOut):
    review_id: str = Field(pattern=r"^[a-f0-9]{64}$", description="Copy review_id from the letter the sender reviewed.")


@router.post("/{letter_id}/send")
async def send_letter(letter_id: uuid.UUID, body: ReviewedLetter, principal: Writer, db: Db) -> dict[str, Any]:
    """Send only the saved version reviewed by the owner. A changed letter requires review again (409)."""
    return await letters.send(db, principal, letter_id, **body.model_dump())


@router.get("/{letter_id}/docx")
async def letter_docx(letter_id: uuid.UUID, principal: Reader, db: Db) -> Response:
    data = docx((await letters.one(db, principal, letter_id))["text"])
    headers = {"Content-Disposition": 'attachment; filename="letter.docx"', "Cache-Control": "no-store"}
    kind = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return Response(data, media_type=kind, headers=headers)


@router.get("/{letter_id}/report")
async def letter_pdf(letter_id: uuid.UUID, principal: Reader, db: Db) -> Response:
    data = await report.for_letter(db, principal, letter_id)
    headers = {"Content-Disposition": 'attachment; filename="letter.pdf"', "Cache-Control": "no-store"}
    return Response(data, media_type="application/pdf", headers=headers)
