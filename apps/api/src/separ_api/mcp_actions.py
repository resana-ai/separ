"""What a person can do on Separ's pages, as tools for an agent acting for them.

Each action names the REST route it uses. Its input is the route's own model, and the tool calls the route inside this
process with the caller's own token, so permission, validation, limits and records are the same code. The routes refuse
an agent that calls them directly: only an action listed here opens its route to one, without the words of the person's
contract and the titles they typed.

``read`` and ``write`` act at once: a write stays in the person's own account and can be undone. ``outward`` reaches
another person and waits for the person's yes to exactly that. A step that is final, such as deleting for good or
answering an offer, is not done here at all: ``critical`` tools prepare it and return the page with the button.
"""

import uuid
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, time
from inspect import Parameter, Signature, signature
from typing import Annotated, Any, Literal, get_args, get_origin

import httpx
from fastapi import FastAPI
from fastapi.routing import APIRoute
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import AwareDatetime, BaseModel, Field
from pydantic_core import to_jsonable_python
from starlette.types import Receive, Scope, Send

from separ_api.api import cases, console, help, letters, me, reminders
from separ_api.core_auth import TOOL, Principal
from separ_api.db import sessions
from separ_api.mcp_address import address
from separ_api.mcp_auth import arguments, caller
from separ_api.mcp_money import calculator_inputs, entered, to_rials, to_toman, typed
from separ_api.services import lawyers, mcp_share
from separ_api.settings import get_settings

Class = Literal["read", "write", "outward", "critical"]
Json = dict[str, Any]
SHOWN = 20
HINTS = {
    "read": ToolAnnotations(readOnlyHint=True, openWorldHint=False),
    "write": ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False),
    "outward": ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    "critical": ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False),
}


def private(kind: str) -> Json | None:
    """Core shows the call and its approval to the person alone, never to a manager of the workspace."""
    return {"ai.resana/subject-only": True} if kind in ("outward", "critical") else None


ROUTES = {
    f"{method} {route.path}": route
    for router in (me.router, cases.router, help.router, letters.router, reminders.router, console.router)
    for route in router.routes
    if isinstance(route, APIRoute)
    for method in route.methods or ()
}


def web(path: str) -> str:
    return f"{get_settings().SEPAR_WEB_URL.rstrip('/')}{path}"


class Routes:
    """Calls Separ's own routes as the caller of one tool."""

    def __init__(self, app: FastAPI, tool: str, page: str, headers: Mapping[str, str]) -> None:
        self._app, self._tool, self._page = app, tool, page
        self._headers = {k: v for k in ("authorization", "x-resana-org") if (v := headers.get(k))}

    async def _asgi(self, scope: Scope, receive: Receive, send: Send) -> None:
        # a request from outside cannot set this: headers do not become keys of the scope
        await self._app(dict(scope) | {TOOL: self._tool}, receive, send)

    async def __call__(self, method: str, path: str, *, query: Json | None = None, body: Json | None = None) -> Any:
        transport = httpx.ASGITransport(self._asgi, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://separ", headers=self._headers) as http:
            answer = await http.request(method, f"/v1{path}", params=query, json=body)
        if answer.is_success:
            return answer.json() if answer.content else {}
        raise ToolError(_refusal(answer, self._page))


def _place(page: str, ids: Json) -> str:
    """The page of an action before there is a result: the list, when the page of one record is not known yet."""
    try:
        return page.format(**ids)
    except KeyError:
        return page.split("/{")[0]


def _missing(scope: str, page: str) -> str:
    return (
        f"forbidden: the assistant does not have the permission {scope}. Nothing was done. The person can do this "
        f"themselves at {web(page)}"
    )


def _refusal(answer: httpx.Response, page: str) -> str:
    try:
        problem = answer.json()
    except ValueError:
        problem = {}
    if answer.status_code == 403 and str(problem.get("title")).startswith("Missing scope "):
        return _missing(str(problem["title"]).removeprefix("Missing scope "), page)
    said = f"{problem.get('code', 'error')}: {problem.get('title') or 'Separ could not do this'}"
    if problem.get("errors"):
        wrong = (f"{'.'.join(map(str, e['loc'][1:]))}: {e['msg']}" for e in problem["errors"])
        return f"{said}. Correct these and try again: {'; '.join(wrong)}"
    if problem.get("detail"):
        said += f". {problem['detail']}"
    if answer.status_code in (401, 403):
        said += f". The person can do this themselves at {web(page)}"
    return said


@dataclass(frozen=True)
class Action:
    name: str
    route: str
    kind: Class
    says: str  # what the model reads when it looks for a tool
    page: str = ""  # where the person sees the result
    row: str = ""  # the page of one row of a list
    undo: str = ""
    keep: tuple[str, ...] = ()  # the only fields of a record an agent gets; empty means all but the hidden ones
    hide: tuple[str, ...] = ()
    omit: tuple[str, ...] = ()  # inputs an agent does not have
    query: tuple[str, ...] = ()
    # a route that replaces everything: where the present values are, so that the agent sends only the changes
    present: tuple[str, str] | None = None
    extra: dict[str, Any] = field(default_factory=dict)  # inputs only ``asks`` needs
    asks: Callable[[Routes, Json], Awaitable[str]] | None = None  # what the person approves, in words
    scope: str = ""  # with ``asks``: looked at first, so that nobody approves what is then refused


def same_name(said: str, name: str) -> None:
    """The person approves a name they can read, so it must be the name behind the id."""
    if " ".join(said.split()) != " ".join(name.split()):
        raise ToolError(f"wrong_name: this lawyer is «{name}». Nothing was done; check who the person means.")


def _same_time(given: Json, row: Json) -> None:
    if datetime.fromisoformat(given["starts_at"]) != datetime.fromisoformat(row["startTime"]):
        raise ToolError(f"wrong_time: this consultation is at {row['startTime']}. Nothing was done.")


async def _ask_book(routes: Routes, given: Json) -> str:
    lawyers.slot(date.fromisoformat(given["date"]), time.fromisoformat(given["time"]))
    lawyer = await routes("GET", address("/lawyers/{lawyerId}", given))
    same_name(given["lawyer_name"], lawyer["fullName"])
    note = f" The lawyer will read this note: «{given['notes']}»" if given.get("notes") else ""
    when = f"{given['date']} at {given['time'][:5]} Tehran time"
    return f"Ask the lawyer {lawyer['fullName']} for a 30-minute consultation on {when}.{note}"


async def _find(routes: Routes, path: str, wanted: str) -> Json:
    for row in (await routes("GET", path))["items"]:
        if row["id"] == wanted:
            return dict(row)
    raise ToolError("not_found: there is no such record in this person's account")


async def _ask_cancel(routes: Routes, given: Json) -> str:
    row = await _find(routes, "/consultations", given["consultation_id"])
    same_name(given["lawyer_name"], row["lawyerName"])
    _same_time(given, row)
    return f"Cancel the consultation with {row['lawyerName']} at {row['startTime']} (UTC). The lawyer is told."


async def _ask_confirm(routes: Routes, given: Json) -> str:
    row = await _find(routes, "/lawyers/me/consultations", given["consultation_id"])
    _same_time(given, row)
    return f"Confirm the consultation a client asked you for at {row['startTime']} (UTC). The client is told."


async def _ask_decline(routes: Routes, given: Json) -> str:
    row = await _find(routes, "/lawyers/me/consultations", given["consultation_id"])
    _same_time(given, row)
    return f"Decline the consultation a client asked you for at {row['startTime']} (UTC). The client is told."


async def _ask_stop(routes: Routes, given: Json) -> str:
    row = await _find(routes, address("/cases/{case_id}/shares", given), given["share_id"])
    same_name(given["lawyer_name"], row["lawyer_name"])
    return f"End the access of the lawyer {row['lawyer_name']} to your case. To give it back you share it again."


# what the person must be able to read on the card they say yes to; an id alone tells them nothing
NAME = {"lawyer_name": Annotated[str, Field(max_length=200, description="The lawyer's full name, as Separ lists it")]}
TIME = {"starts_at": Annotated[AwareDatetime, Field(description="When the consultation starts, as Separ lists it")]}

ACTIONS = (
    # cases and offers
    Action(
        "get_case",
        "GET /cases/{case_id}",
        "read",
        "Show one case: its state, the terms the person entered (pay, hours, leave), saved calculations and how many "
        "files it has. The contract's text and file names stay on the page.",
        "/cases/{case_id}",
        hide=("title",),
    ),
    Action(
        "get_next_steps",
        "GET /advice",
        "read",
        "Suggest what to do next: near deadlines, open risks in a contract, an unwritten message, an offer without "
        "terms. Worked out by rules from the person's 50 newest open cases. The four most pressing come first; total says "
        "how many there are, and more=true shows them all.",
        "/cases",
        query=("case_id", "more"),
        hide=("case_title",),
    ),
    Action(
        "dismiss_suggestion",
        "POST /advice/dismissed",
        "write",
        "Hide one suggested next step because it is not useful. Take the key from get_next_steps.",
        "/cases",
    ),
    Action(
        "create_case",
        "POST /cases",
        "write",
        "Open a case (پرونده) in Separ for an offer, a contract, a problem at work or a settlement. The title the person "
        "gives is enough: the company and the job need not be found anywhere. The person adds the contract file on the "
        "page. Only when the person asks for a case, not after a question alone; then tell them "
        "that it was opened and that they can delete it on its page.",
        "/cases/{id}",
        undo="delete_saved_item with kind case",
        keep=("id", "kind", "status", "employment_type"),
        omit=("reminder_id",),
    ),
    Action(
        "update_case",
        "PATCH /cases/{case_id}",
        "write",
        "Archive a case, or open an archived case again.",
        "/cases/{case_id}",
        undo="update_case with the other status",
        keep=("id", "kind", "status"),
    ),
    Action(
        "add_offer",
        "POST /offers",
        "write",
        "Add a job offer with its pay and terms, so that it can be compared, and a reminder when it has to be "
        "answered by a date. Pay is monthly and in toman; yearly_extra_toman is for a whole year.",
        "/cases/{id}?view=pay",
        undo="delete_saved_item with kind case",
        omit=("handover",),
    ),
    Action(
        "update_offer_terms",
        "PUT /cases/{case_id}/terms",
        "write",
        "Change the pay (in toman), hours, leave, benefits or other terms saved for an offer or contract. Send only "
        "what changes. Emptying a field is done on the page.",
        "/cases/{case_id}?view=pay",
        undo="update_offer_terms with the earlier values",
        present=("/cases/{case_id}", "terms"),
    ),
    Action(
        "get_offer_priorities",
        "GET /offers/weights",
        "read",
        "Show how much pay, benefits, hours, leave and notice matter to the person when offers are compared.",
        "/offers",
    ),
    Action(
        "set_offer_priorities",
        "PUT /offers/weights",
        "write",
        "Set how much pay, benefits, hours, leave and notice matter to the person when offers are ranked. Send only "
        "what changes.",
        "/offers",
        undo="set_offer_priorities with the earlier values",
        present=("/offers/weights", ""),
    ),
    # reviews
    Action(
        "review_contract_again",
        "POST /cases/{case_id}/reviews",
        "write",
        "Check the last uploaded contract again with today's rules. It uses one of the monthly reviews; read the "
        "result with review_contract after a minute.",
        "/cases/{case_id}",
    ),
    Action(
        "update_review_finding",
        "PATCH /reviews/{review_id}/flags/{flag_id}",
        "write",
        "Mark a risk the contract review found as resolved, as accepted by the person, or as open again.",
        undo="update_review_finding with the earlier status",
    ),
    Action(
        "list_negotiation_drafts",
        "GET /reviews/{review_id}/negotiation-drafts",
        "read",
        "List the saved messages to an employer about the findings of a contract review.",
    ),
    Action(
        "edit_negotiation_draft",
        "PUT /negotiation-drafts/{draft_id}",
        "write",
        "Change the text of a saved message about a contract review's findings. It is sent to nobody.",
        undo="edit_negotiation_draft with the earlier text",
    ),
    # negotiating pay
    Action(
        "get_negotiation_plan",
        "GET /cases/{case_id}/negotiation",
        "read",
        "Show the plan for asking for more pay: the target, the reasons, the message, and the pay people reported "
        "for the job. The least the person accepts stays on the page.",
        "/cases/{case_id}?view=negotiate",
        hide=("minimum_monthly_irr",),
    ),
    Action(
        "save_negotiation_plan",
        "PUT /cases/{case_id}/negotiation",
        "write",
        "Set the monthly pay the person wants to ask for, in toman, and the reasons for it. Send only what changes.",
        "/cases/{case_id}?view=negotiate",
        undo="save_negotiation_plan with the earlier values",
        omit=("minimum_monthly_irr",),
        present=("/cases/{case_id}/negotiation", "plan"),
    ),
    Action(
        "write_negotiation_message",
        "POST /cases/{case_id}/negotiation/message",
        "write",
        "Write a message asking for the pay in the plan, from a template or, with ai, worded by a model, which uses "
        "one monthly question. It replaces the message saved before and is sent to nobody. With ai_status preparing "
        "the message shown is the one without the model, and the new one follows on the page; with failed it can be "
        "asked for again.",
        "/cases/{case_id}?view=negotiate",
        undo="edit_negotiation_message with the earlier text",
    ),
    Action(
        "edit_negotiation_message",
        "PUT /cases/{case_id}/negotiation/message",
        "write",
        "Change the saved message that asks for more pay. It is sent to nobody.",
        "/cases/{case_id}?view=negotiate",
        undo="edit_negotiation_message with the earlier text",
    ),
    # letters
    Action(
        "list_letter_kinds",
        "GET /letters/templates",
        "read",
        "List the kinds of letter Separ can write, the article each rests on, and whether a lawyer signed the wording.",
        "/letters",
    ),
    Action(
        "list_letters",
        "GET /letters",
        "read",
        "List the letters the person saved, newest first.",
        "/letters",
        row="/letters/{id}",
        keep=("id", "kind", "case_id", "created_at", "updated_at"),
        query=("cursor",),
    ),
    Action(
        "get_letter",
        "GET /letters/{letter_id}",
        "read",
        "Read one saved letter, and whether the e-mail it went out with arrived.",
        "/letters/{letter_id}",
    ),
    Action(
        "edit_letter",
        "PUT /letters/{letter_id}",
        "write",
        "Change the text of a saved letter. It is sent to nobody.",
        "/letters/{letter_id}",
        undo="edit_letter with the earlier text",
    ),
    # calculations and questions
    Action(
        "show_pay_tables",
        "GET /rule-sets",
        "read",
        "Show the approved yearly tables of minimum wage, insurance and tax the calculators use.",
        "/rule-sets",
    ),
    Action(
        "save_calculation",
        "POST /calculations",
        "write",
        "Calculate net pay, severance, yearly bonus or a pay scenario and save it, by itself or in a case. The inputs "
        "are those of calculate_rights, with its amounts in toman.",
        "/calculators",
        undo="delete_saved_item with kind calculation",
    ),
    Action(
        "list_saved_calculations",
        "GET /calculations",
        "read",
        "List the pay, severance and bonus calculations the person saved.",
        "/calculators",
        query=("cursor",),
    ),
    Action(
        "list_questions",
        "GET /questions",
        "read",
        "List the person's labour-law questions with the answers and their sources.",
        "/questions",
        query=("cursor",),
    ),
    Action(
        "retry_question",
        "POST /questions/{question_id}/retry",
        "write",
        "Ask a labour-law question again that no model could answer. It uses one monthly question if it is answered.",
        "/questions",
    ),
    Action(
        "get_usage",
        "GET /usage",
        "read",
        "Show how many contract reviews and questions are used and left this month.",
        "/account",
    ),
    # dates
    Action(
        "list_reminders",
        "GET /reminders",
        "read",
        "List the person's dates and deadlines, such as the end of probation or the day an offer has to be answered.",
        "/reminders",
        query=("case_id",),
    ),
    Action(
        "suggest_dates",
        "GET /cases/{case_id}/date-suggestions",
        "read",
        "Suggest dates to remember from the saved terms of a contract: end of probation, renewal, notice, end.",
        "/cases/{case_id}?view=dates",
    ),
    Action(
        "add_reminder",
        "POST /reminders",
        "write",
        "Add a reminder for a deadline or date, with a note and how many days before the person is told.",
        "/reminders",
        undo="delete_saved_item with kind reminder",
    ),
    Action(
        "update_reminder",
        "PATCH /reminders/{reminder_id}",
        "write",
        "Mark a reminder as done, or open it again.",
        "/reminders",
        undo="update_reminder with the other status",
    ),
    # lawyers
    Action(
        "get_lawyer",
        "GET /lawyers/{lawyer_id}",
        "read",
        "Show one verified lawyer: about, city, price and who issued the licence.",
        "/lawyers/{lawyer_id}",
    ),
    Action(
        "list_consultations",
        "GET /consultations",
        "read",
        "List the consultations the person asked lawyers for, with their state.",
        "/consultations",
    ),
    Action(
        "book_consultation",
        "POST /consultations",
        "outward",
        "Ask a verified lawyer for a 30-minute consultation on a day and time in Tehran. The person approves it "
        "first; the lawyer then confirms. Sharing a case is separate: share_case_with_lawyer.",
        "/consultations",
        undo="cancel_consultation",
        omit=("shareCase", "caseId"),
        extra=NAME,
        asks=_ask_book,
        scope="separ.consultations:write",
    ),
    Action(
        "cancel_consultation",
        "POST /consultations/{consultation_id}/cancel",
        "outward",
        "Cancel a consultation with a lawyer. The person approves it first, and the lawyer is told.",
        "/consultations",
        extra=NAME | TIME,
        asks=_ask_cancel,
        scope="separ.consultations:write",
    ),
    Action(
        "list_case_shares",
        "GET /cases/{case_id}/shares",
        "read",
        "List the lawyers a case is or was shared with, and when they opened it.",
        "/cases/{case_id}?view=share",
    ),
    Action(
        "stop_sharing_case",
        "DELETE /shares/{share_id}",
        "outward",
        "End a lawyer's access to a case. The person approves it first.",
        "/cases/{case_id}?view=share",
        undo="share_case_with_lawyer",
        extra={"case_id": uuid.UUID} | NAME,
        asks=_ask_stop,
        scope="separ.shares:write",
    ),
    Action(
        "list_consultation_requests",
        "GET /lawyers/me/consultations",
        "read",
        "For a lawyer: list the consultations clients asked for. What a client wrote stays on the page.",
        "/desk",
        hide=("notes",),
    ),
    Action(
        "confirm_consultation",
        "POST /consultations/{consultation_id}/confirm",
        "outward",
        "For a lawyer: confirm a consultation a client asked for. The lawyer approves it first; the client is told.",
        "/desk",
        extra=TIME,
        asks=_ask_confirm,
        scope="separ.consultations:write",
    ),
    Action(
        "decline_consultation",
        "POST /consultations/{consultation_id}/decline",
        "outward",
        "For a lawyer: decline a consultation a client asked for. The lawyer approves it first; the client is told.",
        "/desk",
        extra=TIME,
        asks=_ask_decline,
        scope="separ.consultations:write",
    ),
)

NO_ROUTE = {
    "answer_offer": "an answer to an offer, by letter",
    "search_records": "the search of the whole workspace in Core",
}
# tools written by hand in mcp_server.py, and the routes whose work they do
BY_HAND = {
    "list_my_cases": ("read", ("GET /cases",)),
    "search_records": ("read", ()),
    "review_contract": ("read", ("GET /cases/{case_id}/review",)),
    "calculate_rights": (
        "read",
        tuple(f"POST /calculations/{kind}" for kind in ("net-pay", "severance", "eidi", "scenario")),
    ),
    "compare_offers": ("read", ("GET /offers/compare",)),
    "ask_labor_law": ("read", ("POST /questions",)),
    "find_lawyers": ("read", ("GET /lawyers",)),
    "create_negotiation_draft": ("write", ("POST /reviews/{review_id}/negotiation-drafts",)),
    "draft_letter": ("write", ("POST /letters",)),
    "answer_offer": ("critical", ()),
    "send_letter": ("outward", ("POST /letters/{letter_id}/send",)),
    "share_case_with_lawyer": ("outward", ("POST /cases/{case_id}/shares",)),
    "delete_saved_item": (
        "critical",
        (
            "DELETE /cases/{case_id}",
            "DELETE /cases/{case_id}/terms",
            "DELETE /cases/{case_id}/negotiation",
            "DELETE /negotiation-drafts/{draft_id}",
            "DELETE /letters/{letter_id}",
            "DELETE /calculations/{calculation_id}",
            "DELETE /questions/{question_id}",
            "DELETE /reminders/{reminder_id}",
            "DELETE /me/data",
        ),
    ),
    "open_separ_page": (
        "read",
        (
            "POST /cases/{case_id}/documents",
            "GET /cases/{case_id}/documents/{document_id}/url",
            "GET /cases/{case_id}/clauses",
            "GET /cases/{case_id}/changes",
            "GET /cases/{case_id}/terms/found",
            "GET /cases/{case_id}/report",
            "GET /letters/{letter_id}/docx",
            "GET /letters/{letter_id}/report",
            "GET /calculations/{calculation_id}/report",
            "GET /reminders/calendar",
            "GET /me/export",
            "GET /lawyers/me",
            "PUT /lawyers/me",
            "GET /shared-cases",
        ),
    ),
}
_CLIENT = "another person's confidential case: only the lawyer it was shared with opens it, on the page"
_STAFF = "staff review legal texts, tables and licences themselves; an agent must not stand in for a reviewer"
_PRIVATE_SEARCH = "private search terms and matching records are visible only to the signed-in person"
NO_TOOL = {
    "POST /cases/{case_id}/changes/highlights": "the owner chooses to send rule labels for one comparison",
    "POST /cases/options": _PRIVATE_SEARCH,
    "POST /questions/search": _PRIVATE_SEARCH,
    "POST /consultations/search": _PRIVATE_SEARCH,
    "POST /offers/search": _PRIVATE_SEARCH,
    "POST /letters/search": _PRIVATE_SEARCH,
    "POST /reminders/search": _PRIVATE_SEARCH,
    "POST /reminders/{reminder_id}/reschedule": "the person confirms the new deadline and notification date on the page",
    "GET /me": "who is signed in; Core tells the agent",
    "GET /neighbours": "addresses of other products for the pages' links; nothing a person does",
    "POST /offers/handover": "reads a one-time link from another product that the person opens on the page",
    "POST /shared-cases/{share_id}/declaration": "a lawyer's own professional statement",
    "GET /shared-cases/{share_id}": _CLIENT,
    "GET /shared-cases/{share_id}/documents/{document_id}": _CLIENT,
    "PUT /shared-cases/{share_id}/flags/{flag_id}/opinion": "a lawyer's own professional opinion",
    "DELETE /shared-cases/{share_id}/flags/{flag_id}/opinion": "a lawyer's own professional opinion",
} | {
    f"{method} {route.path}": _STAFF
    for route in console.router.routes
    if isinstance(route, APIRoute)
    for method in route.methods or ()
}


def table() -> str:
    """``docs/agent-actions.md``. A test compares it with the routes."""
    out = [
        "# What an agent can do in Separ",
        "",
        "Written by `python -m separ_api.mcp_actions`; do not edit it by hand. Every route under `/v1` is here, with "
        "its tool or the reason why it has none. `read` and `write` act at once, `outward` waits for the person's "
        "yes, `critical` returns the page where the person presses the button. A tool whose permission "
        "the manifest does not give to agents does nothing and names the page instead.",
        "",
        "For `send_letter`, see [reviewing the exact letter before email](sending-letters.md).",
        "",
        "| Action of the pages | Tool | Class |",
        "|---|---|---|",
    ]
    out += [f"| `{a.route}` | `{a.name}` | {a.kind} |" for a in ACTIONS]
    for name, (kind, routes) in BY_HAND.items():
        out += [f"| `{route}` | `{name}` | {kind} |" for route in routes or (NO_ROUTE[name],)]
    out += ["", "| Action without a tool | Reason |", "|---|---|"]
    out += [f"| `{route}` | {reason} |" for route, reason in NO_TOOL.items()]
    return "\n".join(out) + "\n"


def _body(route: APIRoute) -> type[BaseModel] | None:
    for parameter in signature(route.endpoint, eval_str=True).parameters.values():
        if isinstance(parameter.annotation, type) and issubclass(parameter.annotation, BaseModel):
            return parameter.annotation
    return None


def _inputs(action: Action, route: APIRoute) -> list[Parameter]:
    """The arguments of the tool, from the address and the model of its route."""
    named: dict[str, tuple[Any, Any]] = {}
    given = signature(route.endpoint, eval_str=True).parameters
    for name in [*route.param_convertors, *action.query]:
        kind: Any = given[name].annotation
        kind = get_args(kind)[0] if get_origin(kind) is Annotated else kind
        named[name] = (kind, given[name].default)
    named |= {name: (kind, Parameter.empty) for name, kind in action.extra.items()}
    model = _body(route)
    for name, info in (model.model_fields if model else {}).items():
        if name in action.omit or (info.alias or name) in action.omit:
            continue
        kind = Annotated[(info.annotation, *info.metadata)] if info.metadata else info.annotation
        sent, kind = typed(name, kind)
        sent = (info.alias or name) if sent == name else sent
        if action.present:
            named[sent] = (kind | None, None)
        else:
            default = Parameter.empty if info.is_required() else info.get_default(call_default_factory=True)
            named[sent] = (kind, default)
    return [Parameter(n, Parameter.KEYWORD_ONLY, annotation=k, default=d) for n, (k, d) in named.items()]


def _shown(action: Action, value: Any) -> Any:
    if isinstance(value, list):
        return [_shown(action, item) for item in value]
    if not isinstance(value, dict):
        return value
    # what a person typed as a title or a file name may name an employer
    return {k: _shown(action, v) for k, v in value.items() if k not in action.hide}


def shown_of(total: int, skip: int, shown: int) -> Json:
    """What every list says about itself, so that nothing is left out in silence."""
    left = max(0, total - skip - shown)
    said: Json = {"total": total, "shown": f"{shown} of {total}"}
    return said | ({"more": f"{left} more: call again with skip={skip + shown}"} if left and shown else {})


def _listed(action: Action) -> bool:
    """A list without a cursor: ``skip`` reads on."""
    return action.kind == "read" and action.name.startswith("list_") and "cursor" not in action.query


def _result(action: Action, found: Any, ids: Json, skip: int = 0) -> Json:
    if isinstance(found, dict) and "documents" in found:
        found = found | {"documents": len(found["documents"])}
    found = to_toman(_shown(action, found))
    if isinstance(found, dict) and isinstance(found.get("items"), list):
        rows = found["items"]
        if action.keep:
            rows = [{k: v for k, v in row.items() if k in action.keep} for row in rows]
        if action.row:
            rows = [row | {"page": web(action.row.format(**row))} for row in rows]
        shown = rows[skip : skip + SHOWN]
        found = found | {"items": shown}
        if _listed(action):
            found |= shown_of(len(rows), skip, len(shown))
        elif found.get("next_cursor"):
            found["more"] = "There are more: call again with cursor set to next_cursor"
    elif action.keep:
        found = {k: v for k, v in found.items() if k in action.keep}
    out = dict(found) if isinstance(found, dict) else {"value": found}
    if action.kind != "read":
        out = {"done": action.name} | out
    if action.page:
        out["page"] = web(action.page.format(**(ids | out)))
    if action.undo:
        out["undo"] = action.undo
    return out


async def approval(
    principal: Principal, *, tool: str, summary: str, facts: Json, arguments: Json, page: str, shown: bool = True
) -> Json | None:
    """``None`` when the agent may act now, because the person said yes to exactly this. Otherwise the answer to
    return. A person with their own token asks nobody."""
    if principal.agent is None:
        return None
    if not await mcp_share.own_workspace(principal):
        reason = "Others in this workspace could see the approval; the person does this on Separ"
        return {"status": "requires_human", "reason": reason, "page": web(page)}
    async with sessions()() as session:
        pending = await mcp_share.approved(
            session, principal, summary=summary, facts=facts, arguments=arguments, shown=shown, action=tool
        )
    if pending is None:
        return None
    return {
        "status": "pending_approval",
        "approval_id": pending,
        "next": "Nothing has happened yet. Call again with the same arguments once the person approved.",
    }


def register(server: MCPServer, app: Callable[[], FastAPI], errors: Callable[[], Any]) -> None:
    for action in ACTIONS:
        server.add_tool(
            _tool(action, app, errors),
            name=action.name,
            description=action.says,
            annotations=HINTS[action.kind],
            meta=private(action.kind),
        )


def _tool(action: Action, app: Callable[[], FastAPI], errors: Callable[[], Any]) -> Callable[..., Awaitable[Json]]:
    method, path = action.route.split(" ", 1)
    route = ROUTES[action.route]
    inputs, model = _inputs(action, route), _body(route)
    if _listed(action):
        inputs.append(Parameter("skip", Parameter.KEYWORD_ONLY, annotation=int, default=0))
    names = {p.name for p in inputs} | ({"limit"} if action.kind == "read" else set())

    async def run(ctx: Context, **given: Any) -> Json:
        async with errors():
            principal = await caller(ctx)
            request = ctx.request_context.request
            assert request is not None  # ``caller`` read the token from it
            if unknown := set(arguments(ctx)) - names:
                raise ToolError(
                    f"unknown_input: {', '.join(sorted(unknown))}. Nothing was done; the inputs are {sorted(names)}"
                )
            skip = max(0, given.pop("skip", 0)) if _listed(action) else 0
            sent: Json = to_jsonable_python(given)
            ids = {name: sent.pop(name) for name in [*route.param_convertors, *action.extra]}
            target = address(path, ids)
            here = _place(action.page or "/", ids)
            if action.scope and action.scope not in principal.scopes:
                raise ToolError(_missing(action.scope, here))
            routes = Routes(app(), action.name, here, request.headers)
            if action.name == "save_calculation":
                sent["inputs"] = calculator_inputs(sent["type"], sent["inputs"])
            in_toman, sent = sent, to_rials(sent)
            query = {name: value for name in action.query if (value := sent.pop(name)) is not None}
            if "cursor" in action.query:
                query["limit"] = SHOWN
            if action.present:
                where, key = action.present
                now = await routes("GET", address(where, ids))
                known = model.model_fields if model else {}
                kept = {k: v for k, v in ((now[key] if key else now) or {}).items() if k in known}
                sent = kept | {k: v for k, v in sent.items() if v is not None}
            if action.asks:
                said = await action.asks(routes, ids | sent)
                waiting = await approval(
                    principal,
                    tool=action.name,
                    summary=said,
                    facts=ids | sent,
                    arguments=arguments(ctx),
                    page=here,
                )
                if waiting:
                    return waiting
            found = await routes(method, target, query=query, body=sent if model else None)
            if _listed(action) and any(p.name == "offset" for p in route.dependant.query_params):
                while page := (await routes("GET", target, query=query | {"offset": len(found["items"])}))["items"]:
                    found["items"] += page
            hours = sent.get("weekly_hours")  # of an offer that is changed, from what was saved before
            return await entered(in_toman, hours=hours) | _result(action, found, ids, skip)

    context = Parameter("ctx", Parameter.POSITIONAL_OR_KEYWORD, annotation=Context)
    run.__signature__ = Signature([context, *inputs], return_annotation=Json)  # type: ignore[attr-defined]
    run.__annotations__ = {"ctx": Context, "return": Json} | {p.name: p.annotation for p in inputs}
    run.__name__ = action.name
    return run


if __name__ == "__main__":
    print(table(), end="")
