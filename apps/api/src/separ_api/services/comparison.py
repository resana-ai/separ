"""Select an order for existing findings. No contract text or case identifiers leave Separ."""

import json
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.core_auth import Principal
from separ_api.core_client import CoreError, get_core_client
from separ_api.domain.rules import BY_ID
from separ_api.errors import Problem
from separ_api.services import cases, quota, reviews


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Repeated field")
    return result


def _parse(response: Any, options: dict[str, Any], count: int) -> list[str]:
    choice = response["choices"][0]
    calls = choice["message"]["tool_calls"]
    if choice.get("finish_reason") not in ("tool_calls", "stop") or not isinstance(calls, list) or len(calls) != 1:
        raise ValueError("Missing or incomplete selection")
    fn = calls[0]["function"]
    raw = fn["arguments"]
    if fn["name"] != "prioritize_findings" or not isinstance(raw, str) or len(raw) > 300:
        raise ValueError("Unsupported selection")
    data = json.loads(raw, object_pairs_hook=_object)
    if not isinstance(data, dict) or set(data) != {"priority"}:
        raise ValueError("Unknown fields")
    selected = data["priority"]
    if (
        not isinstance(selected, list)
        or len(selected) != count
        or not all(isinstance(key, str) and key in options for key in selected)
        or len(set(selected)) != count
    ):
        raise ValueError("Expected distinct references to the comparison")
    urgent = {
        key
        for key, item in options.items()
        if item["change"] == "added" and item["signal"] in {"conflict", "high_risk"}
    }
    if not set(selected[: min(len(urgent), count)]) <= urgent:
        raise ValueError("New concerns must come first")
    return selected


def _choices(change: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    public = {(r.title, r.citation): r for r in BY_ID.values()}
    options: dict[str, Any] = {}
    refs: dict[str, Any] = {}
    for group in ("new_findings", "resolved"):
        for index, finding in enumerate(change[group]):
            rule = public.get((finding["title"], finding["citation"]))
            if not rule or not finding.get("evidence"):
                continue
            key = f"f{len(refs) + 1}"
            # Construct model input from the product's rule catalogue, never from uploaded words.
            options[key] = {
                "change": "added" if group == "new_findings" else "removed",
                "signal": rule.severity,
                "label": rule.id,
            }
            refs[key] = {"group": group, "index": index}
    return options, refs


async def _select(options: dict[str, Any]) -> list[str]:
    count = min(2, len(options))
    schema = {
        "type": "object",
        "properties": {
            "priority": {
                "type": "array",
                "items": {"type": "string", "enum": list(options)},
                "minItems": count,
                "maxItems": count,
                "uniqueItems": True,
            }
        },
        "required": ["priority"],
        "additionalProperties": False,
    }
    request = {
        "route": "fast",
        "messages": [
            {
                "role": "system",
                "content": (
                    f"Select {count} distinct keys for a reviewer. Put added conflict and high_risk first. "
                    "Call prioritize_findings once with the ordered keys. No explanation or legal advice."
                ),
            },
            {"role": "user", "content": json.dumps(options, separators=(",", ":"))},
        ],
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "prioritize_findings",
                    "description": "Choose existing finding keys for review. No action is taken.",
                    "parameters": schema,
                },
            }
        ],
        # Some tool-capable providers do not support tool_choice. _parse still requires one call.
        "max_tokens": 2600,
        "timeout_seconds": 80,
    }
    try:
        response = await get_core_client().call("POST", "/ai/chat/completions", timeout=85, retry=False, json=request)
        return _parse(response, options, count)
    except CoreError as exc:
        raise Problem(503, "ai-unavailable", "No selection was returned. Nothing was counted.") from exc
    except (KeyError, IndexError, TypeError, ValueError, RecursionError) as exc:
        raise Problem(
            502, "selection-unverified", "The selection did not match the comparison. Nothing was counted."
        ) from exc


async def highlights(
    session: AsyncSession,
    principal: Principal,
    case_id: uuid.UUID,
    before: int,
    after: int,
    before_review_id: uuid.UUID,
    after_review_id: uuid.UUID,
) -> dict[str, Any]:
    async def current(*, lock: bool) -> tuple[dict[str, Any], dict[str, Any]]:
        case = await cases.owned_case(session, principal.sub, case_id, for_update=lock)
        result = await reviews.changes(session, case, before, after)
        if result["before_review_id"] != before_review_id or result["after_review_id"] != after_review_id:
            raise Problem(409, "comparison-changed", "Review the two versions again")
        return _choices(result)

    options, refs = await current(lock=False)
    if len(options) < 2:
        raise Problem(409, "comparison-small", "There are fewer than two findings to prioritize")
    await quota.prepare(session, principal)
    await quota.ensure(session, principal, quota.QUESTION)
    await session.commit()  # no database connection is held during inference
    selected = await _select(options)
    session.expire_all()
    if await current(lock=True) != (options, refs):
        raise Problem(409, "comparison-changed", "Review the two versions again")
    await quota.reserve(session, principal, quota.QUESTION, uuid.uuid4())
    await session.commit()
    return {"items": [refs[key] for key in selected]}
