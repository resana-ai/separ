"""Who is calling an MCP tool, and with which arguments.

A tool never takes the person's id or a "the human agreed" flag as an argument: both come from Core.
"""

from typing import Any

from fastapi import HTTPException
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError

# adjust these two imports to the product's package
from separ_api.core_auth import Principal, check_scope, verify
from separ_api.db import sessions
from separ_api.errors import Problem
from separ_api.services import rate


async def caller(ctx: Context, scope: str | None = None) -> Principal:
    """The same token and scope check as the REST route the tool mirrors. Without ``scope`` the route itself checks."""
    request = ctx.request_context.request
    header = request.headers.get("authorization", "") if request is not None else ""
    if request is None or not header.lower().startswith("bearer "):
        raise ToolError("unauthenticated: sign in with Resana first")
    try:
        principal = await verify(header[7:], request.headers.get("x-resana-org"))
        if scope:
            check_scope(principal, scope)
    except HTTPException as exc:
        raise ToolError(f"{'forbidden' if exc.status_code == 403 else 'unauthenticated'}: {exc.detail}") from exc
    if principal.kind == "service":
        raise ToolError("forbidden: a service cannot act as a person")
    async with sessions()() as session:
        try:
            await rate.person(session, principal.sub)
        except Problem as exc:
            raise ToolError(f"too_many_requests: {exc.title}") from exc
    return principal


def arguments(ctx: Context) -> dict[str, Any]:
    """The tool's arguments as they arrived, before any default: what a person approved in Core is compared with these."""
    return dict((ctx.request_context.params or {}).get("arguments") or {})
