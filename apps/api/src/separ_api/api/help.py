"""Calculators, the tables behind them, questions, lawyers and consultations."""

import uuid
from datetime import date, time
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from separ_api.api.history import HistorySearch
from separ_api.core_auth import Principal, require_person
from separ_api.db import Db
from separ_api.services import calculations, lawyers, questions, quota, reference, report
from separ_api.services.calculations import EidiIn, NetPayIn, SeveranceIn
from separ_api.services.common import PAGE

router = APIRouter()

Calculator = Annotated[Principal, Depends(require_person("separ.calculations:write", human_only=True))]
Asker = Annotated[Principal, Depends(require_person("separ.questions:read", human_only=True))]
QuestionWriter = Annotated[Principal, Depends(require_person("separ.questions:write", human_only=True))]
Booker = Annotated[Principal, Depends(require_person("separ.consultations:write", human_only=True))]

Cursor = Annotated[str | None, Query(max_length=200)]
Offset = Annotated[int, Query(ge=0, le=100_000)]
Limit = Annotated[int, Query(ge=1, le=200)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ---- calculators: open to everyone, nothing is stored --------------------------------------------


@router.post("/calculations/net-pay", tags=["calculators"])
async def net_pay(body: NetPayIn, db: Db) -> dict[str, Any]:
    return (await calculations.compute(db, body))[0]


@router.post("/calculations/severance", tags=["calculators"])
async def severance(body: SeveranceIn, db: Db) -> dict[str, Any]:
    return (await calculations.compute(db, body))[0]


@router.post("/calculations/eidi", tags=["calculators"])
async def eidi(body: EidiIn, db: Db) -> dict[str, Any]:
    return (await calculations.compute(db, body))[0]


@router.post("/calculations/scenario", tags=["calculators"])
async def scenario(body: calculations.ScenarioIn, db: Db) -> dict[str, Any]:
    """Pay after a raise, other hours or overtime from a date, and what is due when the person leaves then."""
    return (await calculations.compute(db, body))[0]


@router.get("/rule-sets", tags=["calculators"])
async def rule_sets(db: Db) -> dict[str, Any]:
    """The approved yearly tables the calculators use."""
    return {"items": [reference.rule_set_view(row) for row in await reference.published_rule_sets(db)]}


class SaveIn(Body):
    type: calculations.CalcType
    inputs: dict[str, Any]
    case_id: uuid.UUID | None = None


@router.post("/calculations", status_code=201, tags=["calculators"])
async def save_calculation(body: SaveIn, principal: Calculator, db: Db) -> dict[str, Any]:
    try:
        inputs = calculations.INPUTS[body.type].model_validate(body.inputs)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    return await calculations.save(db, principal, body.type, inputs, body.case_id)


@router.get("/calculations", tags=["calculators"])
async def saved_calculations(
    principal: Calculator, db: Db, cursor: Cursor = None, limit: Limit = PAGE
) -> dict[str, Any]:
    return (await calculations.saved(db, principal.sub, cursor=cursor, limit=limit)).body()


@router.get("/calculations/{calculation_id}/report", tags=["calculators"])
async def calculation_report(calculation_id: uuid.UUID, principal: Calculator, db: Db) -> Response:
    """One saved calculation as a PDF, in Persian."""
    headers = {"Content-Disposition": 'attachment; filename="separ-calculation.pdf"', "Cache-Control": "no-store"}
    data = await report.for_calculation(db, principal, calculation_id)
    return Response(data, media_type="application/pdf", headers=headers)


@router.delete("/calculations/{calculation_id}", status_code=204, tags=["calculators"])
async def delete_calculation(calculation_id: uuid.UUID, principal: Calculator, db: Db) -> Response:
    await calculations.remove(db, principal, calculation_id)
    return Response(status_code=204)


# ---- questions -----------------------------------------------------------------------------------


class QuestionIn(Body):
    text: str = Field(min_length=3, max_length=1000)


@router.post("/questions", tags=["questions"])
async def ask(body: QuestionIn, principal: Asker, db: Db) -> dict[str, Any]:
    """``queued`` until the worker has written the answer: read it at ``GET /questions``. Deleting it stops it."""
    return await questions.ask(db, principal, body.text)


@router.get("/questions", tags=["questions"])
async def question_history(principal: Asker, db: Db, cursor: Cursor = None, limit: Limit = PAGE) -> dict[str, Any]:
    return (await questions.history(db, principal.sub, cursor=cursor, limit=limit)).body()


@router.post("/questions/search", tags=["questions"])
async def search_question_history(body: HistorySearch, principal: Asker, db: Db) -> dict[str, Any]:
    """Search your questions, displayed answers and citations. Send words in the body only.

    Supply the returned next_cursor with the same words to continue. This read never submits a question.
    """
    return (await questions.search_history(db, principal.sub, body.q, body.cursor, body.limit)).body()


@router.post("/questions/{question_id}/retry", status_code=202, tags=["questions"])
async def retry_question(question_id: uuid.UUID, principal: Asker, db: Db) -> dict[str, Any]:
    """Ask again what no model could answer."""
    return await questions.retry(db, principal, question_id)


@router.delete("/questions/{question_id}", status_code=204, tags=["questions"])
async def delete_question(question_id: uuid.UUID, principal: QuestionWriter, db: Db) -> Response:
    await questions.remove(db, principal, question_id)
    return Response(status_code=204)


@router.get("/usage", tags=["questions"])
async def usage(principal: Asker, db: Db) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for kind, key in ((quota.REVIEW, "reviews_per_month"), (quota.QUESTION, "questions_per_month")):
        used, limit = await quota.usage(db, principal, kind)
        out[key] = {"used": used, "limit": limit}
    await db.commit()
    return out


# ---- lawyers and consultations -------------------------------------------------------------------


@router.get("/lawyers", tags=["lawyers"])
async def list_lawyers(
    db: Db,
    response: Response,
    q: Annotated[str | None, Query(max_length=200)] = None,
    city: Annotated[str | None, Query(max_length=120)] = None,
    max_price_irr: Annotated[int | None, Query(ge=0)] = None,
    sort: Literal["verified", "price"] = "verified",
    after: uuid.UUID | None = None,
) -> list[dict[str, Any]]:
    """Fifty at a time; ``after`` is the id of the last one of the page before.

    ``q`` finds words of the name, the city and the profile. ``X-Total-Count`` counts all pages.
    """
    rows = await lawyers.listing(db, city=city, max_price=max_price_irr, query=q, sort=sort, after=after)
    response.headers["X-Total-Count"] = str(await lawyers.count(db, city, max_price_irr, q))
    return [lawyers.public_view(row) for row in rows]


class LawyerIn(Body):
    full_name: str = Field(min_length=3, max_length=255)
    bio: str | None = Field(default=None, max_length=2000)
    city: str | None = Field(default=None, max_length=120)
    license_number: str = Field(min_length=1, max_length=64)
    license_authority: str = Field(min_length=2, max_length=255)
    hourly_rate_irr: int = Field(gt=0, le=10**12)


@router.get("/lawyers/me", tags=["lawyers"])
async def my_lawyer_profile(principal: Booker, db: Db) -> dict[str, Any]:
    return lawyers.own_view(await lawyers.mine(db, principal.sub))


@router.put("/lawyers/me", tags=["lawyers"])
async def save_lawyer_profile(body: LawyerIn, principal: Booker, db: Db) -> dict[str, Any]:
    """Apply as a lawyer, or change the profile. Staff check the licence before it is listed."""
    return lawyers.own_view(await lawyers.apply(db, principal, body.model_dump()))


@router.get("/lawyers/me/consultations", tags=["lawyers"])
async def lawyer_calendar(principal: Booker, db: Db, offset: Offset = 0) -> dict[str, Any]:
    return {"items": await lawyers.received(db, principal, offset)}


@router.get("/lawyers/{lawyer_id}", tags=["lawyers"])
async def get_lawyer(lawyer_id: uuid.UUID, db: Db) -> dict[str, Any]:
    return lawyers.public_view(await lawyers.verified(db, lawyer_id))


class ConsultationIn(Body):
    """``date`` and ``time`` are in Tehran. ``shareCase`` shares ``caseId`` once the lawyer confirms."""

    lawyerId: uuid.UUID
    day: date = Field(alias="date")
    at: time = Field(alias="time")
    notes: str | None = Field(default=None, max_length=2000)
    shareCase: bool = False
    caseId: uuid.UUID | None = None

    @model_validator(mode="after")
    def _case_named(self) -> "ConsultationIn":
        if self.shareCase and self.caseId is None:
            raise ValueError("caseId is needed to share a case")
        return self


@router.post("/consultations", status_code=201, tags=["lawyers"])
async def request_consultation(body: ConsultationIn, principal: Booker, db: Db) -> dict[str, Any]:
    return await lawyers.request(
        db,
        principal,
        lawyer_id=body.lawyerId,
        day=body.day,
        at=body.at,
        notes=body.notes,
        share_case_id=body.caseId if body.shareCase else None,
    )


@router.get("/consultations", tags=["lawyers"])
async def my_consultations(principal: Booker, db: Db, offset: Offset = 0) -> dict[str, Any]:
    return {"items": await lawyers.booked(db, principal.sub, offset)}


@router.post("/consultations/search", tags=["lawyers"])
async def search_consultations(body: HistorySearch, principal: Booker, db: Db) -> dict[str, Any]:
    """Search your bookings by lawyer name, Tehran date (YYYY-MM-DD or Jalali YYYY/MM/DD) or time.

    Send words only in the request body. Repeat them with next_cursor for the next page. Notes stay private.
    """
    return (await lawyers.search_booked(db, principal.sub, body.q, body.cursor, body.limit)).body()


@router.post("/consultations/{consultation_id}/confirm", tags=["lawyers"])
async def confirm_consultation(consultation_id: uuid.UUID, principal: Booker, db: Db) -> dict[str, Any]:
    return await lawyers.answer(db, principal, consultation_id, accept=True)


@router.post("/consultations/{consultation_id}/decline", tags=["lawyers"])
async def decline_consultation(consultation_id: uuid.UUID, principal: Booker, db: Db) -> dict[str, Any]:
    return await lawyers.answer(db, principal, consultation_id, accept=False)


@router.post("/consultations/{consultation_id}/cancel", tags=["lawyers"])
async def cancel_consultation(consultation_id: uuid.UUID, principal: Booker, db: Db) -> dict[str, Any]:
    return await lawyers.cancel(db, principal, consultation_id)
