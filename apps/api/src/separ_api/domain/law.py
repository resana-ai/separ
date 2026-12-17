"""Finding the provisions a question is about."""

from collections.abc import Iterable
from typing import Protocol

from separ_api.domain.text import normalize


class Searchable(Protocol):
    keywords: list[str]
    content: str


def rank_provisions[P: Searchable](query: str, provisions: Iterable[P], limit: int = 3) -> list[P]:
    """Best first. A provision counts only if the question uses one of its keywords: shared everyday words
    such as «برای» are not a reason to answer."""
    question = normalize(query)
    words = {word for word in question.split() if len(word) > 2}
    scored: list[tuple[int, P]] = []
    for provision in provisions:
        hits = sum(normalize(keyword) in question for keyword in provision.keywords)
        if hits:
            content = normalize(provision.content)
            scored.append((hits * 3 + sum(word in content for word in words), provision))
    return [provision for _, provision in sorted(scored, key=lambda item: item[0], reverse=True)[:limit]]
