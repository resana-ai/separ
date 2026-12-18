"""An agent may reach another person, such as a lawyer or an employer, only after the person it works for approved exactly that.

One yes is enough, wherever it was given: on Core's card before the tool was called, or on the card Separ asks for.
Either way it counts once, only for the content the person saw, and only if the person decided it: an owner of the
workspace cannot answer for them, and a policy that lets an agent act alone is not a yes.
"""

import hashlib
import json
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from separ_api.core_auth import Principal
from separ_api.core_client import core_id, get_core_client
from separ_api.errors import Problem
from separ_api.models import ShareApproval
from separ_api.services.common import now

ACTION = "share_case_with_lawyer"


async def approved(
    session: AsyncSession,
    principal: Principal,
    *,
    summary: str,
    facts: dict[str, Any],
    arguments: dict[str, Any],
    shown: bool,
    action: str = ACTION,
) -> str | None:
    """``None`` when the person approved exactly this, which uses the approval up before anything is done.
    Otherwise the id of the approval they still have to answer.

    ``arguments`` are the tool's as they arrived and what Core compares. ``facts`` is all the person is told, and
    ``shown`` says whether the arguments alone tell it too; if not, a yes on Core's card is not enough."""
    assert principal.agent is not None
    core, org = get_core_client(), principal.org_id
    digest = hashlib.sha256(json.dumps(facts, sort_keys=True).encode()).hexdigest()
    decision, passed = await core.policy(
        agent=principal.agent,
        subject=principal.sub,
        action=action,
        org_id=org,
        run_id=principal.run_id,
        arguments=arguments,
    )
    if decision == "deny":
        raise Problem(403, "forbidden", "The autonomy policy does not allow this")
    if passed and await _counts(session, principal, passed, digest=digest, shown=shown):
        return None
    row = await session.scalar(
        select(ShareApproval)
        .where(
            ShareApproval.user_id == principal.sub,
            ShareApproval.agent == principal.agent,
            ShareApproval.payload_hash == digest,
            ShareApproval.used_at.is_(None),
        )
        .order_by(ShareApproval.created_at.desc())
        .limit(1)
    )
    await session.commit()  # no connection is held while Core answers
    if row is not None:
        approval = await core.call("GET", f"/approvals/{core_id('approval_id', row.approval_id)}", org_id=org)
        if approval["status"] == "pending":
            return row.approval_id
        used = await session.scalar(
            update(ShareApproval)
            .where(ShareApproval.approval_id == row.approval_id, ShareApproval.used_at.is_(None))
            .values(used_at=now())
            .returning(ShareApproval.approval_id)
        )
        await session.commit()
        if used is None:
            raise Problem(409, "conflict", "This approval was used a moment ago")
        if approval["status"] == "approved" and approval.get("decided_by") == principal.sub:
            return None
        if approval["status"] in ("approved", "rejected"):
            raise Problem(403, "rejected", "The person did not approve this themselves")
    approval_id = await core.request_approval(
        agent=principal.agent,
        subject=principal.sub,
        action=action,
        summary=summary,
        payload=arguments,
        org_id=org,
    )
    session.add(
        ShareApproval(
            approval_id=approval_id, user_id=principal.sub, agent=principal.agent, payload_hash=digest, used_at=None
        )
    )
    await session.commit()
    return approval_id


async def _counts(session: AsyncSession, principal: Principal, approval_id: str, *, digest: str, shown: bool) -> bool:
    """Whether the yes behind Core's one-time pass is this person's, for this content, and not used before."""
    row = await session.get(ShareApproval, approval_id)
    if row is not None:
        shown = row.payload_hash == digest and row.user_id == principal.sub
        used = await session.scalar(
            update(ShareApproval)
            .where(ShareApproval.approval_id == approval_id, ShareApproval.used_at.is_(None))
            .values(used_at=now())
            .returning(ShareApproval.approval_id)
        )
        if used is None:
            shown = False
    await session.commit()  # no connection is held while Core answers
    if not shown:
        return False
    approval = await get_core_client().call(
        "GET", f"/approvals/{core_id('approval_id', approval_id)}", org_id=principal.org_id
    )
    if approval["status"] != "approved" or approval.get("decided_by") != principal.sub:
        raise Problem(403, "rejected", "The person did not approve this themselves")
    return True


async def own_workspace(principal: Principal) -> bool:
    """Whether the person owns the workspace the agent works in. Its managers can read the approvals in it, and
    an employer must not learn that someone is talking to a labour lawyer."""
    if not principal.org_id:
        return False
    org = principal.org_id
    answer = await get_core_client().call(
        "POST",
        "/authz/check",
        org_id=org,
        retry=True,
        json={"user": principal.sub, "relation": "member", "object": f"org:{org}"},
    )
    return bool(answer.get("allowed")) and answer.get("role") == "owner"
