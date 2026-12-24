"""Terms read from an uploaded offer, a letter as a file and by e-mail, and the event of a near deadline."""

import io
import json
import zipfile
from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qs
from xml.etree import ElementTree

import pytest
from conftest import agent_auth, auth, call_tool, new_case, reviewed_case
from sqlalchemy import select

from separ_api.domain.docx_file import docx
from separ_api.domain.terms_reader import read_terms
from separ_api.models import OutboxEvent
from separ_api.services.reference import today
from separ_api.services.reminders import remind_next

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
OFFER = (
    "ماده ۱ - حقوق ماهانه مبلغ ۲۵۰٬۰۰۰٬۰۰۰ ریال است.\n"
    "ماده ۲ - مدت قرارداد یک سال شمسی و مدت دوره آزمایشی ۱ (یک) ماه است.\n"
    "ماده ۳ - ساعات کار ۴۴ ساعت در هفته است.\n"
    "ماده ۴ - مرخصی سالانه ۲۶ روز است."
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("حقوق ماهانه مبلغ ۲۵۰٬۰۰۰٬۰۰۰ ریال است", {"monthly_gross_irr": 250_000_000}),
        ("حقوق ناخالص هر ماه ۲۵ میلیون تومان است", {"monthly_gross_irr": 250_000_000}),
        ("دستمزد ۲۵,۰۰۰,۰۰۰ تومان در ماه", {"monthly_gross_irr": 250_000_000}),
        ("حقوق پایه ماهانه ۱۰ میلیون تومان", {}),
        ("حقوق روزانه ۵ میلیون ریال", {}),
        ("هفته‌ای ۴۰ ساعت کار", {"weekly_hours": 40}),
        ("در صورت استعفا، کارمند یک ماه قبل اطلاع می‌دهد", {"notice_days": 30}),
        ("ساعات کار بر اساس نیاز کارفرما تعیین می‌شود", {}),
    ],
)
def test_terms_are_read_only_when_the_text_states_them(text, expected):
    assert {item["field"]: item["value"] for item in read_terms([("ماده ۱", text)])} == expected


def test_two_different_amounts_leave_the_field_to_the_person():
    clauses = [("۱", "حقوق ماهانه ۲۵ میلیون تومان"), ("۲", "حقوق ماهانه ۳۰ میلیون تومان")]
    assert read_terms(clauses) == []
    assert len(read_terms([clauses[0], clauses[0]])) == 1


async def test_an_uploaded_offer_suggests_its_terms_and_stores_none(client, maker):
    case_id, _ = await reviewed_case(client, maker, OFFER)
    path = f"/v1/cases/{case_id}/terms/found"
    items = {i["field"]: i for i in (await client.get(path, headers=auth())).json()["items"]}
    assert {k: i["value"] for k, i in items.items()} == {
        "monthly_gross_irr": 250_000_000,
        "contract_months": 12,
        "probation_months": 1,
        "weekly_hours": 44,
        "leave_days": 26,
    }
    assert "۲۵۰٬۰۰۰٬۰۰۰" in items["monthly_gross_irr"]["quote"]
    assert (await client.get(f"/v1/cases/{case_id}", headers=auth())).json()["terms"] is None
    assert (await client.get(path, headers=auth("usr_2"))).status_code == 404
    empty = await new_case(client)
    assert (await client.get(f"/v1/cases/{empty}/terms/found", headers=auth())).json() == {"items": []}


def words(data: bytes) -> list[str]:
    root = ElementTree.fromstring(zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml"))  # noqa: S314
    return ["\n".join(t.text or "" for t in p.iter(f"{W}t")) for p in root.iter(f"{W}p")]


def test_a_word_file_keeps_the_words_and_reads_from_the_right():
    data = docx("سلام <شرکت> & دوستان\n\nخط یک\nخط دو\x0b")
    assert words(data) == ["سلام <شرکت> & دوستان", "خط یک\nخط دو"]
    assert b"<w:bidi/>" in zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml")


FIELDS = {"full_name": "سارا احمدی", "employer": "شرکت آبان", "written_on": "2026-12-23"}
MESSAGE = "با توجه به سابقه‌ام درخواست دارم حقوق پیشنهادی بازنگری شود."
TO = {"to": "hr@aban.test", "reply_to": "sara@example.test", "subject": "دربارهٔ پیشنهاد کار"}


async def reply(client) -> str:
    fields = FIELDS | {"message": MESSAGE}
    made = await client.post("/v1/letters", json={"kind": "offer_reply", "fields": fields}, headers=auth())
    assert made.status_code == 201, made.text
    assert MESSAGE in made.json()["text"] and made.json()["basis"] is None
    return f"/v1/letters/{made.json()['id']}"


async def test_a_letter_goes_out_once_and_only_when_the_person_sends_it(client, core):
    path = await reply(client)
    reviewed = TO | {"review_id": (await client.get(path, headers=auth())).json()["review_id"]}
    word = await client.get(f"{path}/docx", headers=auth())
    assert MESSAGE in "\n".join(words(word.content))
    assert core.calls("POST", "/messages") == []
    assert (await client.post(f"{path}/send", json=reviewed, headers=auth("usr_2"))).status_code == 404
    for _ in range(2):
        assert (await client.post(f"{path}/send", json=reviewed, headers=auth())).status_code == 200
    [mail] = core.calls("POST", "/messages")
    assert (mail["to"], mail["subject"], mail["retain_recipient"]) == (TO["to"], TO["subject"], False)
    assert MESSAGE in mail["body"] and TO["reply_to"] in mail["body"]
    letter = (await client.get(path, headers=auth())).json()
    [sent] = letter["sent"]
    assert (sent["to"], sent["status"]) == (TO["to"], "delivered")
    assert sent["review_id"] == reviewed["review_id"] == letter["review_id"]
    assert (await client.post(f"{path}/send", json=reviewed | {"to": "nobody"}, headers=auth())).status_code == 422


async def test_review_cannot_send_different_text_or_another_letter(client, core):
    path = await reply(client)
    other = await reply(client)
    first = (await client.get(path, headers=auth())).json()
    reviewed = TO | {"review_id": first["review_id"]}
    assert (await client.post(f"{path}/send", json=TO, headers=auth())).status_code == 422
    assert (await client.post(f"{other}/send", json=reviewed, headers=auth())).status_code == 409
    changed_text = first["text"] + "\nAnother edit"
    assert (await client.put(path, json={"text": changed_text}, headers=auth())).status_code == 204
    stale = await client.post(f"{path}/send", json=reviewed, headers=auth())
    assert (stale.status_code, stale.json()["code"]) == (409, "letter_changed")
    assert core.calls("POST", "/messages") == []
    updated = (await client.get(path, headers=auth())).json()
    assert updated["review_id"] != first["review_id"] and not updated["sent"]
    reviewed["review_id"] = updated["review_id"]
    assert (await client.post(f"{path}/send", json=reviewed, headers=auth())).status_code == 200
    [mail] = core.calls("POST", "/messages")
    assert changed_text in mail["body"]


async def test_new_reply_address_requires_its_own_delivery_receipt(client, core):
    path = await reply(client)
    reviewed = TO | {"review_id": (await client.get(path, headers=auth())).json()["review_id"]}
    for reply_to in [TO["reply_to"], "different@example.test", "different@example.test"]:
        result = await client.post(f"{path}/send", json=reviewed | {"reply_to": reply_to}, headers=auth())
        assert result.status_code == 200
    first, second = core.calls("POST", "/messages")
    assert TO["reply_to"] in first["body"]
    assert "different@example.test" in second["body"]


async def test_without_the_right_to_send_nothing_is_called_sent(client, core):
    path = await reply(client)
    reviewed = TO | {"review_id": (await client.get(path, headers=auth())).json()["review_id"]}
    core.messages = 403
    answer = await client.post(f"{path}/send", json=reviewed, headers=auth())
    assert (answer.status_code, answer.json()["code"]) == (503, "email_off")
    assert (await client.get(path, headers=auth())).json()["sent"] == []


async def test_only_ten_letters_go_out_in_a_day(client, core):
    path = await reply(client)
    reviewed = TO | {"review_id": (await client.get(path, headers=auth())).json()["review_id"]}
    for n in range(10):
        answer = await client.post(f"{path}/send", json=reviewed | {"to": f"a{n}@aban.test"}, headers=auth())
        assert answer.status_code == 200, answer.text
    answer = await client.post(f"{path}/send", json=reviewed | {"to": "b@aban.test"}, headers=auth())
    assert (answer.status_code, answer.json()["code"]) == (429, "too_many_letters")


async def test_an_agent_sends_a_letter_only_after_the_person_approved_that_letter(client, core):
    fields = FIELDS | {"job_title": "کارشناس", "started_on": "2025-01-01"}
    made = await client.post("/v1/letters", json={"kind": "certificate", "fields": fields}, headers=auth())
    assert made.status_code == 201, made.text
    asked = TO | {"letter_id": made.json()["id"]}
    failed, answer = await call_tool(client, "send_letter", asked, agent_auth(org_id="org_1"))
    assert not failed and answer["status"] == "pending_approval"
    assert core.calls("POST", "/messages") == []
    core.approvals[answer["approval_id"]] |= {"status": "approved", "decided_by": "usr_owner"}
    failed, answer = await call_tool(client, "send_letter", asked, agent_auth(org_id="org_1"))
    assert not failed and answer["status"] == "completed"
    assert len(core.calls("POST", "/messages")) == 1


async def test_a_yes_on_cores_card_sends_a_letter_only_if_the_card_showed_its_text(client, core):
    fields = FIELDS | {"job_title": "کارشناس", "started_on": "2025-01-01"}
    made = (await client.post("/v1/letters", json={"kind": "certificate", "fields": fields}, headers=auth())).json()
    asked = TO | {"letter_id": made["id"]}
    core.card("send_letter", asked, run_id=None)
    _, answer = await call_tool(client, "send_letter", asked, agent_auth())
    assert answer["status"] == "pending_approval"  # the person has not seen the text yet
    [card] = core.calls("POST", "/approvals")
    assert made["text"] in card["summary"]
    failed, said = await call_tool(client, "send_letter", asked | {"text": "متن دیگر"}, agent_auth())
    assert failed and "wrong_text" in said
    assert core.calls("POST", "/messages") == []
    core.card("send_letter", asked | {"text": made["text"]}, run_id=None)
    failed, answer = await call_tool(client, "send_letter", asked | {"text": made["text"]}, agent_auth())
    assert not failed and answer["status"] == "completed"
    assert len(core.calls("POST", "/messages")) == 1


async def test_only_the_person_answers_an_offer(client, core):
    """An agent gets the filled-in page for a reply to an offer, and nothing is sent or asked for."""
    path = await reply(client)
    asked = TO | {"letter_id": path.rsplit("/", 1)[-1]}
    failed, answer = await call_tool(client, "send_letter", asked, agent_auth(org_id="org_1"))
    assert not failed and answer["status"] == "requires_human"
    page, filled = answer["page"].split("#")
    assert page.endswith(path.removeprefix("/v1")) and parse_qs(filled)["to"] == [TO["to"]]
    assert core.calls("POST", "/messages") == [] and core.calls("POST", "/approvals") == []


async def test_a_near_deadline_goes_out_with_ids_and_a_date_only(client, maker):
    case_id = await new_case(client, title="رازی", kind="offer")
    due = str(today() + timedelta(days=1))
    body = {"topic": "answer_offer", "due_on": due, "days_before": 2, "case_id": case_id, "note": "رازی"}
    made = await client.post("/v1/reminders", json=body, headers=auth())
    assert await remind_next(maker) is True
    async with maker() as session:
        [event] = await session.scalars(select(OutboxEvent.event).where(OutboxEvent.topic == "separ.deadline"))
    assert event["data"] == {
        "reminder_id": made.json()["id"],
        "user_id": "usr_owner",
        "case_id": case_id,
        "topic": "answer_offer",
        "due_on": due,
    }
    path = Path(__file__).parents[3] / "contracts/events/separ.deadline.approaching.json"
    schema = json.loads(path.read_text(encoding="utf-8"))["properties"]["data"]
    assert set(event["data"]) == set(schema["properties"])
