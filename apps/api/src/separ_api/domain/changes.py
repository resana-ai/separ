"""Two versions of a contract, clause by clause and word by word. No model: a change is a change in the text."""

import re
from collections.abc import Sequence
from difflib import SequenceMatcher
from typing import Any

from separ_api.domain.text import normalize

type Line = tuple[str, str]  # its label and its text


def _words(before: str, after: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    old, new = re.findall(r"\S+", before), re.findall(r"\S+", after)
    left: list[dict[str, Any]] = []
    right: list[dict[str, Any]] = []
    matcher = SequenceMatcher(None, [normalize(w) for w in old], [normalize(w) for w in new], autojunk=False)
    for op, a, b, c, d in matcher.get_opcodes():
        if b > a:
            left.append({"text": " ".join(old[a:b]), "changed": op != "equal"})
        if d > c:
            right.append({"text": " ".join(new[c:d]), "changed": op != "equal"})
    return left, right


def _alike(before: str, after: str) -> float:
    return SequenceMatcher(None, normalize(before).split(), normalize(after).split(), autojunk=False).ratio()


def compare(before: Sequence[Line], after: Sequence[Line]) -> list[dict[str, Any]]:
    """Rows in the order of the new version. A line and its closest rewrite share a row; spelling variants,
    spacing and the digits' alphabet are not changes."""

    def row(kind: str, old: Line | None, new: Line | None) -> dict[str, Any]:
        if old and new and kind == "changed":
            left, right = _words(old[1], new[1])
        else:
            left = [{"text": old[1], "changed": False}] if old else []
            right = [{"text": new[1], "changed": False}] if new else []
        return {
            "kind": kind,
            "before": {"label": old[0], "parts": left} if old else None,
            "after": {"label": new[0], "parts": right} if new else None,
        }

    matcher = SequenceMatcher(None, [normalize(t) for _, t in before], [normalize(t) for _, t in after], autojunk=False)
    rows: list[dict[str, Any]] = []
    for op, a, b, c, d in matcher.get_opcodes():
        if op == "equal":
            rows += [row("same", old, new) for old, new in zip(before[a:b], after[c:d], strict=True)]
            continue
        left = list(before[a:b])
        for new in after[c:d]:
            scores = [_alike(old[1], new[1]) for old in left]
            best = max(range(len(left)), key=scores.__getitem__) if left else None
            if best is None or scores[best] < 0.4:
                rows.append(row("added", None, new))
                continue
            # what stood before the match has no counterpart, so the order of the old version stays
            rows += [row("removed", old, None) for old in left[:best]]
            rows.append(row("changed", left[best], new))
            left = left[best + 1 :]
        rows += [row("removed", old, None) for old in left]
    return rows
