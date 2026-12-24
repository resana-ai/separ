import json
from datetime import timedelta

import pytest
from conftest import CONTRACT, auth, new_case, reviewed_case, run_jobs, upload
from sqlalchemy import select, text, update

from separ_api.models import CoreCleanup, OutboxEvent, Review
from separ_api.services.common import now

OUTSIDER = "usr_outsider"


async def test_create_and_upload(client, core):
    created = await client.post("/v1/cases", json={"title": "قرارداد برنامه‌نویس ارشد"}, headers=auth())
    assert created.status_code == 201
    case = created.json()
    assert case["status"] == "open"
    response = await upload(client, case["id"])
    assert response.status_code == 202
    assert response.json()["case_id"] == case["id"]
    assert response.json()["status"] == "uploaded"
    # nothing about the person or their employer goes with the file
    form = core.calls("POST", "/files/direct")[0]
    assert b"sample.txt" not in form and b"org_id" not in form


async def test_the_review_is_real(client, maker, core):
    case_id, review = await reviewed_case(client, maker)
    assert review["case_id"] == case_id
    assert review["summary"]["conflicts"] >= 1
    assert review["summary"]["high_risk"] >= 1
    assert len(review["flags"]) >= 2
    assert len(review["missing_items"]) >= 1
    assert len(review["negotiation_text"]) > 50
    assert "ماده ۱۱ قانون کار" in str(review["flags"])
    assert all(flag["clause_quote"] in CONTRACT for flag in review["flags"])
    sent = json.dumps(core.calls("POST", "/notifications"), ensure_ascii=False)
    assert "usr_owner" in sent and "قرارداد" not in sent


async def test_a_clean_contract_has_no_flags(client, maker):
    text_ = (
        "ماده ۱ موضوع قرارداد: برنامه‌نویسی. محل انجام کار: تهران.\nماده ۲ ساعت کار ۴۴ ساعت در هفته است.\n"
        "ماده ۳ حقوق ناخالص ماهانه ۵۰۰۰۰۰۰۰۰ ریال است.\nماده ۴ بیمه تأمین اجتماعی از روز اول برقرار است."
    )
    _, review = await reviewed_case(client, maker, text_)
    assert review["flags"] == [] and review["missing_items"] == []


async def test_text_is_encrypted_in_the_database(client, maker):
    await reviewed_case(client, maker)
    async with maker() as session:
        for table, column in (("cases", "title_enc"), ("clauses", "text_enc"), ("case_documents", "name_enc")):
            stored = "".join(await session.scalars(text(f"SELECT {column} FROM {table}")))
            assert stored and not any(word in stored for word in ("قرارداد", "سفته", "sample"))


async def test_another_persons_rows_look_missing(client, maker, core):
    case_id, review = await reviewed_case(client, maker)
    document_id, flag_id = review["document_id"], review["flags"][0]["id"]
    draft = (await client.post(f"/v1/reviews/{review['id']}/negotiation-drafts", json={}, headers=auth())).json()
    calculation = await client.post(
        "/v1/calculations",
        json={"type": "severance", "inputs": {"base_salary": 100, "days_worked": 365}},
        headers=auth(),
    )
    before = len(core.files)
    probes = [
        ("GET", f"/v1/cases/{case_id}", None),
        ("PATCH", f"/v1/cases/{case_id}", {"status": "archived"}),
        ("DELETE", f"/v1/cases/{case_id}", None),
        ("GET", f"/v1/cases/{case_id}/review", None),
        ("POST", f"/v1/cases/{case_id}/reviews", None),
        ("GET", f"/v1/cases/{case_id}/shares", None),
        ("GET", f"/v1/cases/{case_id}/documents/{document_id}/url", None),
        ("PATCH", f"/v1/reviews/{review['id']}/flags/{flag_id}", {"user_status": "resolved"}),
        ("POST", f"/v1/reviews/{review['id']}/negotiation-drafts", {}),
        ("GET", f"/v1/reviews/{review['id']}/negotiation-drafts", None),
        ("PUT", f"/v1/negotiation-drafts/{draft['id']}", {"text": "x"}),
        ("DELETE", f"/v1/negotiation-drafts/{draft['id']}", None),
        ("DELETE", f"/v1/calculations/{calculation.json()['id']}", None),
    ]
    for method, path, body in probes:
        response = await client.request(method, path, json=body, headers=auth(OUTSIDER))
        assert response.status_code == 404, (method, path, response.text)
    assert (await upload(client, case_id, headers=auth(OUTSIDER))).status_code == 404
    assert len(core.files) == before
    for path in ("/v1/cases", "/v1/calculations"):
        assert (await client.get(path, headers=auth(OUTSIDER))).json()["items"] == []
    # an outsider's own case does not open someone else's document or flag
    own = await new_case(client, auth(OUTSIDER))
    crossed = await client.get(f"/v1/cases/{own}/documents/{document_id}/url", headers=auth(OUTSIDER))
    assert crossed.status_code == 404
    assert (await client.get(f"/v1/cases/{case_id}", headers=auth())).status_code == 200


async def test_the_owner_gets_a_file_link(client, maker):
    case_id, review = await reviewed_case(client, maker)
    link = await client.get(f"/v1/cases/{case_id}/documents/{review['document_id']}/url", headers=auth())
    assert link.json()["url"].startswith("http://files.test/files/file_")


async def test_the_same_file_twice_is_one_document(client, maker, core):
    case_id = await new_case(client)
    first, second = await upload(client, case_id), await upload(client, case_id)
    assert first.json()["id"] == second.json()["id"]
    assert len(core.files) == 1
    third = await upload(client, case_id, "متن تازه")
    assert third.json()["version"] == 2


@pytest.mark.parametrize(
    ("content_type", "data", "status", "code"),
    [
        ("application/x-msdownload", b"MZ", 422, "unsupported_file"),
        ("text/plain", b"", 422, "document_unreadable"),
        ("application/pdf", b"x" * (15 * 1024 * 1024 + 1), 413, "file_too_large"),
    ],
)
async def test_unusable_files_are_refused(client, core, content_type, data, status, code):
    case_id = await new_case(client)
    files = {"file": ("f", data, content_type)}
    response = await client.post(f"/v1/cases/{case_id}/documents", files=files, headers=auth())
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert core.files == {}


async def test_an_infected_file_is_not_kept(client, maker, core):
    case_id = await new_case(client)
    core.scan = "infected"
    response = await upload(client, case_id)
    assert (response.status_code, response.json()["code"]) == (422, "file_infected")
    await run_jobs(maker)
    assert core.files == {}


async def test_an_unreadable_document_fails_and_costs_nothing(client, maker, core):
    case_id = await new_case(client)
    files = {"file": ("scan.pdf", b"%PDF-1.7", "application/pdf")}
    assert (await client.post(f"/v1/cases/{case_id}/documents", files=files, headers=auth())).status_code == 202
    core.parse = (200, {"status": "failed", "pages": [], "text": ""})
    await run_jobs(maker)
    review = (await client.get(f"/v1/cases/{case_id}/review", headers=auth())).json()
    assert (review["status"], review["error_code"], review["summary"]) == ("failed", "document-unreadable", None)
    usage = (await client.get("/v1/usage", headers=auth())).json()
    assert usage["reviews_per_month"] == {"used": 0, "limit": 2}


async def test_a_text_file_is_only_decoded_and_a_pdf_is_parsed(client, maker, core):
    await reviewed_case(client, maker)
    assert core.calls("POST", "/documents/parse") == []
    case_id = await new_case(client)
    files = {"file": ("contract.pdf", "قرارداد کار با سفته".encode(), "application/pdf")}
    await client.post(f"/v1/cases/{case_id}/documents", files=files, headers=auth())
    await run_jobs(maker)
    assert [body["kind"] for body in core.calls("POST", "/documents/parse")] == ["contract"]


async def test_a_text_file_waits_for_its_virus_scan(client, maker, core):
    case_id = await new_case(client)
    await upload(client, case_id)
    core.scan_status = "pending"
    await run_jobs(maker)
    path = f"/v1/cases/{case_id}/review"
    assert (await client.get(path, headers=auth())).json()["status"] == "queued"
    assert core.calls("GET", "/files/.*/text") == []


async def test_a_review_waits_for_core(client, maker, core):
    case_id = await new_case(client)
    await upload(client, case_id)
    core.parse = (409, {"code": "CORE_SCAN_PENDING", "detail": "wait"})
    await run_jobs(maker)
    path = f"/v1/cases/{case_id}/review"
    assert (await client.get(path, headers=auth())).json()["status"] == "queued"
    core.parse = None
    async with maker() as session, session.begin():
        await session.execute(update(Review).values(next_attempt_at=now()))
    await run_jobs(maker)
    assert (await client.get(path, headers=auth())).json()["status"] == "completed"


async def test_a_review_is_given_up_in_the_end(client, maker, core):
    case_id = await new_case(client)
    await upload(client, case_id)
    core.down = True
    async with maker() as session, session.begin():
        await session.execute(update(Review).values(created_at=now() - timedelta(hours=7)))
    await run_jobs(maker)
    review = (await client.get(f"/v1/cases/{case_id}/review", headers=auth())).json()
    assert (review["status"], review["error_code"]) == ("failed", "core-unavailable")


async def test_upload_when_core_is_down_is_an_honest_503(client, core):
    case_id = await new_case(client)
    core.down = True
    response = await upload(client, case_id)
    assert (response.status_code, response.json()["code"]) == (503, "core_unavailable")
    core.down = False
    assert (await client.get(f"/v1/cases/{case_id}/review", headers=auth())).status_code == 404


async def test_the_free_plan_reviews_two_documents(client, maker):
    case_id, _ = await reviewed_case(client, maker)
    assert (await client.post(f"/v1/cases/{case_id}/reviews", headers=auth())).status_code == 202
    busy = await client.post(f"/v1/cases/{case_id}/reviews", headers=auth())
    assert (busy.status_code, busy.json()["code"]) == (409, "review_in_progress")
    refused = await upload(client, case_id, "سومین")
    assert refused.status_code == 402
    quota = refused.json()["quota"]
    assert (quota["key"], quota["limit"], quota["used"]) == ("separ:reviews_per_month", 2, 2)
    # deleting the case does not give the reviews back
    await client.delete(f"/v1/cases/{case_id}", headers=auth())
    assert (await upload(client, await new_case(client))).status_code == 402
    assert (await upload(client, await new_case(client, auth("usr_2")), headers=auth("usr_2"))).status_code == 202


async def test_a_workspace_plan_counts_only_for_its_members(client, core):
    member = auth() | {"X-Resana-Org": "org_1"}
    assert (await client.get("/v1/usage", headers=member)).json()["questions_per_month"]["limit"] == 50
    core.role = ""
    assert (await client.get("/v1/usage", headers=member)).json()["questions_per_month"]["limit"] == 10


async def test_flags_and_drafts(client, maker):
    case_id, review = await reviewed_case(client, maker)
    flag = next(f for f in review["flags"] if f["severity"] == "conflict")
    drafts = f"/v1/reviews/{review['id']}/negotiation-drafts"
    first = (await client.post(drafts, json={}, headers=auth())).json()
    assert flag["title"] in first["text"] and "سپر" not in first["text"]
    path = f"/v1/reviews/{review['id']}/flags/{flag['id']}"
    assert (await client.patch(path, json={"user_status": "resolved"}, headers=auth())).status_code == 200
    second = (await client.post(drafts, json={}, headers=auth())).json()
    assert flag["title"] not in second["text"]
    shown = (await client.get(f"/v1/cases/{case_id}/review", headers=auth())).json()
    assert flag["title"] not in shown["negotiation_text"]
    assert len((await client.get(drafts, headers=auth())).json()["items"]) == 2
    assert (await client.delete(f"/v1/negotiation-drafts/{first['id']}", headers=auth())).status_code == 204


async def test_deleting_a_case_removes_the_file_from_core(client, maker, core):
    case_id, _ = await reviewed_case(client, maker)
    core.down = True
    assert (await client.delete(f"/v1/cases/{case_id}", headers=auth())).status_code == 204
    await run_jobs(maker)
    assert len(core.files) == 1  # Core was away, so the deletion waits
    core.down = False
    async with maker() as session, session.begin():
        await session.execute(update(CoreCleanup).values(next_attempt_at=now()))
    await run_jobs(maker)
    assert core.files == {}
    assert (await client.get(f"/v1/cases/{case_id}", headers=auth())).status_code == 404
    async with maker() as session:
        events = [e.event for e in await session.scalars(select(OutboxEvent).order_by(OutboxEvent.seq))]
        assert (await session.scalars(text("SELECT count(*) FROM clauses"))).one() == 0
    assert [e["type"] for e in events] == ["separ.case.created", "separ.review.completed", "separ.case.deleted"]
    assert "قرارداد" not in json.dumps(events, ensure_ascii=False)
