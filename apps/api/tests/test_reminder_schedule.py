"""A changed deadline invalidates the previous approval, including a notice waiting for Core."""

from datetime import timedelta

from conftest import agent_auth, auth, new_case
from sqlalchemy import text
from test_letters_out import FIELDS
from test_offers import listed

from separ_api.consumer import handle
from separ_api.open_work import retry_next
from separ_api.services.reference import today
from separ_api.services.reminders import remind_next


async def test_filter_open_letter_and_move_only_the_approved_deadline(client, maker, core):
    case = await new_case(client)
    fields = FIELDS | {"job_title": "کارشناس", "started_on": "2025-01-01"}
    data = {"kind": "certificate", "fields": fields, "case_id": case}
    made = await client.post("/v1/letters", headers=auth(), json=data)
    assert made.status_code == 201
    body = {"topic": "notice", "case_id": case, "due_on": str(today()), "days_before": 0, "note": "private"}
    due = await client.post("/v1/reminders", json=body, headers=auth())
    path = f"/v1/reminders/{due.json()['id']}/reschedule"
    [row] = await listed(client, week=0)
    [letter] = row["letters"]
    assert letter["id"] == made.json()["id"]
    url = f"/v1/letters/{letter['id']}"
    assert (await client.get(url, headers=auth())).status_code == 200
    assert (await client.get(url, headers=auth("usr_other"))).status_code == 404
    assert await listed(client, week=1) == []
    core.refuse["/notifications"] = 503
    assert await remind_next(maker)
    core.refuse.clear()
    move = {"due_on": str(today() + timedelta(days=7)), "days_before": 7, "revision": 0}
    assert (await client.post(path, headers=auth(), json=move)).status_code == 422
    move["approve"] = True
    assert (await client.post(path, headers=auth("usr_other"), json=move)).status_code == 404
    assert (await client.post(path, headers=agent_auth(), json=move)).status_code == 403
    assert (await client.post(path, headers=auth(), json=move)).status_code == 204
    assert (await client.post(path, headers=auth(), json=move)).status_code == 409
    assert await listed(client, week=0) == []
    [changed] = await listed(client, week=1)
    assert changed["schedule_history"][0]["due_on"] == body["due_on"]
    assert changed["note"] == body["note"] and changed["due_on"] == move["due_on"]
    before = len(core.calls("POST", "/notifications"))
    async with maker() as db, db.begin():
        await db.execute(text("UPDATE open_work SET next_try_at=now()"))
    assert await retry_next(maker, handle)
    assert len(core.calls("POST", "/notifications")) == before
    assert await remind_next(maker)
    assert not await remind_next(maker)
    sent = core.calls("POST", "/notifications")
    assert len(sent) == before + 1 and "private" not in str(sent[-1])
