"""The transactional outbox: an event is written with the change it reports, and ``relay`` sends it."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.events import make_event, topic_of
from separ_api.models import OutboxEvent

SOURCE = "separ/separ-api"


def publish(session: AsyncSession, type_: str, *, case_id: str, subject: str, data: dict[str, Any]) -> None:
    """Keyed by case, so one case's events stay in order."""
    event = make_event(type_, subject=subject, data=data, source=SOURCE)
    session.add(OutboxEvent(topic=topic_of(type_), key=case_id, event=event))
