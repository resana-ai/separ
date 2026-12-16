"""
RFC 9457 Problem Details for Separ HTTP APIs.
Follows Handbook §6.1.
Content-Type: application/problem+json
"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from separ_api.core_client import CoreError

log = logging.getLogger(__name__)

PROBLEM_BASE = "https://separ.resana.ai/problems/"


class Problem(Exception):
    def __init__(
        self,
        status: int,
        slug: str,
        title: str,
        detail: str | None = None,
        instance: str | None = None,
        **extra: Any,
    ) -> None:
        super().__init__(title)
        self.status = status
        self.slug = slug
        self.title = title
        self.detail = detail
        self.instance = instance
        self.extra = extra


def _problem(
    status: int,
    slug: str,
    title: str,
    detail: str | None,
    instance: str,
    **extra: Any,
) -> JSONResponse:
    body: dict[str, Any] = {
        "type": PROBLEM_BASE + slug,
        "title": title,
        "status": status,
        "detail": detail,
        "instance": instance,
        "code": slug.replace("-", "_"),
    }
    body.update(extra)

    return JSONResponse(
        jsonable_encoder(body),
        status_code=status,
        media_type="application/problem+json",
    )


def install_problem_handlers(app: FastAPI) -> None:
    @app.exception_handler(Problem)
    async def problem_handler(request: Request, exc: Problem) -> JSONResponse:
        instance = exc.instance or request.url.path
        response = _problem(exc.status, exc.slug, exc.title, exc.detail, instance, **exc.extra)
        if "retry_after" in exc.extra:
            response.headers["Retry-After"] = str(exc.extra["retry_after"])
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        return _problem(
            422,
            "validation-error",
            "Invalid input",
            "The request payload failed schema validation.",
            request.url.path,
            # without "input": a rejected question or salary must not come back or reach a log
            errors=[{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()],
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        slug = {
            400: "bad-request",
            401: "unauthenticated",
            403: "forbidden",
            404: "not-found",
            405: "method-not-allowed",
            409: "conflict",
            422: "validation-error",
            503: "unavailable",
        }.get(exc.status_code, "http-error")
        response = _problem(exc.status_code, slug, str(exc.detail), None, request.url.path)
        response.headers.update(exc.headers or {})
        return response

    @app.exception_handler(CoreError)
    async def core_error_handler(request: Request, exc: CoreError) -> JSONResponse:
        """Core is down, or refused something Separ asked on its own account: never the caller's fault."""
        log.warning("Core answered %s %s on %s", exc.status, exc.code, request.url.path)
        return _problem(
            503, "core-unavailable", "This is unavailable right now, please try again later", None, request.url.path
        )
