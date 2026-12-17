"""Offers in the order that suits one person, by weights the person sets. Plain arithmetic they can check."""

from collections.abc import Mapping, Sequence
from typing import Any

CRITERIA = ("take_home", "benefits", "hours", "leave", "notice")
# fewer is better: fewer hours a week, and fewer days of notice before one may leave
_FEWER = {"hours", "notice"}


def points(criterion: str, values: Sequence[float]) -> list[int]:
    """The best offer gets 100. Notice loses one point for each day over the shortest; the rest are in proportion."""
    if criterion == "notice":
        return [round(max(0.0, 100 - (v - min(values)))) for v in values]
    if criterion in _FEWER:
        return [round(100 * min(values) / v) for v in values]
    best = max(values)
    return [round(100 * v / best) if best else 100 for v in values]


def rank(offers: Mapping[str, Mapping[str, float | None]], weights: Mapping[str, int]) -> dict[str, Any]:
    """``offers`` maps an id to its value for each criterion. One that any offer does not state is left out for all,
    and named, so that a missing answer never counts against an offer."""
    ids = list(offers)
    parts: dict[str, dict[str, int]] = {i: {} for i in ids}
    skipped = []
    for criterion in CRITERIA:
        if not weights[criterion]:
            continue
        values = [offers[i][criterion] for i in ids]
        known = [v for v in values if v is not None]
        if len(known) < len(ids):
            skipped.append(criterion)
            continue
        for i, score in zip(ids, points(criterion, known), strict=True):
            parts[i][criterion] = score
    used = [c for c in CRITERIA if weights[c] and c not in skipped]
    total = sum(weights[c] for c in used)
    items: list[dict[str, Any]] = [
        {"id": i, "score": round(sum(weights[c] * parts[i][c] for c in used) / total) if total else None}
        | {"parts": parts[i]}
        for i in ids
    ]
    items.sort(key=lambda item: -(item["score"] or 0))
    return {"items": items, "skipped": skipped}
