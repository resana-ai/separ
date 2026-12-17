"""Everything that happens outside a request: ``python -m separ_api.worker``.

Reviews contracts, answers questions, sends reminders, removes files and grants from Core, sends events and handles Core's. Several can run at once.
"""

import asyncio
import logging
import signal
from collections.abc import Awaitable, Callable
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from separ_api.consumer import TOPICS, handle
from separ_api.core_client import CoreError, core_id, get_core_client
from separ_api.db import engine, sessions
from separ_api.models import AgentCall, CoreCleanup, OpenWork, OutboxEvent, ProcessedEvent, RateWindow
from separ_api.open_work import receive, refused, retry_next
from separ_api.relay import relay_once
from separ_api.services.common import now
from separ_api.services.questions import answer_next
from separ_api.services.reminders import remind_next
from separ_api.services.reviews import process_next
from separ_api.settings import get_settings

log = logging.getLogger(__name__)
_IDLE = 1.0


async def clean_next(maker: async_sessionmaker[AsyncSession]) -> bool:
    """Remove one file or grant from Core. It stays queued until Core says it is gone. No connection is held while
    Core answers: the row is only set aside, and removing twice does no harm."""
    core = get_core_client()
    async with maker() as session, session.begin():
        row = await session.scalar(
            select(CoreCleanup)
            .where(CoreCleanup.next_attempt_at <= now())
            .order_by(CoreCleanup.next_attempt_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if row is None:
            return False
        row.attempts += 1
        row.next_attempt_at = now() + timedelta(seconds=min(60 * 2**row.attempts, 3600))
        row_id, kind, ref, attempts = row.id, row.kind, row.ref, row.attempts
    try:
        if kind == "file":
            await core.delete_file(ref)
        else:
            await core.call("DELETE", f"/grants/{core_id('grant_id', ref)}")
    except CoreError as exc:
        if exc.status != 404:
            # never given up: the file or grant is a person's. After some tries, or when Core refuses, it is an alarm
            level = logging.ERROR if attempts >= 5 or refused(exc) else logging.WARNING
            log.log(level, "Core cleanup of a %s failed (%s), attempt %s", kind, exc.status, attempts)
            return True
    async with maker() as session, session.begin():
        await session.execute(delete(CoreCleanup).where(CoreCleanup.id == row_id))
    return True


async def prune(maker: async_sessionmaker[AsyncSession]) -> None:
    """Rows nobody reads any more: sent events, the ids of handled ones, and old request counts."""
    month = now() - timedelta(days=30)
    async with maker() as session, session.begin():
        await session.execute(delete(OutboxEvent).where(OutboxEvent.published_at < month))
        await session.execute(delete(OutboxEvent).where(OutboxEvent.refused_at < now() - timedelta(days=90)))
        await session.execute(delete(OpenWork).where(OpenWork.refused_at < now() - timedelta(days=90)))
        await session.execute(delete(ProcessedEvent).where(ProcessedEvent.processed_at < month))
        await session.execute(delete(RateWindow).where(RateWindow.started_at < now() - timedelta(days=1)))
        await session.execute(delete(AgentCall).where(AgentCall.created_at < now() - timedelta(days=1)))


async def _forever(name: str, step: Callable[[], Awaitable[object]]) -> None:
    """Run ``step`` again at once while there is work, and slowly when there is none or it fails."""
    delay = _IDLE
    while True:
        try:
            busy = await step()
            delay = _IDLE
        except Exception:
            log.exception("%s failed, trying again in %.0f s", name, delay)
            busy, delay = False, min(delay * 2, 60)
        if not busy:
            await asyncio.sleep(delay)


async def _relay(maker: async_sessionmaker[AsyncSession], bootstrap: str) -> None:
    from aiokafka import AIOKafkaProducer

    async def run() -> None:
        producer = AIOKafkaProducer(bootstrap_servers=bootstrap, enable_idempotence=True, acks="all")
        try:
            await producer.start()
            while True:
                if not await relay_once(maker, producer):
                    await asyncio.sleep(_IDLE)
        finally:
            await producer.stop()

    await _forever("event relay", run)


async def _consume(maker: async_sessionmaker[AsyncSession], bootstrap: str) -> None:
    from aiokafka import AIOKafkaConsumer

    async def run() -> None:
        """An event that cannot be handled now is kept in ``open_work``, and the others go on. Only when our own
        database is away the offset stays, and the restart reads the event again."""
        consumer = AIOKafkaConsumer(
            *TOPICS,
            bootstrap_servers=bootstrap,
            group_id="separ-api",
            enable_auto_commit=False,
            auto_offset_reset="earliest",
        )
        try:
            await consumer.start()
            async for message in consumer:
                await receive(maker, handle, message.value)
                await consumer.commit()
        finally:
            await consumer.stop()

    await _forever("event consumer", run)


async def main() -> None:
    settings = get_settings()
    logging.basicConfig(level=settings.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    maker = sessions()

    async def hourly() -> None:
        await prune(maker)
        await asyncio.sleep(3600)

    jobs = [
        _forever("Core cleanup", lambda: clean_next(maker)),
        _forever("reminder", lambda: remind_next(maker)),
        _forever("open work", lambda: retry_next(maker, handle)),
        _forever("pruning", hourly),
    ]
    for _ in range(settings.WORKER_JOBS):
        jobs += [_forever("review", lambda: process_next(maker)), _forever("question", lambda: answer_next(maker))]
    if settings.KAFKA_BOOTSTRAP:
        jobs += [_relay(maker, settings.KAFKA_BOOTSTRAP), _consume(maker, settings.KAFKA_BOOTSTRAP)]
    else:
        log.warning("KAFKA_BOOTSTRAP is not set: events are kept in the outbox and none are received")
    tasks = [asyncio.create_task(job) for job in jobs]
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    log.info("worker started")
    await stop.wait()
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await get_core_client().aclose()
    await engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())
