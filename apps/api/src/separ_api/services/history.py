"""Search private records in bounded batches, keeping only one page of matching summaries."""

import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy import Select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.domain.text import search_words
from separ_api.errors import Problem
from separ_api.services.common import Page


async def newest_matches[T](
    session: AsyncSession,
    owned: Select[T],
    at: Any,
    query: str | None,
    cursor: uuid.UUID | None,
    limit: int,
    describe: Callable[[T], tuple[str, dict[str, Any]]],
) -> Page:
    """The cursor must belong to the same person and collection as the results."""
    key = at.class_.id
    if cursor:
        anchor = await session.scalar(owned.with_only_columns(at).where(key == cursor))
        if anchor is None:
            raise Problem(422, "validation-error", "This page address is not valid")
        owned = owned.where(tuple_(at, key) < (anchor, cursor))
    wanted = search_words(query or "")
    statement = owned.order_by(at.desc(), key.desc())
    if not wanted:
        statement = statement.limit(limit + 1)
    rows = await session.stream_scalars(statement.execution_options(yield_per=64))
    matches: list[dict[str, Any]] = []
    try:
        async for row in rows:
            text, item = describe(row)
            if all(word in text for word in wanted):
                if len(matches) == limit:
                    return Page(matches, str(matches[-1]["id"]))
                matches.append(item)
    finally:
        await rows.close()
    return Page(matches, None)
