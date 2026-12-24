import asyncio
from pathlib import Path

import pytest
import yaml
from conftest import OTHER_KEY, agent_auth, auth, booked, call_tool, reviewed_case, token, verified_lawyer
from sqlalchemy import select, update
from test_help import approve_provisions, says

from separ_api import mcp_once
from separ_api.mcp_server import mcp_server
from separ_api.models import AgentCall
from separ_api.services import questions

MANIFEST = yaml.safe_load((Path(__file__).parents[3] / "deploy/resana/product.yaml").read_text(encoding="utf-8"))


async def test_the_tools_are_the_manifests(client):
    tools = {tool.name: tool for tool in await mcp_server.list_tools()}
    assert set(tools) == set(MANIFEST["tools"])
    for name, tool in tools.items():
        assert tool.annotations.read_only_hint == (MANIFEST["tools"][name] == "read"), name


async def test_no_tool_takes_an_identity(client):
    for tool in await mcp_server.list_tools():
        assert not {"user_id", "org_id", "approved", "ctx"} & set(tool.input_schema["properties"]), tool.name


async def test_tools_check_the_token_and_the_scope(client):
    for headers in ({}, {"Authorization": f"Bearer {token(key=OTHER_KEY)}"}, {"Authorization": "Bearer mock_x"}):
        failed, said = await call_tool(client, "list_my_cases", {}, headers)
        assert failed and "unauthenticated" in said
    failed, said = await call_tool(client, "list_my_cases", {}, agent_auth(scope="separ.lawyers:read"))
    assert failed and "forbidden" in said
    failed, said = await call_tool(client, "list_my_cases", {}, auth("separ-api", aud="separ", token_type="service"))
    assert failed and "forbidden" in said


async def test_reading_a_review_as_an_agent(client, maker):
    case_id, review = await reviewed_case(client, maker)
    failed, listed = await call_tool(client, "list_my_cases", {}, agent_auth())
    assert not failed
    assert listed["items"][0]["case_id"] == case_id and "قرارداد" not in listed["items"][0]["title"]
    failed, result = await call_tool(client, "review_contract", {"case_id": case_id}, agent_auth())
    assert not failed
    assert (result["status"], result["review_id"]) == ("completed", review["id"])
    assert "clause_quote" not in str(result) and "negotiation_text" not in result
    failed, said = await call_tool(client, "review_contract", {"case_id": case_id}, agent_auth("usr_outsider"))
    assert failed and "not_found" in said
    failed, other = await call_tool(client, "list_my_cases", {}, agent_auth("usr_outsider"))
    assert other == {"items": [], "total": 0}
    failed, draft = await call_tool(client, "create_negotiation_draft", {"review_id": review["id"]}, agent_auth())
    assert not failed and draft["draft_id"]
    failed, _ = await call_tool(
        client, "create_negotiation_draft", {"review_id": review["id"]}, agent_auth("usr_outsider")
    )
    assert failed


SEARCH_PAGE = {"client_id": "resana-core", "act": {"sub": "resana-core", "run": None, "agent": "resana.search"}}


async def test_the_workspace_search_shows_the_persons_words_to_the_person_only(client):
    ids = [
        (await client.post("/v1/cases", json={"title": title, "kind": "issue"}, headers=auth())).json()["id"]
        for title in ("اخراج از شركت‌هاي نمونه ۱۲", "قرارداد تازه")
    ]

    async def look(q, headers):
        failed, found = await call_tool(client, "search_records", {"q": q}, headers)
        assert not failed, found
        assert all(set(i) == {"id", "kind", "title", "note", "url"} for i in found["items"])
        return found

    page = agent_auth(**SEARCH_PAGE)
    for typed in ("شرکتهای نمونه", "شرکت‌های", "نمونه 12", "۱۲ اخراج"):
        found = await look(typed, page)
        assert [i["id"] for i in found["items"]] == [ids[0]] and found["total"] == 1, typed
        assert found["items"][0]["url"].endswith(f"/cases/{ids[0]}")
    # any other agent sees neutral titles and cannot find out by asking what the case is about
    assert (await look("اخراج", agent_auth()))["total"] == 0
    neutral = await look("پرونده", agent_auth())
    assert neutral["total"] == 2 and "اخراج" not in str(neutral)
    # nobody takes an empty answer for "there is none": the same words come with every answer to an agent
    missed, absent = await look("اخراج", agent_auth()), await look("بیمه", agent_auth())
    assert missed == absent and "cannot read the titles" in missed["titles"]
    assert "titles" not in await look("اخراج", page)
    assert (await look("پرونده", agent_auth("usr_outsider")))["total"] == 0
    assert await look("پرونده", agent_auth(scope="separ.lawyers:read")) == {"total": 0, "items": []}
    _, listed = await call_tool(client, "list_my_cases", {}, agent_auth())
    assert listed["total"] == 2 and "cannot read the titles" in listed["titles"] and "اخراج" not in str(listed)
    assert await look("؟!", page) == {"total": 0, "items": []}


async def test_workspace_combines_scoped_cases_and_verified_directory(client):
    lawyer = await verified_lawyer(client)
    case = await client.post("/v1/cases", json={"title": "Test Lawyer", "kind": "issue"}, headers=auth())

    async def find(scope, cursor="0", q="test lawyer"):
        failed, data = await call_tool(
            client, "search_records", {"q": q, "cursor": cursor, "limit": 1}, agent_auth(scope=scope, **SEARCH_PAGE)
        )
        assert not failed
        return data

    both = "separ.cases:read separ.lawyers:read"
    first = await find(both)
    assert first["total"] == 2 and first["items"][0]["id"] == case.json()["id"]
    last = await find(both, first["next_cursor"])
    assert last["total"] == 2 and last["items"][0]["id"] == lawyer and "next_cursor" not in last
    assert last["items"][0]["url"].endswith("/lawyers/" + lawyer)
    assert set(last["items"][0]) == {"id", "kind", "title", "note", "url"}
    assert (await find("separ.cases:read"))["total"] == 1
    public = await find("separ.lawyers:read")
    assert public["total"] == 1 and public["items"] == last["items"]
    assert (await find(both, q="؟؟"))["total"] == 0
    assert (await find("separ.letters:read"))["total"] == 0


async def test_agent_paging_does_not_read_case_titles(client, monkeypatch):
    from separ_api.services import cases

    for i in range(3):
        created = await client.post("/v1/cases", json={"title": f"Private {i}", "kind": "issue"}, headers=auth())
        assert created.is_success

    async def forbidden(*args):
        raise AssertionError("An ordinary assistant must never open the case title key")

    monkeypatch.setattr(cases, "cipher_for", forbidden)
    args = {"q": "پرونده", "limit": 2}
    _, first = await call_tool(client, "search_records", args, agent_auth())
    rest = {**args, "cursor": first["next_cursor"]}
    _, other = await call_tool(client, "search_records", rest, agent_auth("usr_other"))
    assert other["total"] == 0 and not other["items"]
    _, last = await call_tool(client, "search_records", rest, agent_auth())
    assert first["total"] == last["total"] == 3
    assert len(last["items"]) == 1 and not last.get("next_cursor")
    assert len({row["id"] for row in first["items"] + last["items"]}) == 3
    assert "Private" not in str(first) + str(last)


async def _finds_the_title(client, headers) -> bool:
    failed, found = await call_tool(client, "search_records", {"q": "اخراج"}, headers)
    assert not failed, found
    failed, neutral = await call_tool(client, "search_records", {"q": "پرونده"}, headers)
    assert not failed and "اخراج" not in str(neutral)
    return bool(found["total"])


async def test_the_name_of_the_search_page_counts_only_when_core_signed_it(client):
    await client.post("/v1/cases", json={"title": "اخراج از شرکت", "kind": "issue"}, headers=auth())
    assert await _finds_the_title(client, agent_auth(**SEARCH_PAGE))
    named = {"X-Resana-Agent": "resana.search", "X-Agent": "resana.search", "User-Agent": "resana.search"}
    assert not await _finds_the_title(client, agent_auth() | named)
    # an input that names the agent changes nothing either
    for extra in ("agent", "act", "own_words"):
        _, said = await call_tool(client, "search_records", {"q": "اخراج", extra: "resana.search"}, agent_auth())
        assert "اخراج از" not in str(said)
    # the name under another client, another actor or another kind of token is only a name
    page = SEARCH_PAGE["act"]
    for claims in (
        {"client_id": "app_other", "act": page},
        {"act": page},
        {"client_id": "resana-core", "act": {"sub": "resana.search"}},
        {"client_id": "resana-core", "act": page | {"sub": "app_other"}},
        SEARCH_PAGE | {"token_type": "access"},
    ):
        assert not await _finds_the_title(client, agent_auth(**claims)), claims
    forged = {"Authorization": f"Bearer {token(key=OTHER_KEY, aud='separ', token_type='exchanged', **SEARCH_PAGE)}"}
    failed, _ = await call_tool(client, "search_records", {"q": "اخراج"}, forged)
    assert failed


async def test_an_assistant_run_cannot_search_as_the_search_page(client):
    await client.post("/v1/cases", json={"title": "اخراج از شرکت", "kind": "issue"}, headers=auth())
    assert await _finds_the_title(client, agent_auth(**SEARCH_PAGE))  # the title is there to be found
    page = SEARCH_PAGE["act"]
    for act in (
        {"sub": "resana-core", "run": "run_1", "agent": "resana.talent_copilot"},
        {"sub": "resana-core", "run": None, "agent": "resana.talent_copilot"},  # core.search_workspace in a chat
        page | {"run": "run_1"},
        page | {"act": {"sub": "agt_app_other"}},  # an app that acts for the person
    ):
        assert not await _finds_the_title(client, agent_auth(client_id="resana-core", act=act)), act


async def test_calculator_errors_are_errors(client):
    severance = {"type": "severance", "inputs": {"base_salary_toman": 12000000, "days_worked": 365}}
    failed, result = await call_tool(client, "calculate_rights", severance, agent_auth())
    assert not failed and result["result"]["severance_amount_toman"] == 12000000
    failed, said = await call_tool(client, "calculate_rights", severance | {"inputs": {}}, agent_auth())
    assert failed and "invalid_calculator_input" in said
    no_table = {"type": "net_pay", "inputs": {"gross_salary_toman": 25000000}}
    failed, said = await call_tool(client, "calculate_rights", no_table, agent_auth())
    assert failed and "no_ruleset_for_date" in said


async def test_a_question_nothing_approved_answers(client):
    failed, result = await call_tool(client, "ask_labor_law", {"question": "سنوات چیست؟"}, agent_auth())
    assert not failed and (result["outcome"], result["claims"]) == ("refused", [])
    assert result["approved_texts"] == [] and "no approved source" in result["how_to_tell"]


async def test_concurrent_refusals_deduplicate_until_sources_change(client, maker, core):
    body = {"question": "سنوات چیست؟"}

    async def repeat():
        failed, answer = await call_tool(client, "ask_labor_law", body, agent_auth())
        assert not failed
        return answer

    answers = await asyncio.gather(*(repeat() for _ in range(3)))
    assert {a["outcome"] for a in answers} == {"refused"}
    assert len({a["question_id"] for a in answers}) == 1
    first = answers[0]["question_id"]
    assert len((await client.get("/v1/questions", headers=auth())).json()["items"]) == 1
    assert (await client.get("/v1/usage", headers=auth())).json()["questions_per_month"]["used"] == 0
    _, other = await call_tool(client, "ask_labor_law", body, agent_auth("usr_other"))
    assert other["question_id"] != first
    for n in range(6):
        await call_tool(client, "ask_labor_law", {"question": f"سؤال دیگر {n}"}, agent_auth())
    assert (await repeat())["question_id"] == first
    await approve_provisions(client, maker)
    core.ai = says(("هر سال یک ماه حقوق.", 1, []))
    answered = await repeat()
    assert answered["outcome"] == "answered"
    assert answered["question_id"] != first


async def test_an_answer_brings_the_text_its_figures_come_from(client, maker, core):
    await approve_provisions(client, maker)
    core.ai = says(("هر سال یک ماه حقوق.", 1, []))
    failed, result = await call_tool(client, "ask_labor_law", {"question": "سنوات چیست؟"}, agent_auth())
    assert not failed and result["outcome"] == "answered"
    [text] = result["approved_texts"]
    assert text["source"] == "ماده ۲۴ قانون کار" and "معادل یک ماه حقوق" in text["text"]
    assert "only from approved_texts" in result["how_to_tell"]


async def test_a_slow_answer_comes_with_the_next_call_and_counts_once(client, maker, core, monkeypatch):
    """Core ends a tool call after 30 seconds, and a free model may need longer."""
    await approve_provisions(client, maker)
    free, write = asyncio.Event(), questions.write_claims

    async def slowly(*given):
        await free.wait()
        return await write(*given)

    monkeypatch.setattr(questions, "write_claims", slowly)
    monkeypatch.setattr(questions, "_AGENT_WAITS", 0.05)
    core.ai = says(("هر سال یک ماه حقوق.", 1, []))
    asked = {"question": "سنوات چیست؟"}
    failed, first = await call_tool(client, "ask_labor_law", asked, agent_auth())
    assert not failed and first["outcome"] == "working" and "claims" not in first
    _, second = await call_tool(client, "ask_labor_law", asked, agent_auth())
    assert (second["outcome"], second["question_id"]) == ("working", first["question_id"])
    free.set()
    await asyncio.gather(*questions._working)
    _, done = await call_tool(client, "ask_labor_law", asked, agent_auth())
    assert (done["outcome"], done["question_id"]) == ("answered", first["question_id"])
    assert len((await client.get("/v1/questions", headers=auth())).json()["items"]) == 1
    assert (await client.get("/v1/usage", headers=auth())).json()["questions_per_month"]["used"] == 1
    # another person who asks the same has a question of their own
    _, other = await call_tool(client, "ask_labor_law", asked, agent_auth("usr_other"))
    assert other["question_id"] != first["question_id"]
    await asyncio.gather(*questions._working)


async def test_the_same_key_acts_once_and_brings_the_same_answer(client, maker, core, monkeypatch):
    """Core sends the key again when nobody knows how the first call ended."""
    key = {"Idempotency-Key": "run_1:call_1"}
    case = {"title": "پرونده", "kind": "offer", "employment_type": "employee"}
    _, first = await call_tool(client, "create_case", case, agent_auth() | key)
    _, again = await call_tool(client, "create_case", case, agent_auth() | key)
    assert again == first
    listed = (await client.get("/v1/cases", headers=auth())).json()["items"]
    assert len(listed) == 1
    failed, said = await call_tool(client, "create_case", case | {"title": "دیگری"}, agent_auth() | key)
    assert failed and "key_used" in said
    # the key belongs to the person, and the database alone does not open the answer
    _, other = await call_tool(client, "create_case", case, agent_auth("usr_other") | key)
    assert other != first
    async with maker() as session:
        kept = (await session.scalars(select(AgentCall))).all()
        assert len(kept) == 2 and all("/cases/" not in row.answer for row in kept)
        # its process died in the middle: nobody knows, so it is not done again
        await session.execute(update(AgentCall).values(answer=None))
        await session.commit()
    monkeypatch.setattr(mcp_once, "WAITS", 0)
    failed, said = await call_tool(client, "create_case", case, agent_auth() | key)
    assert failed and "result_unknown" in said
    assert len((await client.get("/v1/cases", headers=auth())).json()["items"]) == 1


async def test_a_key_that_only_waited_for_a_yes_acts_after_it(client, core, wanted):
    key = {"Idempotency-Key": "run_1:call_2"}
    _, first = await call_tool(client, "share_case_with_lawyer", wanted, agent_auth() | key)
    assert first["status"] == "pending_approval" and await shares(client, wanted) == []
    core.approvals[first["approval_id"]] |= {"status": "approved", "decided_by": "usr_owner"}
    for _ in range(2):
        _, done = await call_tool(client, "share_case_with_lawyer", wanted, agent_auth() | key)
        assert done["status"] == "completed"
    assert len(await shares(client, wanted)) == 1


async def test_finding_a_lawyer(client):
    lawyer_id = await verified_lawyer(client)
    failed, result = await call_tool(client, "find_lawyers", {"city": "تهران"}, agent_auth())
    assert not failed and [row["lawyer_id"] for row in result["items"]] == [lawyer_id]
    assert "usr_lawyer" not in str(result)


@pytest.fixture
async def wanted(client, maker):
    case_id, _ = await reviewed_case(client, maker)
    lawyer_id = await verified_lawyer(client)
    await booked(client, lawyer_id)
    return {"case_id": case_id, "lawyer_id": lawyer_id, "lawyer_name": "Test Lawyer", "scope": "summary"}


async def shares(client, wanted):
    return (await client.get(f"/v1/cases/{wanted['case_id']}/shares", headers=auth())).json()["items"]


async def ask(client, wanted, headers=None):
    return await call_tool(client, "share_case_with_lawyer", wanted, headers or agent_auth())


@pytest.mark.parametrize("policy", ["approval", "allow"])
async def test_an_agent_shares_only_what_the_person_approved(client, core, wanted, policy):
    """Even where the policy lets the agent act alone."""
    core.policy = policy
    failed, first = await ask(client, wanted)
    assert not failed and first["status"] == "pending_approval"
    assert (await ask(client, wanted))[1] == first
    assert await shares(client, wanted) == []
    [sent] = core.calls("POST", "/approvals")
    assert "Test Lawyer" in sent["summary"] and sent["payload"]["scope"] == "summary"

    core.approvals[first["approval_id"]] |= {"status": "approved", "decided_by": "usr_owner"}
    # the approval is for these arguments and no others
    _, wider = await ask(client, wanted | {"scope": "full"})
    assert wider["status"] == "pending_approval" and wider["approval_id"] != first["approval_id"]
    failed, done = await ask(client, wanted)
    assert not failed and done["status"] == "completed"
    assert [row["scope"] for row in await shares(client, wanted)] == ["summary"]
    # and it works once
    assert (await ask(client, wanted))[1]["status"] == "pending_approval"


async def test_one_yes_on_cores_card_shares_the_case_once(client, core, wanted):
    core.card("share_case_with_lawyer", wanted, run_id=None)
    failed, done = await ask(client, wanted)
    assert not failed and done["status"] == "completed"
    assert core.calls("POST", "/approvals") == []
    assert (await ask(client, wanted))[1]["status"] == "pending_approval"
    failed, said = await ask(client, wanted | {"lawyer_name": "Another Lawyer"})
    assert failed and "wrong_name" in said


async def test_nobody_can_approve_for_the_person(client, core, wanted):
    _, pending = await ask(client, wanted)
    for decision in (
        {"status": "approved", "decided_by": "usr_employer"},
        {"status": "rejected", "decided_by": "usr_owner"},
    ):
        core.approvals[pending["approval_id"]] |= decision
        failed, said = await ask(client, wanted)
        assert failed and "rejected" in said
        _, pending = await ask(client, wanted)
    assert await shares(client, wanted) == []


async def test_an_employers_workspace_never_hears_of_it(client, core, wanted):
    core.role = "member"
    _, result = await ask(client, wanted)
    assert result["status"] == "requires_human"
    assert core.calls("POST", "/approvals") == [] and core.calls("POST", "/policies/check") == []


async def test_no_share_when_the_policy_refuses_or_is_unknown(client, core, wanted):
    core.policy = "deny"
    failed, said = await ask(client, wanted)
    assert failed and "forbidden" in said
    core.down = True
    failed, said = await ask(client, wanted)
    assert failed and "core_unavailable" in said
    assert await shares(client, wanted) == []


async def test_a_person_with_their_own_token_needs_no_approval(client, core, wanted):
    failed, result = await ask(client, wanted, auth())
    assert not failed and result["status"] == "completed"
    assert core.calls("POST", "/approvals") == []


async def test_without_a_consultation_the_person_has_to_book(client, maker):
    case_id, _ = await reviewed_case(client, maker)
    lawyer_id = await verified_lawyer(client)
    _, result = await ask(client, {"case_id": case_id, "lawyer_id": lawyer_id, "lawyer_name": "x", "scope": "full"})
    assert result["status"] == "requires_human" and result["booking_url"] == "http://localhost:3330/lawyers"


async def test_where_an_mcp_client_signs_in(client):
    data = (await client.get("/.well-known/oauth-protected-resource/mcp")).json()
    assert data["resource"] == "http://localhost:9330/mcp/" and data["authorization_servers"] == ["http://core.test"]
