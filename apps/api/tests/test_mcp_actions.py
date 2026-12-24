"""The tools that call Separ's own routes: complete, no wider than the person, and never a final step."""

from datetime import timedelta
from pathlib import Path

import pytest
import yaml
from conftest import PERSON_SCOPES, agent_auth, auth, booked, call_tool, new_case, reviewed_case, verified_lawyer
from mcp.server.mcpserver.exceptions import ToolError

from separ_api.mcp_actions import ACTIONS, BY_HAND, NO_TOOL, ROUTES, Routes, table
from separ_api.mcp_address import address
from separ_api.mcp_server import mcp_server
from separ_api.services.reference import today

SOON = str(today() + timedelta(days=9))
NAME = {"lawyer_name": "Test Lawyer"}
# values that would lead to another address
BAD = ("../", "x/../../other", "%2e%2e%2f", "a/b", "a?b", "a#b", ".", "..", "")
RUN = {"act": {"sub": "agent:jooya", "run": "run_1"}}
MANIFEST = yaml.safe_load((Path(__file__).parents[3] / "deploy/resana/product.yaml").read_text(encoding="utf-8"))
OFFER = {"title": "شرکت آبان", "terms": {"monthly_gross_toman": 90_000_000, "leave_days": 20, "weekly_hours": 40}}


def test_every_action_of_the_pages_has_a_tool_or_a_reason():
    tools = [action.route for action in ACTIONS] + [r for _, routes in BY_HAND.values() for r in routes]
    assert len(tools) == len(set(tools))
    assert not set(tools) & set(NO_TOOL)
    assert set(tools) | set(NO_TOOL) == set(ROUTES)


def test_the_table_in_the_docs_is_current():
    assert (Path(__file__).parents[3] / "docs/agent-actions.md").read_text(encoding="utf-8") == table()


async def test_a_tool_takes_what_its_route_takes(client):
    tools = {tool.name: tool.input_schema for tool in await mcp_server.list_tools()}
    assert set(tools) == {action.name for action in ACTIONS} | set(BY_HAND)
    assert set(tools["add_reminder"]["required"]) == {"topic", "due_on"}
    assert "answer_offer" in str(tools["add_reminder"]["properties"]["topic"])
    assert tools["update_offer_terms"]["required"] == ["case_id"]
    assert not {"shareCase", "caseId"} & set(tools["book_consultation"]["properties"])
    assert "minimum_monthly" not in str(tools["save_negotiation_plan"]["properties"])


async def test_an_agent_adds_an_offer_and_changes_one_thing(client):
    failed, made = await call_tool(client, "add_offer", OFFER, agent_auth())
    assert not failed and made["page"].endswith(f"/cases/{made['id']}?view=pay") and "undo" in made
    case_id = made["id"]
    changed = {"case_id": case_id, "leave_days": 26}
    failed, done = await call_tool(client, "update_offer_terms", changed, agent_auth())
    assert not failed and done["done"] == "update_offer_terms"
    failed, shown = await call_tool(client, "get_case", {"case_id": case_id}, agent_auth())
    assert not failed and "آبان" not in str(shown)
    assert [shown["terms"][k] for k in ("monthly_gross_toman", "leave_days", "weekly_hours")] == [90_000_000, 26, 40]


async def test_the_least_a_person_accepts_stays_on_the_page(client):
    case_id = (await call_tool(client, "add_offer", OFFER, agent_auth()))[1]["id"]
    plan = {"target_monthly_irr": 1_100_000_000, "minimum_monthly_irr": 1_000_000_000}
    path = f"/v1/cases/{case_id}/negotiation"
    assert (await client.put(path, json=plan, headers=auth())).status_code == 204
    changed = {"case_id": case_id, "target_monthly_toman": "۱۲۰ میلیون تومان"}
    failed, said = await call_tool(client, "save_negotiation_plan", changed, agent_auth())
    assert not failed, said
    failed, seen = await call_tool(client, "get_negotiation_plan", {"case_id": case_id}, agent_auth())
    assert not failed and "minimum_monthly" not in str(seen["plan"])
    kept = (await client.get(path, headers=auth())).json()["plan"]
    assert (kept["target_monthly_irr"], kept["minimum_monthly_irr"]) == (1_200_000_000, 1_000_000_000)


async def test_a_tool_has_the_rights_of_the_person_and_no_more(client):
    case_id = await new_case(client)
    failed, said = await call_tool(client, "get_case", {"case_id": case_id}, agent_auth("usr_outsider"))
    assert failed and "not_found" in said
    change = {"case_id": case_id, "status": "archived"}
    without = agent_auth(scope=PERSON_SCOPES.replace("separ.cases:write", ""))
    failed, said = await call_tool(client, "update_case", change, without)
    assert failed and "separ.cases:write" in said and "http://localhost:3330" in said
    failed, said = await call_tool(client, "update_case", change, {})
    assert failed and "unauthenticated" in said
    failed, said = await call_tool(client, "update_case", change | {"status": "gone"}, agent_auth())
    assert failed
    assert (await client.get(f"/v1/cases/{case_id}", headers=auth())).json()["status"] == "open"
    failed, _ = await call_tool(client, "update_case", change, agent_auth())
    assert not failed
    assert (await client.get(f"/v1/cases/{case_id}", headers=auth())).json()["status"] == "archived"


async def test_a_permission_an_agent_does_not_have_is_named_with_the_page(client, core):
    """Nothing is done, and nobody is asked to approve something that could not be done anyway."""
    case_id = await new_case(client)
    lawyer_id = await verified_lawyer(client)
    row = {"consultation_id": await booked(client, lawyer_id), "starts_at": "2030-01-06T10:00:00Z"}
    calls = {
        "create_case": ({"title": "تازه"}, "/cases"),
        "update_case": ({"case_id": case_id, "status": "archived"}, f"/cases/{case_id}"),
        "add_offer": (OFFER, "/cases"),
        "update_offer_terms": ({"case_id": case_id, "monthly_gross_toman": 10**8}, f"/cases/{case_id}?view=pay"),
        "set_offer_priorities": ({"leave": 5}, "/offers"),
        "dismiss_suggestion": ({"key": f"open_risks:{case_id}"}, "/cases"),
        "add_reminder": ({"topic": "renewal", "due_on": "2099-01-01"}, "/reminders"),
        "update_reminder": ({"reminder_id": case_id, "status": "done"}, "/reminders"),
        "list_consultations": ({}, "/consultations"),
        "book_consultation": ({"lawyerId": lawyer_id, "date": SOON, "time": "10:00"} | NAME, "/consultations"),
        "cancel_consultation": (row | NAME, "/consultations"),
        "list_consultation_requests": ({}, "/desk"),
        "confirm_consultation": (row, "/desk"),
        "decline_consultation": (row, "/desk"),
    }
    missing = {"separ.cases:write", "separ.consultations:write"}
    allowed = " ".join({scope["name"] for scope in MANIFEST["scopes"] if scope.get("agent")} - missing)
    before = (await client.get("/v1/consultations", headers=auth())).json()
    for name, (arguments, page) in calls.items():
        failed, said = await call_tool(client, name, arguments, agent_auth(scope=allowed))
        assert failed and "does not have the permission separ.c" in said, (name, said)
        assert said.endswith(f"http://localhost:3330{page}"), (name, said)
    assert core.calls("POST", "/approvals") == []
    assert (await client.get("/v1/consultations", headers=auth())).json() == before
    cases = (await client.get("/v1/cases", headers=auth())).json()["items"]
    assert [(case["id"], case["status"], case["has_terms"]) for case in cases] == [(case_id, "open", False)]


async def test_the_routes_stay_closed_to_an_agent_that_calls_them_itself(client):
    case_id = await new_case(client)
    for extra in ({}, {"separ.tool": "get_case"}, {"X-Separ-Tool": "get_case"}):
        answer = await client.get(f"/v1/cases/{case_id}", headers=agent_auth() | extra)
        assert answer.status_code == 403


async def test_wrong_input_says_what_to_correct(client):
    failed, said = await call_tool(client, "add_reminder", {"topic": "renewal", "due_on": "2020-01-01"}, agent_auth())
    assert failed and "date_in_the_past" in said
    failed, said = await call_tool(client, "book_consultation", {"lawyerId": "x"}, agent_auth())
    assert failed and "lawyerId" in said


@pytest.fixture
async def booking(client):
    return {"lawyerId": await verified_lawyer(client), "date": SOON, "time": "10:00", "notes": "دربارهٔ حقوق"} | NAME


def named(row):
    """What a tool needs to name a consultation in words the person can read."""
    return {"consultation_id": row["id"], "lawyer_name": row["lawyerName"], "starts_at": row["startTime"]}


async def consultations(client):
    return (await client.get("/v1/consultations", headers=auth())).json()["items"]


async def test_a_lawyer_is_asked_only_after_the_person_says_yes(client, core, booking):
    failed, waiting = await call_tool(client, "book_consultation", booking, agent_auth())
    assert not failed and waiting["status"] == "pending_approval"
    [sent] = core.calls("POST", "/approvals")
    assert all(part in sent["summary"] for part in ("Test Lawyer", f"{SOON} at 10:00", "دربارهٔ حقوق"))
    assert await consultations(client) == []
    core.approvals[waiting["approval_id"]] |= {"status": "approved", "decided_by": "usr_owner"}
    _, other = await call_tool(client, "book_consultation", booking | {"time": "11:00"}, agent_auth())
    assert other["status"] == "pending_approval"
    failed, done = await call_tool(client, "book_consultation", booking, agent_auth())
    assert not failed and done["done"] == "book_consultation"
    [row] = await consultations(client)
    # the same yes does not work twice, and cancelling waits for one of its own
    assert (await call_tool(client, "book_consultation", booking, agent_auth()))[1]["status"] == "pending_approval"
    _, cancel = await call_tool(client, "cancel_consultation", named(row), agent_auth())
    assert cancel["status"] == "pending_approval"
    assert (await consultations(client))[0]["status"] == "requested"


@pytest.fixture
async def shared(client, maker):
    """A case, a confirmed consultation, and the lawyer's access to the case."""
    case_id, _ = await reviewed_case(client, maker)
    lawyer_id = await verified_lawyer(client)
    await booked(client, lawyer_id)
    wanted = {"scope": "summary", "lawyer_id": lawyer_id}
    [row] = await consultations(client)
    made = await client.post(f"/v1/cases/{case_id}/shares", json=wanted, headers=auth())
    assert made.status_code == 201, made.text
    return {
        "book_consultation": {"lawyerId": lawyer_id, "date": SOON, "time": "10:00"} | NAME,
        "cancel_consultation": named(row),
        "stop_sharing_case": {"case_id": case_id, "share_id": made.json()["id"]} | NAME,
    }


async def state(client, shared):
    rows = [(row["id"], row["status"]) for row in await consultations(client)]
    path = f"/v1/cases/{shared['stop_sharing_case']['case_id']}/shares"
    return rows, (await client.get(path, headers=auth())).json()["items"]


@pytest.mark.parametrize("name", ["book_consultation", "cancel_consultation", "stop_sharing_case"])
async def test_a_no_changes_nothing_and_a_yes_counts_once(client, core, shared, name):
    before = await state(client, shared)
    _, waiting = await call_tool(client, name, shared[name], agent_auth())
    assert waiting["status"] == "pending_approval"
    assert await state(client, shared) == before
    core.approvals[waiting["approval_id"]] |= {"status": "rejected", "decided_by": "usr_owner"}
    failed, said = await call_tool(client, name, shared[name], agent_auth())
    assert failed and "rejected" in said
    assert await state(client, shared) == before

    _, waiting = await call_tool(client, name, shared[name], agent_auth())
    core.approvals[waiting["approval_id"]] |= {"status": "approved", "decided_by": "usr_owner"}
    failed, done = await call_tool(client, name, shared[name], agent_auth())
    assert not failed and done["done"] == name
    after = await state(client, shared)
    assert after != before
    await call_tool(client, name, shared[name], agent_auth())
    assert await state(client, shared) == after


@pytest.mark.parametrize("name", ["book_consultation", "cancel_consultation", "stop_sharing_case"])
async def test_one_yes_on_cores_card_is_enough(client, core, shared, name):
    before = await state(client, shared)
    agent = agent_auth(**RUN)
    core.card(name, shared[name] | {"notes": None})
    failed, done = await call_tool(client, name, shared[name], agent)
    assert not failed and done["done"] == name, done
    assert core.calls("POST", "/approvals") == []
    after = await state(client, shared)
    assert after != before
    await call_tool(client, name, shared[name], agent)
    assert await state(client, shared) == after


async def test_a_yes_counts_only_for_its_content_its_run_and_the_person(client, core, shared):
    before = await state(client, shared)
    wanted, agent = shared["book_consultation"], agent_auth(**RUN)
    core.card("book_consultation", wanted)
    for other in ({"time": "11:00"}, {"notes": "چیز دیگر"}):
        _, answer = await call_tool(client, "book_consultation", wanted | other, agent)
        assert answer["status"] == "pending_approval"
    elsewhere = agent_auth(act={"sub": "agent:jooya", "run": "run_2"})
    assert (await call_tool(client, "book_consultation", wanted, elsewhere))[1]["status"] == "pending_approval"
    core.approvals.clear()
    core.card("book_consultation", wanted, decided_by="usr_employer")
    failed, said = await call_tool(client, "book_consultation", wanted, agent)
    assert failed and "rejected" in said
    assert await state(client, shared) == before


async def test_the_card_never_shows_a_wrong_name_time_or_day(client, core, shared):
    before = await state(client, shared)
    far = str(today() + timedelta(days=200))
    for name, wrong, said in (
        ("book_consultation", {"lawyer_name": "Another Lawyer"}, "wrong_name"),
        ("book_consultation", {"date": far}, "90 days"),
        ("cancel_consultation", {"lawyer_name": "Another Lawyer"}, "wrong_name"),
        ("cancel_consultation", {"starts_at": "2030-01-06T10:00:00Z"}, "wrong_time"),
        ("stop_sharing_case", {"lawyer_name": "Another Lawyer"}, "wrong_name"),
    ):
        core.card(name, shared[name] | wrong)
        failed, answer = await call_tool(client, name, shared[name] | wrong, agent_auth(**RUN))
        assert failed and said in answer, (name, answer)
    assert core.calls("POST", "/approvals") == []
    assert await state(client, shared) == before


async def test_only_the_person_sees_the_card(client, core, booking):
    tools = {tool.name: tool.meta for tool in await mcp_server.list_tools()}
    guarded = {name for name, kind in MANIFEST["tools"].items() if kind in ("outward", "critical")}
    assert {name for name, meta in tools.items() if meta} == guarded
    await call_tool(client, "book_consultation", booking, agent_auth())
    [sent] = core.calls("POST", "/approvals")
    assert sent["subject_only"] is True and sent["payload"] == booking


async def test_another_persons_things_stay_out_of_reach(client, core, shared):
    before = await state(client, shared)
    case_id = shared["stop_sharing_case"]["case_id"]
    calls = [
        ("cancel_consultation", shared["cancel_consultation"]),
        ("stop_sharing_case", shared["stop_sharing_case"]),
        ("list_case_shares", {"case_id": case_id}),
        ("get_case", {"case_id": case_id}),
        ("update_case", {"case_id": case_id, "status": "archived"}),
        ("update_offer_terms", {"case_id": case_id, "monthly_gross_toman": 10**8}),
        ("delete_saved_item", {"kind": "case", "item_id": case_id}),
    ]
    for name, arguments in calls:
        failed, said = await call_tool(client, name, arguments, agent_auth("usr_outsider"))
        assert failed and "not_found" in said, (name, said)
    assert core.calls("POST", "/approvals") == []
    assert await state(client, shared) == before
    assert (await client.get(f"/v1/cases/{case_id}", headers=auth())).json()["status"] == "open"


async def test_an_employers_workspace_never_sees_an_approval(client, core, booking):
    core.role = "member"
    _, answer = await call_tool(client, "book_consultation", booking, agent_auth())
    assert answer["status"] == "requires_human" and answer["page"].endswith("/consultations")
    assert core.calls("POST", "/approvals") == [] and await consultations(client) == []


async def test_a_lawyer_answers_a_client_by_asking(client, core):
    lawyer_id = await verified_lawyer(client)
    consultation_id = await booked(client, lawyer_id)
    failed, seen = await call_tool(client, "list_consultation_requests", {}, agent_auth("usr_lawyer"))
    assert not failed and [row["id"] for row in seen["items"]] == [consultation_id]
    assert "notes" not in seen["items"][0]
    asked = {"consultation_id": consultation_id, "starts_at": seen["items"][0]["startTime"]}
    failed, said = await call_tool(client, "decline_consultation", asked, agent_auth("usr_outsider"))
    assert failed and "not_found" in said


async def test_what_is_final_stays_with_the_person(client, core, maker):
    case_id, _ = await reviewed_case(client, maker)
    asked = {"kind": "case", "item_id": case_id}
    failed, answer = await call_tool(client, "delete_saved_item", asked, agent_auth())
    assert not failed and (answer["status"], answer["page"]) == (
        "requires_human",
        f"http://localhost:3330/cases/{case_id}",
    )
    assert (await client.get(f"/v1/cases/{case_id}", headers=auth())).status_code == 200
    failed, said = await call_tool(client, "delete_saved_item", asked, agent_auth("usr_outsider"))
    assert failed and "not_found" in said

    reply = {
        "case_id": case_id,
        "full_name": "سارا رضایی",
        "employer": "شرکت آبان",
        "written_on": "2026-12-23",
        "message": "پیشنهاد شما را با کمال میل می‌پذیرم.",
        "to": "hr@aban.test",
    }
    failed, answer = await call_tool(client, "answer_offer", reply, agent_auth())
    assert not failed and answer["status"] == "requires_human"
    assert answer["page"] == f"http://localhost:3330/letters/{answer['letter_id']}#to=hr%40aban.test"
    assert core.calls("POST", "/messages") == [] and core.calls("POST", "/approvals") == []


async def test_a_long_list_is_cut_and_goes_on(client):
    for _ in range(21):
        await client.post("/v1/questions", json={"text": "سنوات چیست؟"}, headers=auth())
    failed, first = await call_tool(client, "list_questions", {}, agent_auth())
    assert not failed and len(first["items"]) == 20
    _, rest = await call_tool(client, "list_questions", {"cursor": first["next_cursor"]}, agent_auth())
    assert len(rest["items"]) == 1 and "next_cursor" not in rest


async def test_no_id_leads_to_another_address(client, core, monkeypatch):
    """Refused before the person is asked, and no route is reached."""
    reached = []

    async def route(self, method, path, **_):
        reached.append((method, path))
        return {}

    monkeypatch.setattr(Routes, "__call__", route)
    with_path = [(a.name, name) for a in ACTIONS for name in ROUTES[a.route].param_convertors]
    with_path.append(("book_consultation", "lawyerId"))  # goes into the address that reads the lawyer's name
    tools = {tool.name: tool.input_schema["properties"] for tool in await mcp_server.list_tools()}
    assert len(with_path) > 10
    for tool, name in with_path:
        assert tools[tool][name]["format"] == "uuid", (tool, name)
        for bad in BAD:
            failed, said = await call_tool(client, tool, {name: bad}, agent_auth(**RUN))
            assert failed and name in said, (tool, name, bad, said)
    assert reached == []
    assert not [path for _, path, _ in core.sent if path.startswith(("/policies", "/approvals"))]


@pytest.mark.parametrize("bad", BAD)
def test_an_address_takes_only_ids(bad):
    assert address("/a/{one_id}/b", {"one_id": "case_1-x"}) == "/a/case_1-x/b"
    with pytest.raises(ToolError, match="one_id"):
        address("/a/{one_id}/b", {"one_id": bad})
