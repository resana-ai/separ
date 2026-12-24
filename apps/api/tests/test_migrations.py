"""The later versions on a database that is in use: nothing is lost on the way up or down, and what waited while the
version changed is still sent, once.
"""

import asyncio
import json

import pytest
from alembic import command
from conftest import URL, auth, new_case, reviewed_case
from sqlalchemy import text
from test_events import dsr

from separ_api import db, migrate
from separ_api.consumer import handle
from separ_api.models import Base
from separ_api.open_work import receive, retry_next
from separ_api.relay import relay_once

STEPS = ["0006_agent_calls", "0005_many_users"]
NEW = {"open_work", "agent_calls"}


class Kafka:
    def __init__(self):
        self.sent = []

    async def send_and_wait(self, topic, value, key, headers):
        self.sent.append(json.loads(value)["id"])


async def go(direction, revision):
    await db.engine().dispose()
    await asyncio.to_thread(direction, migrate.config(URL), revision)


async def content(maker):
    """Every row of every table that all these versions have."""
    async with maker() as session:
        return {
            name: list(await session.scalars(text(f"SELECT to_jsonb(t) FROM {name} t ORDER BY to_jsonb(t)::text")))
            for name in Base.metadata.tables
            if name not in NEW
        }


def common(rows, like):
    """The rows with only the columns the other version has too."""
    return {
        name: sorted(
            json.dumps({k: v for k, v in row.items() if not like[name] or k in like[name][0]}, sort_keys=True)
            for row in found
        )
        for name, found in rows.items()
    }


@pytest.fixture
async def back_to_head(maker):
    yield
    async with maker() as session, session.begin():
        if await session.scalar(text("SELECT to_regclass('open_work')")):
            await session.execute(text("TRUNCATE open_work, outbox_events"))
    await go(command.upgrade, "head")


async def test_a_database_in_use_goes_down_and_up_and_waiting_events_leave_once(client, maker, core, back_to_head):
    kafka = Kafka()
    await reviewed_case(client, maker)
    await relay_once(maker, kafka)
    already = list(kafka.sent)
    assert already
    gone = await new_case(client, auth("usr_2"))
    await new_case(client, auth("usr_3"))
    await client.delete(f"/v1/cases/{gone}", headers=auth("usr_2"))
    before = await content(maker)
    assert sum(map(len, before.values())) > 10
    for revision in STEPS:
        await go(command.downgrade, revision)
        now = await content(maker)
        assert common(now, before) == common(before, now)
    async with maker() as session, session.begin():  # written by the version before, during the change
        await session.execute(
            text("INSERT INTO outbox_events (topic, key, event) VALUES ('separ.case', 'old', '{\"id\": \"evt_old\"}')")
        )
    old = await content(maker)
    for revision in ("0006_agent_calls", "head"):
        await go(command.upgrade, revision)
        now = await content(maker)
        assert common(now, old) == common(old, now)
    waiting = [row["event"]["id"] for row in now["outbox_events"] if row["published_at"] is None]
    assert len(waiting) >= 3 and "evt_old" in waiting
    kafka.sent.clear()
    for _ in range(3):
        await relay_once(maker, kafka)
    assert sorted(kafka.sent) == sorted(waiting)
    assert not set(kafka.sent) & set(already)


async def test_going_down_stops_while_a_deletion_is_open(client, maker, core, back_to_head):
    await reviewed_case(client, maker)
    core.refuse["/dsr/"] = 503
    await receive(maker, handle, dsr("delete"))
    with pytest.raises(RuntimeError, match="open rows"):
        await go(command.downgrade, "0006_agent_calls")
    async with maker() as session, session.begin():
        assert await session.scalar(text("SELECT version_num FROM alembic_version")) == "0010_search_indexes"
        await session.execute(text("UPDATE open_work SET next_try_at = now()"))
    core.refuse.clear()
    await retry_next(maker, handle)
    async with maker() as session, session.begin():
        assert await session.scalar(text("SELECT count(*) FROM open_work")) == 0
    await go(command.downgrade, "0006_agent_calls")
