import uuid
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Response, UploadFile
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from separ_api.api.history import CaseOptions, OfferSearch
from separ_api.core_auth import Principal, check_scope, require_person
from separ_api.crypto import cipher_for
from separ_api.db import Db
from separ_api.models import CaseDocument
from separ_api.services import (
    advice,
    calculations,
    cases,
    comparison,
    handovers,
    negotiation,
    offers,
    reminders,
    report,
    reviews,
    shares,
)
from separ_api.services.common import PAGE, Page, not_found

router = APIRouter()

# agents use the MCP tools, which leave out the contract's words and the case's title
Reader = Annotated[Principal, Depends(require_person("separ.cases:read", human_only=True))]
Writer = Annotated[Principal, Depends(require_person("separ.cases:write", human_only=True))]
ReviewReader = Annotated[Principal, Depends(require_person("separ.reviews:read", human_only=True))]
ReviewWriter = Annotated[Principal, Depends(require_person("separ.reviews:write", human_only=True))]
Letters = Annotated[Principal, Depends(require_person("separ.letters:write", human_only=True))]
Sharer = Annotated[Principal, Depends(require_person("separ.shares:write", human_only=True))]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CaseIn(Body):
    title: str = Field(min_length=1, max_length=255)
    kind: Literal["offer", "contract", "issue", "settlement"] = "contract"
    employment_type: Literal["unknown", "employee", "contractor", "government"] = "unknown"
    reminder_id: uuid.UUID | None = None


@router.post("/cases", status_code=201, tags=["cases"])
async def create_case(body: CaseIn, principal: Writer, db: Db) -> dict[str, Any]:
    case = await cases.create(db, principal, **body.model_dump())
    await db.refresh(case)
    return await cases.view(db, case)


@router.get("/cases", tags=["cases"])
async def list_cases(
    principal: Reader,
    db: Db,
    kind: Literal["offer", "contract", "issue", "settlement"] | None = None,
    status: Literal["open", "archived"] | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    sort: Literal["newest", "oldest"] = "newest",
    cursor: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = PAGE,
) -> dict[str, Any]:
    """``q`` finds words of the title among all of the person's cases. ``total`` counts all pages."""
    ids = await cases.named(db, principal.sub, q, kind=kind, status=status) if q else None
    rows, following = await cases.listing(
        db, principal.sub, kind=kind, status=status, oldest=sort == "oldest", cursor=cursor, limit=limit, ids=ids
    )
    total = await cases.count(db, principal.sub, kind=kind, status=status) if ids is None else len(ids)
    page = Page([await cases.view(db, case, review) for case, review in rows], following).body()
    return page | {"total": total}


@router.post("/cases/options", tags=["cases"])
async def case_options(body: CaseOptions, principal: Reader, db: Db) -> dict[str, Any]:
    """Pick an open case for a reminder by title. Send words in the body. Only IDs and titles are returned."""
    return (await cases.options(db, principal.sub, body.q, body.cursor, body.limit)).body()


@router.get("/cases/{case_id}", tags=["cases"])
async def get_case(case_id: uuid.UUID, principal: Reader, db: Db) -> dict[str, Any]:
    case = await cases.owned_case(db, principal.sub, case_id)
    cipher = await cipher_for(db, principal.sub)
    terms = await offers.terms_of(db, case)
    return await cases.view(db, case) | {
        "documents": [_document(d) | {"name": cipher.open(d.name_enc)} for d in await cases.documents(db, case)],
        "terms": terms.model_dump() if terms else None,
        "has_plan": case.plan_enc is not None,
        "calculations": (await calculations.saved(db, principal.sub, case.id)).items,
    }


@router.get("/cases/{case_id}/report", tags=["cases"])
async def case_report(case_id: uuid.UUID, principal: ReviewReader, db: Db) -> Response:
    """The review, the offer's terms and the saved calculations as a PDF, in Persian."""
    return _pdf(await report.for_case(db, principal, case_id), "separ-case.pdf")


class CasePatch(Body):
    status: Literal["open", "archived"]


@router.patch("/cases/{case_id}", tags=["cases"])
async def update_case(case_id: uuid.UUID, body: CasePatch, principal: Writer, db: Db) -> dict[str, Any]:
    case = await cases.owned_case(db, principal.sub, case_id, for_update=True)
    case.status = body.status
    await db.commit()
    await db.refresh(case)
    return await cases.view(db, case)


@router.delete("/cases/{case_id}", status_code=204, tags=["cases"])
async def delete_case(case_id: uuid.UUID, principal: Writer, db: Db) -> Response:
    await cases.purge(db, await cases.owned_case(db, principal.sub, case_id, for_update=True), "user_request")
    await db.commit()
    return Response(status_code=204)


def _pdf(data: bytes, name: str) -> Response:
    headers = {"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"}
    return Response(data, media_type="application/pdf", headers=headers)


def _document(row: CaseDocument) -> dict[str, Any]:
    return {
        "id": row.id,
        "case_id": row.case_id,
        "version": row.version,
        "status": row.status,
        "content_type": row.content_type,
        "size": row.size,
        "created_at": row.created_at,
    }


@router.post("/cases/{case_id}/documents", status_code=202, tags=["cases"])
async def upload_document(case_id: uuid.UUID, file: UploadFile, principal: Writer, db: Db) -> dict[str, Any]:
    """Store the contract and queue its review. Read the result at ``GET /cases/{case_id}/review``."""
    document = await cases.add_document(
        db,
        principal,
        case_id,
        name=(file.filename or "document")[:255],
        content_type=(file.content_type or "").split(";")[0].strip().lower(),
        data=await file.read(cases.MAX_BYTES + 1),
    )
    await db.refresh(document)
    return _document(document)


@router.get("/cases/{case_id}/documents/{document_id}/url", tags=["cases"])
async def document_url(
    case_id: uuid.UUID, document_id: uuid.UUID, principal: Reader, db: Db, download: bool = False
) -> dict[str, str]:
    """A link to the person's own file that works for five minutes."""
    case = await cases.owned_case(db, principal.sub, case_id)
    for document in await cases.documents(db, case):
        if document.id == document_id:
            await db.commit()
            return {"url": await cases.file_link(document, download=download)}
    raise not_found("Document")


# ---- offers ---------------------------------------------------------------------------------------


@router.put("/cases/{case_id}/terms", status_code=204, tags=["offers"])
async def save_terms(case_id: uuid.UUID, body: offers.Terms, principal: Writer, db: Db) -> Response:
    await offers.save_terms(db, principal, case_id, body)
    return Response(status_code=204)


@router.delete("/cases/{case_id}/terms", status_code=204, tags=["offers"])
async def delete_terms(case_id: uuid.UUID, principal: Writer, db: Db) -> Response:
    await offers.save_terms(db, principal, case_id, None)
    return Response(status_code=204)


@router.post("/offers/search", tags=["offers"])
async def search_offers(body: OfferSearch, principal: Reader, db: Db) -> dict[str, Any]:
    """Browse your open cases with terms or search their titles. Selected IDs are checked against the same list."""
    return await offers.search_history(db, principal.sub, body.q, body.cursor, body.limit, body.selected)


@router.get("/offers/compare", tags=["offers"])
async def compare_offers(
    principal: ReviewReader, db: Db, case_id: Annotated[list[uuid.UUID], Query(min_length=1, max_length=4)]
) -> dict[str, Any]:
    """Up to four cases side by side: pay after deductions, terms, findings, and the pay reported in Shafaf."""
    items = await offers.compare(db, principal, case_id)
    return {"items": items, "ranking": await offers.ranked(db, principal, items)}


class OfferIn(Body):
    title: str = Field(min_length=1, max_length=255)
    terms: offers.Terms
    answer_by: date | None = None
    handover: handovers.Ref | None = None


@router.post("/offers", status_code=201, tags=["offers"])
async def add_offer(body: OfferIn, principal: Writer, db: Db) -> dict[str, uuid.UUID]:
    """A case with the offer's terms, and a reminder when the offer has to be answered by a date. An offer that
    another product handed over is kept once, however often it is sent."""
    case_id = await handovers.keep(
        db, principal, title=body.title, terms=body.terms, answer_by=body.answer_by, ref=body.handover
    )
    return {"id": case_id}


@router.post("/offers/handover", tags=["offers"])
async def read_handover(body: handovers.Ref, principal: Writer) -> handovers.Offer:
    """An offer the person sent from another Resana product. Reading it stores nothing. The id is a secret for
    fifteen minutes, so it is in the body and not in the address."""
    return await handovers.read(principal, body)


@router.get("/offers/weights", tags=["offers"])
async def offer_weights(principal: Reader, db: Db) -> offers.Weights:
    return await offers.weights_of(db, principal.sub)


@router.put("/offers/weights", status_code=204, tags=["offers"])
async def save_offer_weights(body: offers.Weights, principal: Writer, db: Db) -> Response:
    """How much each part of an offer matters to the person. The next comparison is ordered by it."""
    await offers.save_weights(db, principal, body)
    return Response(status_code=204)


@router.get("/advice", tags=["cases"])
async def next_steps(
    principal: ReviewReader, db: Db, case_id: uuid.UUID | None = None, more: bool = False
) -> dict[str, Any]:
    """The four most pressing next steps, or with ``more`` all of them, with the rows each one comes from."""
    found = await advice.steps(db, principal, case_id)
    return {"items": found if more else found[: advice.SHOWN], "total": len(found)}


class DismissIn(Body):
    key: str = Field(pattern=r"^[a-z_]{3,40}:[0-9a-f-]{36}$")


@router.post("/advice/dismissed", status_code=204, tags=["cases"])
async def dismiss_step(body: DismissIn, principal: Writer, db: Db) -> Response:
    """Not useful: this step does not come back."""
    await advice.dismiss(db, principal, body.key)
    return Response(status_code=204)


@router.get("/cases/{case_id}/date-suggestions", tags=["reminders"])
async def date_suggestions(case_id: uuid.UUID, principal: Reader, db: Db) -> dict[str, Any]:
    """Dates that follow from the saved terms and are not saved as reminders yet."""
    return {"items": await reminders.suggested(db, principal, case_id)}


# ---- negotiating pay ------------------------------------------------------------------------------


@router.get("/cases/{case_id}/negotiation", tags=["negotiation"])
async def negotiation_plan(case_id: uuid.UUID, principal: ReviewReader, db: Db) -> dict[str, Any]:
    return await negotiation.view(db, principal, case_id)


@router.put("/cases/{case_id}/negotiation", status_code=204, tags=["negotiation"])
async def save_negotiation_plan(case_id: uuid.UUID, body: negotiation.Plan, principal: Letters, db: Db) -> Response:
    await negotiation.save(db, principal, case_id, body)
    return Response(status_code=204)


@router.delete("/cases/{case_id}/negotiation", status_code=204, tags=["negotiation"])
async def delete_negotiation_plan(case_id: uuid.UUID, principal: Letters, db: Db) -> Response:
    await negotiation.remove(db, principal, case_id)
    return Response(status_code=204)


class MessageIn(Body):
    ai: bool = False


@router.post("/cases/{case_id}/negotiation/message", status_code=201, tags=["negotiation"])
async def write_negotiation_message(case_id: uuid.UUID, body: MessageIn, principal: Letters, db: Db) -> dict[str, Any]:
    """A message from the plan. With ``ai`` it is worded by a model and counts as one monthly question."""
    return await negotiation.write(db, principal, case_id, ai=body.ai)


class MessageText(Body):
    text: str = Field(min_length=1, max_length=5000)


@router.put("/cases/{case_id}/negotiation/message", status_code=204, tags=["negotiation"])
async def edit_negotiation_message(case_id: uuid.UUID, body: MessageText, principal: Letters, db: Db) -> Response:
    await negotiation.save_message(db, principal, case_id, body.text)
    return Response(status_code=204)


# ---- reviews -------------------------------------------------------------------------------------


@router.get("/cases/{case_id}/review", tags=["reviews"])
async def latest_review(case_id: uuid.UUID, principal: ReviewReader, db: Db) -> dict[str, Any]:
    case = await cases.owned_case(db, principal.sub, case_id)
    return await reviews.view(db, await reviews.latest(db, case))


@router.get("/cases/{case_id}/clauses", tags=["reviews"])
async def list_clauses(case_id: uuid.UUID, principal: ReviewReader, db: Db) -> dict[str, Any]:
    case = await cases.owned_case(db, principal.sub, case_id)
    return await reviews.clauses(db, await reviews.latest(db, case))


@router.get("/cases/{case_id}/terms/found", tags=["reviews"])
async def terms_in_the_file(case_id: uuid.UUID, principal: ReviewReader, db: Db) -> dict[str, Any]:
    """Pay, hours and periods the last document states, each with the words it was read from. Nothing is stored."""
    return {"items": await reviews.terms_found(db, await cases.owned_case(db, principal.sub, case_id))}


@router.get("/cases/{case_id}/changes", tags=["reviews"])
async def contract_changes(
    case_id: uuid.UUID,
    principal: ReviewReader,
    db: Db,
    before: Annotated[int | None, Query(ge=1)] = None,
    after: Annotated[int | None, Query(ge=1)] = None,
) -> dict[str, Any]:
    """Two versions of the document line by line; without numbers, the last two."""
    return await reviews.changes(db, await cases.owned_case(db, principal.sub, case_id), before, after)


class CompareIn(Body):
    before: int = Field(ge=1, strict=True)
    after: int = Field(ge=1, strict=True)
    before_review_id: uuid.UUID
    after_review_id: uuid.UUID
    allow_rule_labels: Literal[True]


@router.post("/cases/{case_id}/changes/highlights", tags=["reviews"])
async def comparison_highlights(
    case_id: uuid.UUID, body: CompareIn, principal: ReviewReader, db: Db, response: Response
) -> dict[str, Any]:
    """Choose up to two comparison findings to inspect. Only public rule labels go to the model."""
    check_scope(principal, "separ.reviews:write")
    response.headers["Cache-Control"] = "private, no-store"
    return await comparison.highlights(
        db, principal, case_id, body.before, body.after, body.before_review_id, body.after_review_id
    )


@router.post("/cases/{case_id}/reviews", status_code=202, tags=["reviews"])
async def review_again(case_id: uuid.UUID, principal: ReviewWriter, db: Db) -> dict[str, Any]:
    review = await reviews.rerun(db, principal, case_id)
    return {"id": review.id, "case_id": review.case_id, "document_id": review.document_id, "status": review.status}


class FlagPatch(Body):
    user_status: Literal["open", "resolved", "accepted_risk"]


@router.patch("/reviews/{review_id}/flags/{flag_id}", tags=["reviews"])
async def update_flag(
    review_id: uuid.UUID, flag_id: uuid.UUID, body: FlagPatch, principal: ReviewWriter, db: Db
) -> dict[str, Any]:
    await reviews.set_flag(db, principal, review_id, flag_id, body.user_status)
    return {"id": flag_id, "user_status": body.user_status}


class DraftIn(Body):
    flag_ids: list[uuid.UUID] | None = Field(default=None, max_length=100)


@router.post("/reviews/{review_id}/negotiation-drafts", status_code=201, tags=["reviews"])
async def create_draft(review_id: uuid.UUID, body: DraftIn, principal: Letters, db: Db) -> dict[str, Any]:
    return await reviews.draft(db, principal, review_id, body.flag_ids)


@router.get("/reviews/{review_id}/negotiation-drafts", tags=["reviews"])
async def list_drafts(review_id: uuid.UUID, principal: ReviewReader, db: Db) -> dict[str, Any]:
    return {"items": await reviews.drafts(db, principal, review_id)}


class DraftText(Body):
    text: str = Field(min_length=1, max_length=8000)


@router.put("/negotiation-drafts/{draft_id}", status_code=204, tags=["reviews"])
async def edit_draft(draft_id: uuid.UUID, body: DraftText, principal: Letters, db: Db) -> Response:
    await reviews.edit_draft(db, principal, draft_id, body.text)
    return Response(status_code=204)


@router.delete("/negotiation-drafts/{draft_id}", status_code=204, tags=["reviews"])
async def delete_draft(draft_id: uuid.UUID, principal: Letters, db: Db) -> Response:
    await reviews.delete_draft(db, principal, draft_id)
    return Response(status_code=204)


# ---- sharing -------------------------------------------------------------------------------------


class ShareIn(Body):
    lawyer_id: uuid.UUID
    scope: Literal["summary", "selected", "full"]
    document_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    allow_download: bool = False
    expires_at: AwareDatetime | None = None


@router.post("/cases/{case_id}/shares", status_code=201, tags=["sharing"])
async def share_case(case_id: uuid.UUID, body: ShareIn, principal: Sharer, db: Db) -> dict[str, Any]:
    share = await shares.create(db, principal, case_id=case_id, **body.model_dump())
    return {"id": share.id, "case_id": case_id, "scope": share.scope, "expires_at": share.expires_at}


@router.get("/cases/{case_id}/shares", tags=["sharing"])
async def list_shares(case_id: uuid.UUID, principal: Reader, db: Db) -> dict[str, Any]:
    """Who the case is or was shared with, and each time they opened it."""
    return {"items": await shares.for_case(db, principal.sub, case_id)}


@router.delete("/shares/{share_id}", status_code=204, tags=["sharing"])
async def revoke_share(share_id: uuid.UUID, principal: Sharer, db: Db) -> Response:
    await shares.revoke(db, principal, share_id)
    return Response(status_code=204)


@router.get("/shared-cases", tags=["sharing"])
async def shared_with_me(principal: Reader, db: Db) -> dict[str, Any]:
    return {"items": await shares.with_lawyer(db, principal)}


class DeclarationIn(Body):
    no_conflict_of_interest: Literal[True]


@router.post("/shared-cases/{share_id}/declaration", status_code=204, tags=["sharing"])
async def declare(share_id: uuid.UUID, body: DeclarationIn, principal: Reader, db: Db) -> Response:
    await shares.declare_no_conflict(db, principal, share_id)
    return Response(status_code=204)


@router.get("/shared-cases/{share_id}", tags=["sharing"])
async def shared_case(share_id: uuid.UUID, principal: Reader, db: Db) -> dict[str, Any]:
    return await shares.shared_case(db, principal, share_id)


class OpinionIn(Body):
    verdict: Literal["agree", "disagree", "depends"]
    note: str | None = Field(default=None, max_length=1500)


@router.put("/shared-cases/{share_id}/flags/{flag_id}/opinion", status_code=204, tags=["sharing"])
async def give_opinion(share_id: uuid.UUID, flag_id: uuid.UUID, body: OpinionIn, principal: Reader, db: Db) -> Response:
    """The lawyer the case is shared with says whether a finding holds. The owner sees it with their name."""
    await shares.give_opinion(db, principal, share_id, flag_id, body.verdict, body.note)
    return Response(status_code=204)


@router.delete("/shared-cases/{share_id}/flags/{flag_id}/opinion", status_code=204, tags=["sharing"])
async def withdraw_opinion(share_id: uuid.UUID, flag_id: uuid.UUID, principal: Reader, db: Db) -> Response:
    await shares.give_opinion(db, principal, share_id, flag_id, None, None)
    return Response(status_code=204)


@router.get("/shared-cases/{share_id}/documents/{document_id}", tags=["sharing"])
async def shared_document(share_id: uuid.UUID, document_id: uuid.UUID, principal: Reader, db: Db) -> dict[str, Any]:
    return await shares.shared_document(db, principal, share_id, document_id)
