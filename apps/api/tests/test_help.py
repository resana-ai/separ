"""Calculators, questions, lawyers and the staff console."""

import json
from datetime import UTC, datetime

import httpx
from conftest import FakeCore, auth, booked, run_jobs, staff, verified_lawyer
from sqlalchemy import text, update

from separ_api.models import Question
from separ_api.services.common import now
from separ_api.services.reference import import_provisions


async def publish_table(client, version=None):
    rows = (await client.post("/v1/console/rule-sets/import", headers=staff("usr_staff1"))).json()["items"]
    row = next(r for r in rows if version in (None, r["version"]))
    for reviewer in ("usr_staff1", "usr_staff2"):
        await client.post(f"/v1/console/rule-sets/{row['id']}/sign-off", headers=staff(reviewer))
    return row


async def test_net_pay_contract_exact_values(client):
    await publish_table(client)
    body = {"gross_salary": 250000000, "children_count": 1, "year": 1404}
    response = await client.post("/v1/calculations/net-pay", json=body)
    assert response.status_code == 200
    data = response.json()
    assert data["gross_salary"] == 250000000
    assert data["social_security_employee"] == 17500000
    assert data["taxable_salary"] == 232500000
    assert data["tax_amount"] == 14625000
    assert data["child_allowance"] == 7166184
    assert data["net_pay"] == 225041184
    assert len(data["breakdown"]) == 4
    assert data["ruleset"] == {"version": "1404.1", "source": "test table", "effective_from": "2025-03-21"}


async def test_severance_contract_exact_values(client):
    response = await client.post("/v1/calculations/severance", json={"base_salary": 120000000, "days_worked": 365})
    assert response.status_code == 200
    assert response.json()["severance_amount"] == 120000000
    assert response.json()["citation"] == "ماده ۲۴ قانون کار"


async def test_eidi_contract_exact_values(client):
    await publish_table(client)
    body = {"base_salary": 120000000, "days_worked": 365, "year": 1404}
    data = (await client.post("/v1/calculations/eidi", json=body)).json()
    assert data["annual_full_eidi"] == 214985520
    assert data["eidi_amount"] == 214985520
    assert "قانون نحوه پرداخت عیدی" in data["citation"]


async def test_no_figures_are_made_up_without_an_approved_table(client):
    body = {"gross_salary": 250000000}
    rows = (await client.post("/v1/console/rule-sets/import", headers=staff("usr_staff1"))).json()["items"]
    sign = f"/v1/console/rule-sets/{rows[0]['id']}/sign-off"
    for _ in range(2):  # one person twice is still one person
        assert (await client.post(sign, headers=staff("usr_staff1"))).json()["status"] == "draft"
    refused = await client.post("/v1/calculations/net-pay", json=body)
    assert (refused.status_code, refused.json()["code"]) == (422, "no_ruleset_for_date")
    assert (await client.get("/v1/rule-sets")).json() == {"items": []}
    assert (await client.post(sign, headers=staff("usr_staff2"))).json()["status"] == "published"
    assert (await client.post("/v1/calculations/net-pay", json=body)).status_code == 200
    assert (await client.post("/v1/calculations/net-pay", json=body | {"year": 1390})).status_code == 422
    await client.post(f"/v1/console/rule-sets/{rows[0]['id']}/withdraw", headers=staff("usr_staff1"))
    assert (await client.post("/v1/calculations/net-pay", json=body)).status_code == 422


async def test_a_table_not_yet_in_force_waits(client, core):
    core.packs = [FakeCore.pack(), FakeCore.pack("1499.1", year=1499, effective_from="2120-03-21")]
    await publish_table(client, "1404.1")
    await publish_table(client, "1499.1")
    data = (await client.post("/v1/calculations/net-pay", json={"gross_salary": 1000})).json()
    assert data["year"] == 1404


async def test_no_table_available_is_a_specific_notice_without_a_draft(client, core):
    core.packs = []
    response = await client.post("/v1/console/rule-sets/import", headers=staff("usr_staff1"))
    assert (response.status_code, response.json()["code"]) == (404, "no_published_pack")
    assert (await client.get("/v1/console/rule-sets", headers=staff("usr_staff1"))).json()["items"] == []


async def test_a_pack_that_lacks_figures_is_not_imported(client, core):
    core.packs = [FakeCore.pack(values={"minimum_monthly_wage_irr": 1})]
    response = await client.post("/v1/console/rule-sets/import", headers=staff("usr_staff1"))
    assert (response.status_code, response.json()["code"]) == (422, "incomplete_pack")
    core.packs = []
    assert (await client.post("/v1/console/rule-sets/import", headers=staff("usr_staff1"))).status_code == 404


async def test_invalid_bracket_does_not_leave_partial_drafts(client, core):
    valid = FakeCore.pack()
    values = valid["values"] | {"tax_bracket_2_up_to_irr": valid["values"]["tax_bracket_1_up_to_irr"]}
    core.packs = [valid, FakeCore.pack("1404.2", values=values, revision=2)]
    response = await client.post("/v1/console/rule-sets/import", headers=staff("usr_staff1"))
    assert (response.status_code, response.json()["code"]) == (422, "incomplete_pack")
    assert (await client.get("/v1/console/rule-sets", headers=staff("usr_staff1"))).json()["items"] == []
    assert (await client.get("/v1/rule-sets")).json() == {"items": []}


async def test_a_saved_calculation_is_computed_here_and_encrypted(client, maker):
    body = {"type": "severance", "inputs": {"base_salary": 120000000, "days_worked": 365}}
    saved = await client.post("/v1/calculations", json=body, headers=auth())
    assert saved.status_code == 201
    [row] = (await client.get("/v1/calculations", headers=auth())).json()["items"]
    assert row["result"]["severance_amount"] == 120000000
    bad = body | {"inputs": {"base_salary": 1, "days_worked": 1, "severance_amount": 9}}
    assert (await client.post("/v1/calculations", json=bad, headers=auth())).status_code == 422
    async with maker() as session:
        assert "120000000" not in (await session.scalars(text("SELECT data_enc FROM calculations"))).one()
    assert (await client.delete(f"/v1/calculations/{saved.json()['id']}", headers=auth())).status_code == 204


# ---- questions -----------------------------------------------------------------------------------


async def approve_provisions(client, maker):
    async with maker() as session:
        assert await import_provisions(session) == 8
        assert await import_provisions(session) == 0
    rows = (await client.get("/v1/console/provisions", headers=staff("usr_staff1"))).json()["items"]
    assert {r["status"] for r in rows} == {"draft"}
    for row in rows:
        for reviewer in ("usr_staff1", "usr_staff2"):
            await client.post(f"/v1/console/provisions/{row['id']}/sign-off", headers=staff(reviewer))


def says(*claims):
    """A model that answers with ``(text, how many of the listed provisions to cite, extra ids)``."""

    def reply(body):
        listing = json.loads(body["messages"][0]["content"].split("Provisions:\n", 1)[1])
        content = {
            "claims": [{"text": t, "provision_ids": [p["id"] for p in listing[:n]] + extra} for t, n, extra in claims]
        }
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(content)}}]})

    return reply


QUESTION = {"text": "حق سنوات چگونه محاسبه می‌شود؟"}


async def answered(client, maker):
    """Asks, lets the worker write, and reads the question as its page does."""
    asked = await client.post("/v1/questions", json=QUESTION, headers=auth())
    assert (asked.status_code, asked.json()["status"], asked.json()["answer"]) == (200, "queued", None)
    await run_jobs(maker)
    return (await client.get("/v1/questions", headers=auth())).json()["items"][0]


async def test_an_answer_cites_approved_provisions_only(client, maker, core):
    await approve_provisions(client, maker)
    core.ai = says(
        ("هر سال یک ماه.", 1, []), ("بی‌مدرک", 0, []), ("ساختگی", 1, ["00000000-0000-0000-0000-000000000000"])
    )
    data = await answered(client, maker)
    assert (data["status"], data["answer"]) == ("answered", "هر سال یک ماه.")
    assert data["sources_used"] == ["ماده ۲۴ قانون کار"]
    usage = (await client.get("/v1/usage", headers=auth())).json()
    assert usage["questions_per_month"] == {"used": 1, "limit": 10}
    [row] = (await client.get("/v1/questions", headers=auth())).json()["items"]
    assert row["text"] == QUESTION["text"]
    assert (await client.get("/v1/questions", headers=auth("usr_outsider"))).json() == {"items": []}
    path = f"/v1/questions/{row['id']}"
    assert (await client.delete(path, headers=auth("usr_outsider"))).status_code == 404
    assert (await client.delete(path, headers=auth())).status_code == 204


async def test_without_approved_provisions_there_is_no_answer(client, core):
    core.ai = says(("از خودم", 0, []))
    data = (await client.post("/v1/questions", json=QUESTION, headers=auth())).json()
    assert (data["status"], data["claims"]) == ("no_answer", [])
    assert core.calls("POST", "/ai/chat/completions") == []
    assert (await client.get("/v1/usage", headers=auth())).json()["questions_per_month"]["used"] == 0


async def test_no_model_is_said_plainly_and_costs_nothing(client, maker, core):
    await approve_provisions(client, maker)
    broken = httpx.Response(200, json={"choices": [{"message": {"content": "not json"}}]})
    for ai in (None, lambda _: broken):
        core.ai = ai
        assert (await answered(client, maker))["status"] == "queued"  # it is tried again before it is given up
        for _ in range(2):
            async with maker() as session, session.begin():
                await session.execute(update(Question).values(next_attempt_at=now()))
            await run_jobs(maker)
        [row, *_] = (await client.get("/v1/questions", headers=auth())).json()["items"]
        assert (row["status"], row["answer"], row["text"]) == ("failed", None, QUESTION["text"])
    assert (await client.get("/v1/usage", headers=auth())).json()["questions_per_month"]["used"] == 0
    # the question is kept, and can be asked again when a model is there
    core.ai = says(("پاسخ", 1, []))
    path = f"/v1/questions/{row['id']}/retry"
    assert (await client.post(path, headers=auth("usr_outsider"))).status_code == 404
    assert (await client.post(path, headers=auth())).json()["status"] == "queued"
    await run_jobs(maker)
    assert (await client.get("/v1/questions", headers=auth())).json()["items"][0]["status"] == "answered"
    assert (await client.post(path, headers=auth())).status_code == 409
    assert (await client.get("/v1/usage", headers=auth())).json()["questions_per_month"]["used"] == 1


async def test_a_waiting_question_can_be_stopped(client, maker, core):
    await approve_provisions(client, maker)
    core.ai = says(("پاسخ", 1, []))
    row = (await client.post("/v1/questions", json=QUESTION, headers=auth())).json()
    assert (await client.delete(f"/v1/questions/{row['id']}", headers=auth())).status_code == 204
    await run_jobs(maker)
    assert core.calls("POST", "/ai/chat/completions") == []
    assert (await client.get("/v1/usage", headers=auth())).json()["questions_per_month"]["used"] == 0


async def test_ten_questions_a_month(client, maker, core):
    await approve_provisions(client, maker)
    core.ai = says(("پاسخ", 1, []))
    codes = [(await client.post("/v1/questions", json=QUESTION, headers=auth())).status_code for _ in range(11)]
    assert codes == [200] * 10 + [402]


async def test_a_changed_provision_needs_both_sign_offs_again(client, maker):
    await approve_provisions(client, maker)
    row = (await client.get("/v1/console/provisions", headers=staff("usr_staff1"))).json()["items"][0]
    body = {k: row[k] for k in ("label", "title", "keywords", "text_kind", "source")} | {"content": "متن تازه‌ی ماده"}
    changed = await client.put(f"/v1/console/provisions/{row['id']}", json=body, headers=staff("usr_staff1"))
    assert changed.json()["status"] == "draft"
    sign = f"/v1/console/provisions/{row['id']}/sign-off"
    assert (await client.post(sign, headers=staff("usr_staff1"))).json()["status"] == "draft"
    assert (await client.post(sign, headers=staff("usr_staff2"))).json()["status"] == "published"


# ---- lawyers -------------------------------------------------------------------------------------


async def test_a_lawyer_is_listed_after_two_reviewers(client):
    body = {
        "full_name": "Test Lawyer",
        "license_number": "1",
        "license_authority": "Test Bar",
        "hourly_rate_irr": 10_000_000,
    }
    own = await client.put("/v1/lawyers/me", json=body | {"status": "verified"}, headers=auth("usr_lawyer"))
    assert own.status_code == 422
    lawyer = (await client.put("/v1/lawyers/me", json=body, headers=auth("usr_lawyer"))).json()
    assert (await client.get("/v1/lawyers")).json() == []
    assert (await client.get(f"/v1/lawyers/{lawyer['id']}")).status_code == 404
    sign = f"/v1/console/lawyers/{lawyer['id']}/sign-off"
    assert (await client.post(sign, headers=staff("usr_lawyer"))).status_code == 403
    assert (await client.post(sign, headers=staff("usr_staff1"))).json()["status"] == "pending"
    for reviewer, mine in (("usr_staff1", True), ("usr_staff2", False)):
        [waiting] = (await client.get("/v1/console/lawyers", headers=staff(reviewer))).json()["items"]
        assert (waiting["approvals"], waiting["approvals_needed"], waiting["approved_by_me"]) == (1, 2, mine)
    before_approval = datetime.now(UTC)
    assert (await client.post(sign, headers=staff("usr_staff2"))).json()["status"] == "verified"
    [public] = (await client.get("/v1/lawyers")).json()
    assert public["isVerified"] and "licenseNumber" not in public and "usr_lawyer" not in str(public)
    assert before_approval <= datetime.fromisoformat(public["verifiedAt"]) <= datetime.now(UTC)
    profile = (await client.get(f"/v1/lawyers/{lawyer['id']}")).json()
    assert profile["verifiedAt"] == public["verifiedAt"]
    # a new licence has to be checked again
    again = await client.put("/v1/lawyers/me", json=body | {"license_number": "2"}, headers=auth("usr_lawyer"))
    assert again.json()["status"] == "pending"
    assert (await client.get("/v1/lawyers")).json() == []


async def test_booking(client):
    lawyer_id = await verified_lawyer(client)
    first = await booked(client, lawyer_id, confirm=False)
    from datetime import timedelta

    from separ_api.services.reference import today

    same = {"lawyerId": lawyer_id, "date": str(today() + timedelta(days=2)), "time": "10:15"}
    assert (await client.post("/v1/consultations", json=same, headers=auth())).status_code == 409
    rival = await client.post("/v1/consultations", json=same | {"notes": "راز"}, headers=auth("usr_2"))
    assert rival.status_code == 201  # an unanswered request does not hold the lawyer's time
    assert rival.json()["priceIrr"] == 5_000_000
    assert rival.json()["payment"] == "unavailable"
    for who in ("usr_owner", "usr_2"):
        assert (await client.post(f"/v1/consultations/{first}/confirm", headers=auth(who))).status_code == 404
    seen = (await client.get("/v1/lawyers/me/consultations", headers=auth("usr_lawyer"))).json()["items"]
    assert [row["notes"] for row in seen] == ["راز", None] and "usr_2" not in str(seen)
    assert (await client.post(f"/v1/consultations/{first}/confirm", headers=auth("usr_lawyer"))).status_code == 200
    taken = await client.post(f"/v1/consultations/{rival.json()['id']}/confirm", headers=auth("usr_lawyer"))
    assert (taken.status_code, taken.json()["code"]) == (409, "slot_unavailable")
    past = same | {"date": "2020-01-01"}
    assert (await client.post("/v1/consultations", json=past, headers=auth())).status_code == 422
    assert (await client.post(f"/v1/consultations/{first}/cancel", headers=auth("usr_2"))).status_code == 404
    done = await client.post(f"/v1/consultations/{first}/cancel", headers=auth())
    assert done.json()["status"] == "cancelled"
