"""The MCP server at ``/mcp/`` (Streamable HTTP), with the tools of ``deploy/resana/product.yaml``.

Each tool checks the same token and scope as the REST route it mirrors and calls the same service.
"""

import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import date
from functools import wraps
from typing import Annotated, Any, Literal, cast
from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import AwareDatetime, Field, ValidationError
from starlette.applications import Starlette

from separ_api import __version__
from separ_api.api.letters import LetterOut
from separ_api.core_auth import Principal
from separ_api.core_client import CoreError
from separ_api.db import sessions
from separ_api.domain.letters import Kind
from separ_api.domain.text import search_words
from separ_api.errors import Problem
from separ_api.mcp_actions import BY_HAND, HINTS, approval, private, register, same_name
from separ_api.mcp_auth import arguments, caller
from separ_api.mcp_money import PRICE, calculator_inputs, entered, in_rials, money, to_toman
from separ_api.mcp_once import OnceServer
from separ_api.services import calculations, cases, lawyers, letters, offers, questions, reviews, shares
from separ_api.services.common import DISCLAIMER, parse_id
from separ_api.services.reference import TEHRAN
from separ_api.settings import get_settings

_READ = ToolAnnotations(readOnlyHint=True, openWorldHint=False)

mcp_server = OnceServer(
    "separ",
    version=__version__,
    instructions=(
        "Iranian labour-law help for the person you act for: their contract reviews, a rights calculator, answers "
        "with citations, letters, reminders and verified lawyers. What reaches another person waits for their yes, "
        "and a final step returns the page where they do it: give them that link. It is legal information, not legal representation: say so when you "
        "pass it on. Every amount is in toman, in and out: 25 million toman is 25000000. Repeat the amount a tool says "
        "was entered, in words, before the result."
    ),
)


@asynccontextmanager
async def _errors() -> AsyncIterator[None]:
    """A failure reaches the agent as a tool error with a stable code, never as an answer."""
    try:
        yield
    except Problem as exc:
        raise ToolError(f"{exc.slug.replace('-', '_')}: {exc.title}") from exc
    except CoreError as exc:
        raise ToolError("core_unavailable: this is unavailable right now") from exc
    except HTTPException as exc:
        raise ToolError(f"error: {exc.detail}") from exc


def _tool[**P](
    name: str, description: str, annotations: ToolAnnotations
) -> Callable[[Callable[P, Awaitable[dict[str, Any]]]], Callable[P, Awaitable[dict[str, Any]]]]:
    def register(func: Callable[P, Awaitable[dict[str, Any]]]) -> Callable[P, Awaitable[dict[str, Any]]]:
        @wraps(func)
        async def run(*args: P.args, **kwargs: P.kwargs) -> dict[str, Any]:
            async with _errors():
                return cast(dict[str, Any], jsonable_encoder(await func(*args, **kwargs)))

        mcp_server.tool(name=name, description=description, annotations=annotations, meta=private(BY_HAND[name][0]))(
            run
        )
        return run

    return register


def _web(path: str) -> str:
    return f"{get_settings().SEPAR_WEB_URL.rstrip('/')}{path}"


# always the same words, so that they tell nothing about what a title says
UNNAMED = {
    "titles": "An assistant cannot read the titles of cases, because they can name an employer or a dispute. If the "
    "person asks for a case by a name, do not say there is none: say this, and give the links of their cases "
    "with kind and day."
}


@_tool("list_my_cases", "The person's own cases, with the state of the latest review of each.", _READ)
async def list_my_cases(
    ctx: Context,
    kind: Literal["offer", "contract", "issue", "settlement"] | None = None,
    status: Literal["open", "archived"] | None = None,
    cursor: str | None = None,
    limit: Annotated[int, Field(ge=1, le=20)] = 20,
) -> dict[str, Any]:
    principal = await caller(ctx, "separ.cases:read")
    async with sessions()() as session:
        rows, following = await cases.listing(
            session, principal.sub, kind=kind, status=status, cursor=cursor, limit=limit
        )
        total = await cases.count(session, principal.sub, kind=kind, status=status)
    return (
        (UNNAMED if rows and not principal.is_human else {})
        | {
            "total": total,
            "items": [
                {
                    "case_id": case.id,
                    "kind": case.kind,
                    # the person's own title may name an employer, so an agent gets a neutral one
                    "title": cases.neutral_title(case.created_at),
                    "coverage": case.coverage,
                    "latest_review": {"review_id": review.id, "status": review.status, "counts": review.counts}
                    if review
                    else None,
                    "updated_at": case.updated_at,
                    "page": _web(f"/cases/{case.id}"),
                }
                for case, review in rows
            ],
        }
        | (
            {"next_cursor": following, "more": "There are more: call again with cursor set to next_cursor"}
            if following
            else {}
        )
    )


@_tool(
    "search_records",
    "Search the person's own cases by the words of the title. An agent finds them by kind and day only, because a title "
    "can name an employer or a dispute. Pass next_cursor as cursor with the same query to continue.",
    _READ,
)
async def search_records(
    ctx: Context,
    q: Annotated[str, Field(min_length=2, max_length=80)],
    limit: Annotated[int, Field(ge=1, le=20)] = 6,
    cursor: Annotated[str | None, Field(pattern=r"^[0-9]{1,9}$")] = None,
) -> dict[str, Any]:
    principal = await caller(ctx)
    personal = "separ.cases:read" in principal.scopes
    # The dedicated signed-in search page can show verified public profiles.
    # Ordinary agents use find_lawyers and may never infer private case titles.
    directory = (
        principal.search_page
        and "separ.lawyers:read" in principal.scopes
        and any(c.isalnum() for c in q)
        and bool(search_words(q))
    )
    if not personal and not directory:
        return {"total": 0, "items": []}
    own_words = principal.is_human or principal.search_page
    offset = int(cursor or 0)
    total = 0
    items: list[dict[str, str]] = []
    async with sessions()() as session:
        if personal:
            total, found = await cases.search(session, principal.sub, q, limit, own_words=own_words, offset=offset)
            items.extend(
                {"id": str(key), "kind": "case", "title": title, "note": "", "url": _web(f"/cases/{key}")}
                for key, title in found
            )
        if directory:
            if len(items) < limit:
                rows = await lawyers.listing(session, query=q, offset=max(0, offset - total), limit=limit - len(items))
                items.extend(
                    {
                        "id": str(row.id),
                        "kind": "lawyer",
                        "title": row.full_name,
                        "note": row.city or "",
                        "url": _web(f"/lawyers/{row.id}"),
                    }
                    for row in rows
                )
            total += await lawyers.count(session, query=q)
    end = offset + len(items)
    return ({} if own_words else UNNAMED) | {
        "total": total,
        **({"next_cursor": str(end)} if items and end < total else {}),
        "items": items,
    }


@_tool(
    "review_contract",
    "The result of the review of a contract the person uploaded to Separ themselves: flags with the law they rest "
    "on, and missing items. It starts nothing, uses no quota and never quotes the contract.",
    _READ,
)
async def review_contract(ctx: Context, case_id: str, document_id: str | None = None) -> dict[str, Any]:
    principal = await caller(ctx, "separ.reviews:read")
    async with sessions()() as session:
        case = await cases.owned_case(session, principal.sub, parse_id(case_id, "Case"))
        document = parse_id(document_id, "Document") if document_id else None
        review = await reviews.latest(session, case, document)
        if review.status == "failed":
            raise ToolError(f"review_failed: {review.error_code}")
        view = await reviews.view(session, review, clause_text=False)
    view.pop("negotiation_text")
    return view | {"review_id": view.pop("id")}


@_tool(
    "calculate_rights",
    "Net pay, severance or yearly bonus (eidi) under Iranian law, calculated from published tables. Amounts are in "
    "TOMAN, the whole amount (25 million toman is 25000000, not 25), or with the unit the person said, such as "
    "«25 میلیون تومان» or «250000000 ریال». Inputs: net_pay {gross_salary_toman, children_count, year?}; severance "
    "{base_salary_toman, days_worked}; eidi {base_salary_toman, days_worked, year?}; scenario {monthly_pay_toman, on, "
    "raise_percent?, weekly_hours?, new_weekly_hours?, overtime_hours?, children_count?, base_salary_toman?, "
    "started_on?} for pay from the date `on`, with severance and bonus when started_on is given because the person "
    "leaves then. Nothing is saved. Repeat the entered amount in words before the result.",
    _READ,
)
async def calculate_rights(
    ctx: Context, type: calculations.CalcType, inputs: dict[str, Any], as_of_date: date | None = None
) -> dict[str, Any]:
    await caller(ctx, "separ.calculations:write")
    sent = calculator_inputs(type, inputs)
    parsed = in_rials(type, sent)
    async with sessions()() as session:
        result, _ = await calculations.compute(session, parsed, as_of_date)
    told = await entered(sent, year=sent.get("year"), as_of=getattr(parsed, "on", as_of_date))
    return told | {"type": type, "result": to_toman(result, calculated=True), "disclaimer": DISCLAIMER}


@_tool(
    "compare_offers",
    "Two to four of the person's offers side by side, from the terms they entered: pay after deductions, hours, "
    "leave, notice, benefits, reported market pay with its sample, and an order by the weights the person set.",
    _READ,
)
async def compare_offers(
    ctx: Context, case_ids: Annotated[list[str], Field(min_length=2, max_length=4)]
) -> dict[str, Any]:
    principal = await caller(ctx, "separ.reviews:read")
    async with sessions()() as session:
        items = await offers.compare(session, principal, [parse_id(c, "Case") for c in case_ids])
        ranking = await offers.ranked(session, principal, items)
    # the person's own title may name an employer
    kept = ("id", "terms", "value", "next_deadline", "latest_review")
    shown = to_toman([{k: item[k] for k in kept} for item in items])
    return {"items": shown, "ranking": ranking, "disclaimer": DISCLAIMER}


@_tool(
    "ask_labor_law",
    "Answer what right a person has at work in Iran: unpaid or incomplete pay (حقوق ناقص), overtime, insurance, leave, "
    "trial period, leaving, severance. Call it first for such a question, in the person's words; it needs nothing "
    "else. It answers from approved provisions, with citations, or says there is no reliable answer. An answer uses one of the person's monthly questions. When outcome is working, call it again "
    "with the same words. Take every number, period, amount and "
    "article only from approved_texts, exactly as written there, and name the source.",
    ToolAnnotations(readOnlyHint=True, openWorldHint=True),
)
async def ask_labor_law(ctx: Context, question: Annotated[str, Field(min_length=3, max_length=1000)]) -> dict[str, Any]:
    principal = await caller(ctx, "separ.questions:read")
    answer = await questions.ask_and_wait(sessions(), principal, question)
    if answer["status"] in ("queued", "running"):
        return {
            "question_id": answer["id"],
            "outcome": "working",
            "how_to_tell": "The answer is still being written. Call ask_labor_law again now with exactly the same "
            "question: that waits for this answer and is not counted again. Until then state no rule of your own.",
        }
    answered = answer["status"] == "answered"
    async with sessions()() as session:
        texts = await questions.approved_texts(session, answer["claims"])
    return {
        "question_id": answer["id"],
        "outcome": "answered" if answered else "refused",
        "claims": answer["claims"],
        "approved_texts": texts,
        "how_to_tell": (
            "Quote numbers, periods, amounts and articles only from approved_texts, with their unit and the source, "
            "and add none of your own. What the texts do not say is not law: put it, if at all, in a last paragraph "
            "that begins by saying it is your own suggestion."
            if answered
            else "Say that no approved source answers this, and offer a lawyer. State no rule, number or article of "
            "your own, and nothing about what a contract may contain or prove."
        ),
        "disclaimer": DISCLAIMER,
    }


@_tool(
    "find_lawyers",
    "Labour lawyers Separ's staff verified, with their hourly price in toman. The person books on Separ themselves.",
    _READ,
)
async def find_lawyers(
    ctx: Context,
    query: Annotated[str | None, Field(max_length=200, description="Words of the name or the profile")] = None,
    city: str | None = None,
    max_hourly_price_toman: money(PRICE) | None = None,  # type: ignore[valid-type]
    sort: Literal["verified", "price"] = "verified",
    limit: Annotated[int, Field(ge=1, le=20)] = 10,
    after: Annotated[uuid.UUID | None, Field(description="lawyer_id of the last one shown, to read on")] = None,
) -> dict[str, Any]:
    await caller(ctx, "separ.lawyers:read")
    most = None if max_hourly_price_toman is None else max_hourly_price_toman * 10
    async with sessions()() as session:
        rows = await lawyers.listing(
            session, city=city, max_price=most, query=query, sort=sort, after=after, limit=limit + 1
        )
        total = await lawyers.count(session, city, most, query)
    more = {"more": f"There are more: call again with after={rows[limit - 1].id}"} if len(rows) > limit else {}
    return {
        "items": [
            {
                "lawyer_id": row.id,
                "lawyer_name": row.full_name,
                "city": row.city,
                "hourly_rate_toman": row.hourly_rate_irr // 10,
                "license_authority": row.license_authority,
                "verified_at": row.verified_at,
            }
            for row in rows[:limit]
        ],
        "total": total,
        **more,
        "booking_url": _web("/lawyers"),
    }


@_tool(
    "create_negotiation_draft",
    "Write and save a polite message to the employer about flags of a finished review, by default every conflict "
    "and high risk. Separ sends it to nobody.",
    ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False),
)
async def create_negotiation_draft(ctx: Context, review_id: str, flag_ids: list[str] | None = None) -> dict[str, Any]:
    principal = await caller(ctx, "separ.reviews:write")
    chosen = None if flag_ids is None else [parse_id(f, "Flag") for f in flag_ids]
    async with sessions()() as session:
        draft = await reviews.draft(session, principal, parse_id(review_id, "Review"), chosen)
    return draft | {"draft_id": draft.pop("id")}


async def _letter(
    principal: Principal, kind: Kind, fields: dict[str, Any], case_id: uuid.UUID | None
) -> dict[str, Any]:
    async with sessions()() as session:
        try:
            return await letters.write(session, principal, kind, fields, case_id)
        except RequestValidationError as exc:
            problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
            raise ToolError(f"invalid_letter: {problems}") from exc


def _letter_page(letter_id: uuid.UUID | str, **filled: str | None) -> str:
    """The letter's page with the e-mail form filled in. What follows ``#`` never reaches a server or its log."""
    given = urlencode({k: v for k, v in filled.items() if v})
    return _web(f"/letters/{letter_id}") + (f"#{given}" if given else "")


@_tool(
    "draft_letter",
    "Write and keep a Persian draft letter for the person: resignation {full_name, employer, written_on, job_title, "
    "last_day, reason?}; certificate {full_name, employer, written_on, job_title, started_on, ended_on?, purpose?, "
    "with_salary?}; objection {full_name, employer, written_on, subject: wage|dismissal|insurance|overtime|other, "
    "what_happened, request}. Dates as YYYY-MM-DD. Nothing is sent by this tool.",
    ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False),
)
async def draft_letter(
    ctx: Context, kind: Literal["resignation", "certificate", "objection"], fields: dict[str, Any]
) -> dict[str, Any]:
    principal = await caller(ctx, "separ.letters:write")
    letter = await _letter(principal, kind, fields, None)
    return {
        "letter_id": letter["id"],
        "text": letter["text"],
        "basis": letter["basis"],
        "signed_off": letter["signed_off"],
        "edit_url": _web(f"/letters/{letter['id']}"),
        "disclaimer": DISCLAIMER,
    }


@_tool(
    "send_letter",
    "Send one of the person's saved letters by e-mail. An agent always needs the person's approval of that letter and "
    "that address first: call again with the same arguments once they approved. reply_to is the person's own address. "
    "Put the letter's text as get_letter shows it, unchanged, in text: the person then reads what they approve.",
    ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
)
async def send_letter(
    ctx: Context, letter_id: str, to: str, reply_to: str, subject: str, text: str | None = None
) -> dict[str, Any]:
    principal = await caller(ctx, "separ.letters:write")
    wanted = parse_id(letter_id, "Letter")
    try:
        out = LetterOut(to=to, reply_to=reply_to, subject=subject)
    except ValidationError as exc:
        raise ToolError("invalid_letter: check the addresses and the subject") from exc
    async with sessions()() as session:
        letter = await letters.one(session, principal, wanted)
        await session.commit()
        if (text is None and principal.agent is None) or (text is not None and text != letter["text"]):
            raise ToolError(
                "wrong_text: the saved letter says something else. Nothing was sent; read get_letter again."
            )
        if principal.agent is not None:
            if letter["kind"] in ("offer_reply", "resignation"):
                return {
                    "status": "requires_human",
                    "reason": "Only the person answers an offer or resigns. The page is filled in; they send it.",
                    "page": _letter_page(wanted, to=out.to, subject=out.subject),
                }
            summary = (
                f"Send this letter to {out.to}, reply to {out.reply_to}, subject «{out.subject}»:\n\n{letter['text']}"
            )
            facts = {"letter_id": str(wanted), "text": letter["text"], **out.model_dump()}
            waiting = await approval(
                principal,
                tool="send_letter",
                summary=summary,
                facts=facts,
                arguments=arguments(ctx),
                page=f"/letters/{wanted}",
                shown=text is not None,
            )
            if waiting:
                return waiting
        await letters.send(session, principal, wanted, review_id=letter["review_id"], **out.model_dump())
    return {"status": "completed", "letter_id": letter_id}


@_tool(
    "share_case_with_lawyer",
    "Give a verified lawyer access to one of the person's cases. It needs a consultation that lawyer confirmed, and "
    "an agent always needs the person's approval first: call again with the same arguments once they approved.",
    ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
)
async def share_case_with_lawyer(
    ctx: Context,
    case_id: str,
    lawyer_id: str,
    lawyer_name: str,
    scope: Literal["summary", "selected", "full"],
    document_ids: list[str] | None = None,
    allow_download: bool = False,
    expires_at: AwareDatetime | None = None,
) -> dict[str, Any]:
    principal = await caller(ctx, "separ.shares:write")
    wanted: dict[str, Any] = {
        "case_id": parse_id(case_id, "Case"),
        "lawyer_id": parse_id(lawyer_id, "Lawyer"),
        "scope": scope,
        "document_ids": sorted({parse_id(d, "Document") for d in document_ids or []}),
        "expires_at": expires_at,
    }
    async with sessions()() as session:
        try:
            _, lawyer, consultation, _ = await shares.plan(session, principal.sub, **wanted)
        except Problem as exc:
            if exc.slug != "consultation-required":
                raise
            return {"status": "requires_human", "reason": exc.title, "booking_url": _web("/lawyers")}
        await session.commit()  # no connection is held while Core and the person answer
        same_name(lawyer_name, lawyer.full_name)
        if principal.agent is not None:
            extent = {"summary": "the findings only", "selected": "the chosen documents", "full": "the whole case"}
            summary = (
                f"Share {extent[scope]} with the lawyer {lawyer.full_name} ({lawyer.license_authority}), who confirmed a "
                f"consultation on {consultation.start_time.astimezone(TEHRAN):%Y-%m-%d %H:%M}. Downloading files: "
                f"{'allowed' if allow_download else 'not allowed'}. You can end access at any time."
            )
            facts = cast(dict[str, Any], jsonable_encoder(wanted | {"allow_download": allow_download}))
            waiting = await approval(
                principal,
                tool="share_case_with_lawyer",
                summary=summary,
                facts=facts,
                arguments=arguments(ctx),
                page=f"/cases/{wanted['case_id']}?view=share",
            )
            if waiting:
                return waiting
        share = await shares.create(session, principal, allow_download=allow_download, **wanted)
        return {"status": "completed", "share_id": share.id, "expires_at": share.expires_at}


_ITEMS = {
    "case": "/cases/{id}",
    "offer_terms": "/cases/{id}?view=pay",
    "negotiation_plan": "/cases/{id}?view=negotiate",
    "negotiation_draft": "/cases/{id}",
    "letter": "/letters/{id}",
    "calculation": "/calculators",
    "question": "/questions",
    "reminder": "/reminders",
    "all_my_data": "/account",
}


@_tool(
    "delete_saved_item",
    "Delete a case, letter, question, calculation, reminder, message, offer terms, or all of the person's data in "
    "Separ. Deleting is for good, so this returns the page where the person presses the button. item_id is the "
    "letter's id for a letter and the case's id for everything that belongs to a case.",
    HINTS["critical"],
)
async def delete_saved_item(
    ctx: Context,
    kind: Literal[
        "case",
        "offer_terms",
        "negotiation_plan",
        "negotiation_draft",
        "letter",
        "calculation",
        "question",
        "reminder",
        "all_my_data",
    ],
    item_id: str | None = None,
) -> dict[str, Any]:
    principal = await caller(ctx, "separ.cases:read")
    page = _ITEMS[kind]
    if "{id}" in page:
        wanted = parse_id(item_id or "", "Item")
        async with sessions()() as session:  # only the person's own things have a page
            if kind == "letter":
                await letters.owned(session, principal.sub, wanted)
            else:
                await cases.owned_case(session, principal.sub, wanted)
        page = page.format(id=wanted)
    return {"status": "requires_human", "reason": "Deleting cannot be undone", "page": _web(page)}


@_tool(
    "answer_offer",
    "Accept, decline or reply to a job offer. Separ writes and keeps the reply as a letter; the person reads it and "
    "sends it themselves on the page this returns. Nothing is sent or accepted by this tool.",
    HINTS["critical"],
)
async def answer_offer(
    ctx: Context,
    case_id: str,
    full_name: str,
    employer: str,
    written_on: date,
    message: Annotated[str, Field(min_length=10, max_length=5000)],
    to: str | None = None,
) -> dict[str, Any]:
    principal = await caller(ctx, "separ.letters:write")
    fields = {"full_name": full_name, "employer": employer, "written_on": str(written_on), "message": message}
    letter = await _letter(principal, "offer_reply", fields, parse_id(case_id, "Case"))
    return {
        "status": "requires_human",
        "reason": "Only the person answers an offer. The reply is saved as a letter and was not sent.",
        "letter_id": letter["id"],
        "text": letter["text"],
        "page": _letter_page(letter["id"], to=to),
    }


_PAGES = {
    "add_contract_file": ("/cases/{id}?view=documents", "/cases"),
    "read_contract_text": ("/cases/{id}?view=clauses", "/cases"),
    "compare_contract_versions": ("/cases/{id}?view=documents", "/cases"),
    "download_case_pdf": ("/cases/{id}", "/cases"),
    "download_letter": ("/letters/{id}", "/letters"),
    "download_calculation_pdf": ("/calculators", "/calculators"),
    "download_calendar": ("/reminders", "/reminders"),
    "download_my_data": ("/account", "/account"),
    "lawyer_profile": ("/desk?view=profile", "/desk?view=profile"),
    "cases_shared_with_me": ("/desk?view=shared", "/desk?view=shared"),
}


@_tool(
    "open_separ_page",
    "Get the page where the person uploads or adds a contract file, reads or compares the contract's text, downloads "
    "a PDF, Word or calendar file or their data, applies as a lawyer, or opens cases shared with them. Files and the "
    "contract's words do not pass through an agent.",
    _READ,
)
async def open_separ_page(
    ctx: Context,
    goal: Literal[
        "add_contract_file",
        "read_contract_text",
        "compare_contract_versions",
        "download_case_pdf",
        "download_letter",
        "download_calculation_pdf",
        "download_calendar",
        "download_my_data",
        "lawyer_profile",
        "cases_shared_with_me",
    ],
    item_id: str | None = None,
) -> dict[str, Any]:
    """``item_id`` is the id of the case or the letter."""
    await caller(ctx)
    one, all_of_them = _PAGES[goal]
    return {"page": _web(one.format(id=parse_id(item_id, "Item")) if item_id else all_of_them)}


def _application() -> FastAPI:
    assert _app is not None  # set when the application is made
    return _app


_app: FastAPI | None = None
register(mcp_server, _application, _errors)


def mcp_app(app: FastAPI) -> Starlette:
    """A new app for each start: a session manager runs once. ``app`` has the routes the tools use."""
    global _app
    _app = app
    return mcp_server.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(allowed_hosts=get_settings().MCP_ALLOWED_HOSTS),
    )
