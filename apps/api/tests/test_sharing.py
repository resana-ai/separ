from datetime import timedelta

import pytest
from conftest import CONTRACT, auth, booked, new_case, reviewed_case, run_jobs, staff, upload, verified_lawyer
from sqlalchemy import select, update

from separ_api.models import CaseShare
from separ_api.services.common import now

LAWYER = auth("usr_lawyer")


@pytest.fixture
async def ready(client, maker):
    """A reviewed case and a lawyer with a confirmed consultation: ``(case_id, review, lawyer_id)``."""
    case_id, review = await reviewed_case(client, maker)
    lawyer_id = await verified_lawyer(client)
    await booked(client, lawyer_id)
    return case_id, review, lawyer_id


async def share(client, case_id, lawyer_id, headers=None, **body):
    wanted = {"lawyer_id": lawyer_id, "scope": "full"} | body
    return await client.post(f"/v1/cases/{case_id}/shares", json=wanted, headers=headers or auth())


async def declare(client, share_id, headers=LAWYER):
    path = f"/v1/shared-cases/{share_id}/declaration"
    return await client.post(path, json={"no_conflict_of_interest": True}, headers=headers)


async def test_no_share_without_a_confirmed_consultation(client, maker):
    case_id = await new_case(client)
    lawyer_id = await verified_lawyer(client)
    await booked(client, lawyer_id, confirm=False)
    response = await share(client, case_id, lawyer_id)
    assert (response.status_code, response.json()["code"]) == (409, "consultation_required")


async def test_only_the_named_lawyer_can_open_a_shared_case(client, maker, ready):
    case_id, review, lawyer_id = ready
    await verified_lawyer(client, "usr_lawyer2")
    assert (await share(client, case_id, lawyer_id, auth("usr_outsider"))).status_code == 404
    share_id = (await share(client, case_id, lawyer_id)).json()["id"]
    path = f"/v1/shared-cases/{share_id}"
    for stranger in ("usr_lawyer2", "usr_outsider", "usr_owner"):
        assert (await client.get(path, headers=auth(stranger))).status_code == 404
        assert (await declare(client, share_id, auth(stranger))).status_code == 404
    assert (await client.get("/v1/shared-cases", headers=auth("usr_lawyer2"))).json() == {"items": []}

    undeclared = await client.get(path, headers=LAWYER)
    assert (undeclared.status_code, undeclared.json()["code"]) == (428, "conflict_declaration_required")
    assert (await declare(client, share_id)).status_code == 204
    seen = (await client.get(path, headers=LAWYER)).json()
    assert seen["reviews"][0]["flags"][0]["clause_quote"] in CONTRACT
    assert "usr_owner" not in str(seen) and "negotiation_text" not in str(seen)
    # sharing opens that view and nothing else of the owner's
    for other in (f"/v1/cases/{case_id}", f"/v1/cases/{case_id}/review"):
        assert (await client.get(other, headers=LAWYER)).status_code == 404
    [row] = (await client.get(f"/v1/cases/{case_id}/shares", headers=auth())).json()["items"]
    assert (row["status"], [a["action"] for a in row["accesses"]]) == ("active", ["opened"])


async def test_what_each_scope_shows(client, maker, ready):
    case_id, review, lawyer_id = ready
    second = (await upload(client, case_id, "ماده ۱ دوره آزمایشی پنج ماه است.")).json()["id"]
    await run_jobs(maker)

    async def view(**body):
        share_id = (await share(client, case_id, lawyer_id, **body)).json()["id"]
        await declare(client, share_id)
        return share_id, (await client.get(f"/v1/shared-cases/{share_id}", headers=LAWYER)).json()

    share_id, summary = await view(scope="summary")
    assert summary["documents"] == [] and summary["title"] is None and "clause_quote" not in str(summary)
    hidden = await client.get(f"/v1/shared-cases/{share_id}/documents/{second}", headers=LAWYER)
    assert hidden.status_code == 404

    share_id, selected = await view(scope="selected", document_ids=[second])
    assert [d["id"] for d in selected["documents"]] == [second] and selected["title"] is None
    other = f"/v1/shared-cases/{share_id}/documents/{review['document_id']}"
    assert (await client.get(other, headers=LAWYER)).status_code == 404
    text = (await client.get(f"/v1/shared-cases/{share_id}/documents/{second}", headers=LAWYER)).json()
    assert text["clauses"][0]["text"].startswith("ماده ۱") and text["download_url"] is None

    share_id, full = await view(scope="full", allow_download=True)
    assert len(full["documents"]) == 2 and full["title"] == "قرارداد"
    file = (await client.get(f"/v1/shared-cases/{share_id}/documents/{second}", headers=LAWYER)).json()
    assert file["download_url"].startswith("http://files.test/")
    # each new share replaced the one before
    rows = (await client.get(f"/v1/cases/{case_id}/shares", headers=auth())).json()["items"]
    assert [r["status"] for r in rows] == ["active", "revoked", "revoked"]


async def test_bad_shares_are_refused(client, maker, ready):
    case_id, _, lawyer_id = ready
    other = await new_case(client, auth("usr_2"))
    foreign = (await upload(client, other, "متن", auth("usr_2"))).json()["id"]
    assert (await share(client, case_id, lawyer_id, scope="selected")).status_code == 422
    assert (await share(client, case_id, lawyer_id, scope="selected", document_ids=[foreign])).status_code == 404
    late = (now() + timedelta(days=60)).isoformat()
    assert (await share(client, case_id, lawyer_id, expires_at=late)).status_code == 422


async def _open(client, case_id, lawyer_id):
    share_id = (await share(client, case_id, lawyer_id)).json()["id"]
    await declare(client, share_id)
    path = f"/v1/shared-cases/{share_id}"
    assert (await client.get(path, headers=LAWYER)).status_code == 200
    return share_id, path


async def _closed(client, path):
    response = await client.get(path, headers=LAWYER)
    assert (response.status_code, response.json()["code"]) == (403, "share_inactive")
    assert (await client.get("/v1/shared-cases", headers=LAWYER)).json() == {"items": []}


async def test_revoking_ends_access_at_once(client, ready):
    share_id, path = await _open(client, ready[0], ready[2])
    assert (await client.delete(f"/v1/shares/{share_id}", headers=auth("usr_outsider"))).status_code == 404
    assert (await client.delete(f"/v1/shares/{share_id}", headers=auth())).status_code == 204
    await _closed(client, path)


async def test_expiry_ends_access(client, maker, ready):
    _, path = await _open(client, ready[0], ready[2])
    async with maker() as session, session.begin():
        await session.execute(update(CaseShare).values(expires_at=now()))
    await _closed(client, path)


async def test_suspending_the_lawyer_ends_access(client, ready):
    _, path = await _open(client, ready[0], ready[2])
    body = {"reason": "licence expired"}
    await client.post(f"/v1/console/lawyers/{ready[2]}/suspend", json=body, headers=staff("usr_staff1"))
    await _closed(client, path)


async def test_a_case_shared_while_booking_waits_for_the_lawyer(client, maker):
    case_id, _ = await reviewed_case(client, maker)
    lawyer_id = await verified_lawyer(client)
    foreign = await new_case(client, auth("usr_2"))
    refused = {"lawyerId": lawyer_id, "date": "2030-01-01", "time": "10:00", "shareCase": True, "caseId": foreign}
    assert (await client.post("/v1/consultations", json=refused, headers=auth())).status_code in (404, 422)
    consultation_id = await booked(client, lawyer_id, confirm=False, shareCase=True, caseId=case_id)
    assert (await client.get("/v1/shared-cases", headers=LAWYER)).json() == {"items": []}
    await client.post(f"/v1/consultations/{consultation_id}/confirm", headers=LAWYER)
    [row] = (await client.get("/v1/shared-cases", headers=LAWYER)).json()["items"]
    await declare(client, row["id"])
    await client.post(f"/v1/consultations/{consultation_id}/cancel", headers=auth())
    await _closed(client, f"/v1/shared-cases/{row['id']}")


async def test_a_share_in_a_workspace_is_a_grant_in_core(client, maker, core, ready):
    member = auth() | {"X-Resana-Org": "org_1"}
    share_id = (await share(client, ready[0], ready[2], member)).json()["id"]
    assert len(core.grants) == 1
    await client.delete(f"/v1/shares/{share_id}", headers=auth())
    await run_jobs(maker)
    assert core.grants == set()
    core.down = True
    assert (await share(client, ready[0], ready[2], member)).status_code == 503
    async with maker() as session:
        assert len((await session.scalars(select(CaseShare))).all()) == 1
