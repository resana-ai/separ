"""Sends the outbox to Kafka, oldest first."""

import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Protocol

from aiokafka.errors import (
    KafkaConnectionError,
    MessageSizeTooLargeError,
    RecordListTooLargeError,
    RecordTooLargeError,
)
from sqlalchemy import ColumnElement, Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import aliased

from separ_api.models import OutboxEvent
from separ_api.open_work import reason
from separ_api.services.common import lock, now

log = logging.getLogger(__name__)


class Producer(Protocol):
    async def send_and_wait(self, topic: str, value: bytes, key: bytes, headers: list[tuple[str, bytes]]) -> object: ...


# this event will never fit, however often it is sent
TOO_LARGE = (MessageSizeTooLargeError, RecordListTooLargeError, RecordTooLargeError)


def due(*which: ColumnElement[bool]) -> Select[OutboxEvent]:
    """Oldest first. While an event waits for its next try, the later ones of the same record wait behind it."""
    before = aliased(OutboxEvent)
    behind = (
        select(before.seq)
        .where(before.key == OutboxEvent.key, before.published_at.is_(None), before.refused_at.is_(None))
        .where(before.retry_at > func.now(), before.seq < OutboxEvent.seq)
        .exists()
    )
    return (
        select(OutboxEvent)
        .where(OutboxEvent.published_at.is_(None), OutboxEvent.refused_at.is_(None), *which)
        .where(or_(OutboxEvent.retry_at.is_(None), OutboxEvent.retry_at <= func.now()), ~behind)
        .order_by(OutboxEvent.seq)
    )


def set_aside(row: OutboxEvent, exc: Exception) -> None:
    """Refused for good. The row stays, with the reason, and the rest goes on."""
    row.refused_at, row.error = datetime.now(UTC), reason(exc)
    log.error("event refused for good: seq=%s topic=%s %s", row.seq, row.topic, row.error)


def hold(row: OutboxEvent, exc: Exception) -> None:
    """Tried again later, for as long as it takes."""
    row.attempts = (row.attempts or 0) + 1
    row.retry_at = datetime.now(UTC) + timedelta(seconds=min(2 ** min(row.attempts, 9), 300))
    row.error = reason(exc)
    log.error("event held: seq=%s topic=%s tries=%s %s", row.seq, row.topic, row.attempts, row.error)


async def relay_once(maker: async_sessionmaker[AsyncSession], producer: Producer, batch: int = 100) -> int:
    """An event is marked sent only after Kafka has it; a crash in between sends it twice, never not at all.
    One relay works at a time, so a case's events cannot overtake each other.

    Kafka away: nothing is marked and it raises. One event that fails is held or set aside, and the others go on."""
    done = 0
    async with maker() as session, session.begin():
        await lock(session, "outbox-relay")
        for row in (await session.scalars(due().limit(batch))).all():
            done += 1
            try:
                await producer.send_and_wait(
                    row.topic,
                    value=json.dumps(row.event, ensure_ascii=False).encode(),
                    key=row.key.encode(),
                    headers=[("content-type", b"application/cloudevents+json")],
                )
            except (OSError, KafkaConnectionError):
                raise
            except TOO_LARGE as exc:
                set_aside(row, exc)
            except Exception as exc:
                hold(row, exc)
                break  # the next round leaves this one out
            else:
                row.published_at = now()
    return done
