"""One refusal, one broken row or an outage holds up nobody else, and nothing is lost. Every call to Core goes through
the real client, so its refusals arrive as they do in production.
"""

import json
import logging

import pytest
from aiokafka.errors import KafkaTimeoutError, MessageSizeTooLargeError
from conftest import auth, new_case, reviewed_case
from sqlalchemy import select, text
from test_events import dsr, event, everything_about

from separ_api.consumer import handle
from separ_api.models import CaseDocument, OpenWork, OutboxEvent, ProcessedEvent, Reminder
from separ_api.open_work import receive, retry_next
from separ_api.relay import relay_once
from separ_api.services.common import notify
from separ_api.services.reference import today
from separ_api.services.reminders import remind_next


class Broken:
    """Kafka that fails for one record only."""

    def __init__(self, key, error):
        self.key, self.error, self.sent = key, error, []

    async def send_and_wait(self, topic, value, key, headers):
        if key.decode() == self.key and self.error:
            raise self.error
        self.sent.append((key.decode(), json.loads(value)["type"]))


async def due_now(maker):
    async with maker() as session, session.begin():
        await session.execute(text("UPDATE open_work SET next_try_at = now()"))
        await session.execute(text("UPDATE outbox_events SET retry_at = now() WHERE retry_at IS NOT NULL"))


async def open_rows(maker):
    async with maker() as session:
        return list(await session.scalars(select(OpenWork)))


async def test_an_event_that_never_fits_is_set_aside_and_the_rest_goes_on(client, maker):
    first, second = await new_case(client), await new_case(client, auth("usr_2"))
    kafka = Broken(first, MessageSizeTooLargeError())
    await relay_once(maker, kafka)
    assert [key for key, _ in kafka.sent] == [second]
    async with maker() as session:
        [row] = await session.scalars(select(OutboxEvent).where(OutboxEvent.published_at.is_(None)))
    assert row.key == first and row.refused_at and row.error == "MessageSizeTooLargeError"
    assert 'separ_outbox_events{state="refused"} 1' in (await client.get("/metrics")).text


async def test_an_event_that_fails_waits_with_the_later_ones_of_its_case_only(client, maker):
    mine, _ = await reviewed_case(client, maker)
    other = await new_case(client, auth("usr_2"))
    kafka = Broken(mine, KafkaTimeoutError())
    for _ in range(3):
        await relay_once(maker, kafka)
    assert kafka.sent == [(other, "separ.case.created")]
    kafka.error = None
    await due_now(maker)
    await relay_once(maker, kafka)
    assert kafka.sent[1:] == [(mine, "separ.case.created"), (mine, "separ.review.completed")]


@pytest.mark.parametrize("status", [403, 422, 503])
async def test_a_deletion_stays_open_with_an_alarm_and_others_go_on(client, maker, core, caplog, status):
    await reviewed_case(client, maker)
    neighbour = await new_case(client, auth("usr_2"))
    async with maker() as session:
        file_id = await session.scalar(select(CaseDocument.file_id))
    core.refuse[f"/files/{file_id}"] = status
    with caplog.at_level(logging.ERROR):
        await receive(maker, handle, dsr("delete"))
    assert "core.dsr.requested" in caplog.text
    await receive(maker, handle, event("core.user.deleted", {"user_id": "usr_2"}))
    assert await everything_about(maker, "usr_2") == {}
    assert (await client.get(f"/v1/cases/{neighbour}", headers=auth("usr_2"))).status_code == 404
    async with maker() as session, session.begin():
        await session.execute(text("UPDATE open_work SET created_at = now() - interval '10 minutes'"))
    page = (await client.get("/metrics")).text
    assert 'separ_open_work{kind="deletion",state="waiting"} 1' in page
    assert 'separ_open_work{kind="notice",state="waiting"} 0' in page
    assert int(page.split("\nsepar_oldest_waiting_seconds ")[1].split()[0]) >= 600
    for _ in range(2):
        await due_now(maker)
        caplog.clear()
        assert await retry_next(maker, handle) is True
        assert "still open" in caplog.text
        [row] = await open_rows(maker)
        assert row.refused_at is None and str(status) in row.error
    assert "cases" in await everything_about(maker, "usr_owner")
    core.refuse.clear()
    await due_now(maker)
    await retry_next(maker, handle)
    assert await everything_about(maker, "usr_owner") == {} and await open_rows(maker) == []
    assert len(core.calls("POST", "/dsr/dsr_1/result")) == 1


async def test_a_refused_answer_does_not_bring_the_persons_data_back(client, maker, core):
    await reviewed_case(client, maker)
    core.refuse["/dsr/"] = 404
    await receive(maker, handle, dsr("delete"))
    assert await everything_about(maker, "usr_owner") == {}
    [row] = await open_rows(maker)
    assert (row.kind, row.refused_at) == ("result", None)
    assert row.body["summary"]["deleted"]["cases"] == 1
    assert 'separ_open_work{kind="privacy",state="waiting"} 1' in (await client.get("/metrics")).text
    core.refuse.clear()
    await due_now(maker)
    await retry_next(maker, handle)
    assert core.calls("POST", "/dsr/dsr_1/result")[-1]["summary"]["deleted"]["cases"] == 1
    assert await open_rows(maker) == []


async def test_a_deletion_without_a_name_is_kept_too(maker, core):
    await receive(maker, handle, event("core.user.deleted", {}))
    [row] = await open_rows(maker)
    assert row.error == "KeyError" and row.refused_at is None
    async with maker() as session:
        assert await session.scalar(select(ProcessedEvent.event_id)) is None


async def test_a_notice_waits_for_core_and_a_refused_one_is_set_aside(client, maker, core):
    async def tell(user_id):
        async with maker() as session, session.begin():
            session.add(Reminder(user_id=user_id, kind="deadline", due_on=today(), remind_on=today()))
        assert await remind_next(maker)

    core.down = True
    await tell("usr_owner")
    core.down = False
    core.refuse["/notifications"] = 403
    await tell("usr_2")
    core.refuse.clear()
    await due_now(maker)
    while await retry_next(maker, handle):
        pass
    [sent] = [n for n in core.calls("POST", "/notifications") if n["user_ids"] == ["usr_owner"]]
    assert sent["kind"] == "deadline"
    [row] = await open_rows(maker)
    assert row.refused_at and "403" in row.error and row.body["user_id"] == "usr_2"
    assert 'separ_open_work{kind="notice",state="refused"} 1' in (await client.get("/metrics")).text
    await receive(maker, handle, event("core.user.deleted", {"user_id": "usr_2"}))
    assert await open_rows(maker) == []


async def test_the_age_counts_what_kafka_has_not_got_and_a_late_clean_up_is_a_deletion(client, maker):
    await new_case(client)
    async with maker() as session, session.begin():
        await session.execute(text("UPDATE outbox_events SET created_at = now() - interval '7 minutes'"))
        await session.execute(
            text("INSERT INTO core_cleanups (id, kind, ref, attempts) VALUES (gen_random_uuid(), 'file', 'f', 5)")
        )
    page = (await client.get("/metrics")).text
    assert int(page.split("\nsepar_oldest_waiting_seconds ")[1].split()[0]) >= 420
    assert 'separ_open_work{kind="deletion",state="waiting"} 1' in page


@pytest.mark.parametrize(
    "key", ["unlinked", "separ-deadline-broken", "separ-deadline-00000000-0000-0000-0000-000000000000:x"]
)
async def test_an_unlinked_deadline_does_not_fail_the_caller_or_send(client, maker, core, key):
    await notify("usr_owner", "deadline", fa="مهلت", en="Deadline", path="/", key=key)
    assert core.calls("POST", "/notifications") == []
    assert await open_rows(maker) == []


async def test_a_deadline_waiting_for_core_still_needs_the_same_open_schedule(client, maker, core):
    async with maker() as session, session.begin():
        reminder = Reminder(user_id="usr_owner", kind="deadline", due_on=today(), remind_on=today())
        session.add(reminder)
        await session.flush()
        reminder_id = reminder.id
    core.down = True
    assert await remind_next(maker)
    core.down = False
    [pending] = await open_rows(maker)
    assert pending.body["key"] == f"separ-deadline-{reminder_id}"
    async with maker() as session, session.begin():
        current = await session.get(Reminder, reminder_id)
        assert current is not None
        current.schedule_history = [{"due_on": str(today())}]
    await due_now(maker)
    assert await retry_next(maker, handle)
    assert await open_rows(maker) == []
    assert core.calls("POST", "/notifications") == []
    await notify("usr_2", "deadline", fa="مهلت", en="Deadline", path="/", key=f"separ-deadline-{reminder_id}:1")
    assert core.calls("POST", "/notifications") == []
    await notify("usr_owner", "deadline", fa="مهلت", en="Deadline", path="/", key=f"separ-deadline-{reminder_id}:1")
    [sent] = core.calls("POST", "/notifications")
    assert sent["user_ids"] == ["usr_owner"]
