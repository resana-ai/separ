"""Tests run on PostgreSQL with the real migrations. Core is replaced at the HTTP boundary, sign-in is not:
every token is signed here and verified by the code that runs in production.
"""

import asyncio
import json
import os
import re
import time
import uuid
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any
from urllib.parse import parse_qs

import httpx
import jwt
import pytest
from alembic import command
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from separ_api import core_auth, core_client, db, main, migrate, siblings
from separ_api.models import Base
from separ_api.services.questions import answer_next
from separ_api.services.reviews import process_next
from separ_api.settings import get_settings
from separ_api.worker import clean_next

URL = os.environ.get("SEPAR_TEST_DATABASE_URL", "postgresql+asyncpg://separ:separ@localhost:5432/separ_test")
ISSUER = "http://core.test"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)

PERSON_SCOPES = (
    "separ.cases:read separ.cases:write separ.reviews:read separ.reviews:write separ.calculations:write "
    "separ.questions:read separ.questions:write separ.letters:write separ.lawyers:read separ.shares:write "
    "separ.consultations:write"
)
STAFF_SCOPES = "separ.console:read separ.console:write"
CONTRACT = "مدت دوره آزمایشی ۶ ماه است و کارمند متعهد به تحویل سفته بابت حسن انجام کار می‌باشد."
# figures of the earlier built-in table, used here only to check the arithmetic
VALUES = {
    "minimum_daily_wage_irr": 2388728,
    "minimum_monthly_wage_irr": 71661840,
    "child_allowance_daily_factor": 3,
    "insurance_employee_rate": 0.07,
    "tax_bracket_1_up_to_irr": 120000000,
    "tax_bracket_1_rate": 0,
    "tax_bracket_2_up_to_irr": 165000000,
    "tax_bracket_2_rate": 0.1,
    "tax_bracket_3_up_to_irr": 270000000,
    "tax_bracket_3_rate": 0.15,
    "tax_bracket_4_up_to_irr": 400000000,
    "tax_bracket_4_rate": 0.2,
    "tax_bracket_5_rate": 0.3,
}


def token(sub: str = "usr_owner", *, key: Any = KEY, **claims: Any) -> str:
    now = int(time.time())
    body = {"iss": ISSUER, "aud": "resana", "sub": sub, "iat": now, "exp": now + 3600, "scope": PERSON_SCOPES}
    return jwt.encode(body | claims, key, algorithm="RS256", headers={"kid": "test"})


def auth(sub: str = "usr_owner", **claims: Any) -> dict[str, str]:
    return {"Authorization": f"Bearer {token(sub, **claims)}"}


def staff(sub: str) -> dict[str, str]:
    return auth(sub, scope=STAFF_SCOPES)


def agent_auth(sub: str = "usr_owner", **claims: Any) -> dict[str, str]:
    extra = {"aud": "separ", "org_id": "org_1", "token_type": "exchanged", "act": {"sub": "agent:jooya"}}
    return auth(sub, **(extra | claims))


# Core routes Separ calls that refuse a request without an Idempotency-Key
NEEDS_KEY = {("POST", "/grants")}


class FakeCore:
    """Core's answers, in the shapes of its real routes, and a record of what Separ sent."""

    def __init__(self) -> None:
        self.staff_reply: dict[str, Any] | int | None = None
        self.down = False
        self.sent: list[tuple[str, str, Any]] = []
        self.files: dict[str, bytes] = {}
        self.scan = "clean"
        self.scan_status = "clean"
        self.parse: tuple[int, dict[str, Any]] | None = None
        self.policy = "approval"
        self.role = "owner"
        self.approvals: dict[str, dict[str, Any]] = {}
        self.messages = 202  # how Core answers a request to send
        self.grants: set[str] = set()
        self.refuse: dict[str, int] = {}  # path: the status Core answers for good
        self.packs = [self.pack()]
        self.products = {"shafaf", "tajrobe"}
        self.ai: Callable[[dict[str, Any]], httpx.Response] | None = None
        self.limits: dict[str, Any] = {"reviews_per_month": None, "questions_per_month": 50}

    def passed(self, asked: dict[str, Any]) -> str | None:
        """The one-time pass an approval leaves: for the content the person approved, null being the same as absent."""

        def content(value: dict[str, Any] | None) -> dict[str, Any]:
            return {k: v for k, v in (value or {}).items() if v is not None}

        for approval_id, row in self.approvals.items():
            same = all(row.get(k) == asked.get(k) for k in ("action", "agent", "subject"))
            here = row.get("run_id") in (None, asked.get("run_id"))
            if row["status"] == "approved" and not row.get("passed") and same and here:
                if content(row["payload"]) == content(asked.get("arguments")):
                    row["passed"] = True
                    return approval_id
        return None

    def card(
        self, action: str, payload: dict[str, Any], decided_by: str = "usr_owner", run_id: str | None = "run_1"
    ) -> str:
        """A yes on Core's own card, which its gateway shows before it calls the tool."""
        approval_id = f"apv_{uuid.uuid4().hex}"
        row = {"id": approval_id, "status": "approved", "decided_by": decided_by, "action": action, "run_id": run_id}
        self.approvals[approval_id] = row | {"agent": "agent:jooya", "subject": "usr_owner", "payload": payload}
        return approval_id

    @staticmethod
    def pack(version: str = "1404.1", **changes: Any) -> dict[str, Any]:
        return {
            "version": version,
            "year": 1404,
            "revision": 1,
            "effective_from": "2025-03-21",
            "released_at": "2025-03-21T00:00:00+00:00",
            "source_ref": "test table",
            "reviewed_by": ["a", "b"],
            "values": VALUES,
        } | changes

    def calls(self, method: str, path: str) -> list[Any]:
        return [body for m, p, body in self.sent if m == method and re.fullmatch(path, p)]

    def handle(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("Core is down", request=request)
        path = request.url.path
        if path == "/oauth/introspect":
            sent = parse_qs(request.content.decode())
            assert sent["token_type_hint"] == ["access_token"]
            assert request.headers["authorization"].startswith("Basic ")
            if isinstance(self.staff_reply, int):
                return httpx.Response(self.staff_reply)
            claims = jwt.decode(sent["token"][0], KEY.public_key(), algorithms=["RS256"], audience="resana")
            grant = {"active": True, "scope": claims["scope"], "sub": claims["sub"]}
            return httpx.Response(200, json=self.staff_reply if self.staff_reply is not None else grant)
        if path == "/oauth/token":
            return httpx.Response(200, json={"access_token": "service", "expires_in": 300})
        path = path.removeprefix("/platform/v1")
        is_json = request.headers.get("content-type", "").startswith("application/json")
        body = json.loads(request.content) if is_json else request.content
        self.sent.append((request.method, path, body))
        if (request.method, path) in NEEDS_KEY and "idempotency-key" not in request.headers:
            return httpx.Response(422, json={"code": "validation_error", "detail": "Idempotency-Key is required"})
        for start, status in self.refuse.items():
            if path.startswith(start):
                return httpx.Response(status, json={"code": "refused", "detail": "never"})
        return self.route(request.method, path, body)

    def content(self, file_id: str) -> str:
        """The bytes of the ``file`` part of an upload."""
        for part in self.files[file_id].split(b"\r\n--"):
            if b'name="file"' in part:
                return str(part.split(b"\r\n\r\n", 1)[1].decode())
        raise AssertionError("no file was uploaded")

    def route(self, method: str, path: str, body: Any) -> httpx.Response:
        def problem(status: int, code: str) -> httpx.Response:
            return httpx.Response(status, json={"code": code, "detail": code})

        name = path.rsplit("/", 1)[-1]
        if path == "/files/direct":
            file_id = f"file_{uuid.uuid4().hex}"
            self.files[file_id] = body
            return httpx.Response(201, json={"file_id": file_id, "scan": self.scan})
        if path.startswith("/files/") and name == "url":
            return httpx.Response(200, json={"url": f"http://files.test{path}"})
        if path.startswith("/files/") and name == "text":
            if self.parse:
                return httpx.Response(self.parse[0], json=self.parse[1])
            return httpx.Response(200, text=self.content(path.split("/")[2]))
        if path.startswith("/files/") and method == "GET":
            return httpx.Response(200, json={"id": name, "scan_status": self.scan_status})
        if path.startswith("/files/") and method == "DELETE":
            return httpx.Response(204) if self.files.pop(name, None) is not None else problem(404, "not_found")
        if path == "/documents/parse":
            if self.parse:
                return httpx.Response(self.parse[0], json=self.parse[1])
            content = self.content(body["file_id"])
            return httpx.Response(200, json={"status": "parsed", "pages": [content], "text": content})
        if path == "/reference/labor-law/packs":
            return httpx.Response(200, json={"items": self.packs}) if self.packs else problem(404, "not_found")
        if path.startswith("/products/"):
            if name not in self.products:
                return problem(404, "not_found")
            address = f"http://{name}.test"
            return httpx.Response(200, json={"id": name, "public_url": address, "mcp": {"url": f"{address}/api/mcp/"}})
        if path == "/ai/chat/completions":
            return self.ai(body) if self.ai else problem(503, "ai_unavailable")
        if path.startswith("/users/"):
            orgs = [{"id": "org_1", "name": "One"}, {"id": "org_2", "name": "Two"}]
            return httpx.Response(200, json={"id": name, "name": "Sara", "email": "sara@example.test", "orgs": orgs})
        if path == "/authz/check":
            return httpx.Response(200, json={"allowed": bool(self.role), "role": self.role})
        if path == "/entitlements":
            return httpx.Response(200, json={"plan": "p", "limits": self.limits, "usage": {}, "period": "monthly"})
        if path == "/policies/check":
            answer = {"decision": self.policy, "reason": "", "autonomy": "", "tool_class": ""}
            if passed := self.policy != "deny" and self.passed(body):
                answer |= {"decision": "allow", "approval_id": passed}
            return httpx.Response(200, json=answer)
        if path == "/approvals" and method == "POST":
            approval_id = f"apv_{uuid.uuid4().hex}"
            row = {"id": approval_id, "status": "pending", "decided_by": None}
            self.approvals[approval_id] = row | {k: body.get(k) for k in ("action", "agent", "subject", "payload")}
            return httpx.Response(201, json=self.approvals[approval_id])
        if path.startswith("/approvals/"):
            return httpx.Response(200, json=self.approvals[name])
        if path == "/grants":
            grant_id = f"grt_{uuid.uuid4().hex}"
            self.grants.add(grant_id)
            return httpx.Response(201, json={"grant_id": grant_id})
        if path.startswith("/grants/") and method == "DELETE":
            self.grants.discard(name)
            return httpx.Response(204)
        if path == "/messages":
            if self.messages != 202:
                return problem(self.messages, "insufficient_scope")
            return httpx.Response(202, json={"message_id": f"msg_{uuid.uuid4().hex}", "status": "sent"})
        if path.startswith("/messages/"):
            return httpx.Response(200, json={"id": name, "status": "delivered"})
        if path == "/notifications" or path.startswith("/dsr/"):
            return httpx.Response(202, json={})
        return problem(404, "no_such_route")


@pytest.fixture(scope="session", autouse=True)
def database() -> Iterator[None]:
    """Up from empty, through every migration."""

    async def reset() -> None:
        engine = create_async_engine(URL)
        async with engine.begin() as conn:
            await conn.execute(text("DROP SCHEMA public CASCADE"))
            await conn.execute(text("CREATE SCHEMA public"))
        await engine.dispose()

    if "test" not in URL.rsplit("/", 1)[-1]:
        raise RuntimeError("the test database is wiped, so its name must contain 'test'")
    asyncio.run(reset())
    command.upgrade(migrate.config(URL), "head")
    yield


@pytest.fixture(autouse=True)
def environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("KAFKA_BOOTSTRAP", "CORE_JWKS_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setenv("SEPAR_DATA_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("CORE_ISSUER", ISSUER)
    monkeypatch.setenv("CORE_API_URL", ISSUER)
    monkeypatch.setenv("CORE_CLIENT_SECRET", "test-only")
    monkeypatch.setattr(core_auth, "signing_key", lambda _: KEY.public_key())
    for cached in (get_settings, db.engine, db.sessions):
        cached.cache_clear()


@pytest.fixture
def core(monkeypatch: pytest.MonkeyPatch, environment: None) -> FakeCore:
    fake = FakeCore()
    monkeypatch.setattr(core_client, "_client", core_client.CoreClient(httpx.MockTransport(fake.handle)))
    return fake


class FakeShafaf:
    """Shafaf's public salary route, with the shapes of ``shafaf_api/api/v1/salaries.py``."""

    def __init__(self) -> None:
        self.status = 200
        self.asked: list[tuple[str, dict[str, str]]] = []
        self.body: dict[str, Any] = {
            "status": "ok",
            "role": {"title_fa": "توسعه‌دهندهٔ بک‌اند", "title_en": "Backend developer"},
            "p50_range": {"min": 180_000_000, "max": 220_000_000, "currency": "IRR"},
            "location": {"id": "country:ir", "name_fa": "سراسر ایران", "name_en": "All of Iran"},
            "n_bucket": "20-49",
            "published_at": "2026-12-01T00:00:00Z",
            "url": "http://shafaf.test/salaries/backend-developer",
        }

    def handle(self, request: httpx.Request) -> httpx.Response:
        assert "authorization" not in request.headers
        self.asked.append((request.url.path, dict(request.url.params)))
        if self.status == 0:
            raise httpx.ConnectError("Shafaf is down", request=request)
        if request.url.path.endswith("/locations"):
            known = "شیراز".startswith(request.url.params["q"])
            return httpx.Response(200, json={"items": [{"id": "city:shiraz", "name_fa": "شیراز"}] if known else []})
        return httpx.Response(self.status, json=self.body)


@pytest.fixture
def shafaf(monkeypatch: pytest.MonkeyPatch, core: FakeCore) -> FakeShafaf:
    fake = FakeShafaf()
    monkeypatch.setattr(siblings, "_siblings", siblings.Siblings(httpx.MockTransport(fake.handle)))
    return fake


@pytest.fixture
async def maker(core: FakeCore) -> AsyncIterator[Any]:
    async with db.engine().begin() as conn:
        names = ", ".join(Base.metadata.tables)
        await conn.execute(text(f"TRUNCATE {names} CASCADE"))
    yield db.sessions()
    await db.engine().dispose()


@pytest.fixture
async def client(maker: Any) -> AsyncIterator[httpx.AsyncClient]:
    app = main.create_app()
    started, stop = asyncio.Event(), asyncio.Event()

    async def lifespan() -> None:  # in one task, as the MCP session manager requires
        async with app.router.lifespan_context(app):
            started.set()
            await stop.wait()

    running = asyncio.create_task(lifespan())
    await started.wait()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://localhost:9330") as http:
        yield http
    stop.set()
    await running


@pytest.fixture
async def table(client):
    """The yearly table, approved by two reviewers."""
    rows = (await client.post("/v1/console/rule-sets/import", headers=staff("usr_staff1"))).json()["items"]
    for reviewer in ("usr_staff1", "usr_staff2"):
        done = await client.post(f"/v1/console/rule-sets/{rows[0]['id']}/sign-off", headers=staff(reviewer))
        assert done.status_code == 200, done.text


# ---- steps many tests share ----------------------------------------------------------------------


async def new_case(client: httpx.AsyncClient, headers: dict[str, str] | None = None, **body: Any) -> str:
    response = await client.post("/v1/cases", json={"title": "قرارداد"} | body, headers=headers or auth())
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


async def upload(
    client: httpx.AsyncClient, case_id: str, content: str = CONTRACT, headers: dict[str, str] | None = None
) -> httpx.Response:
    files = {"file": ("sample.txt", content.encode(), "text/plain")}
    return await client.post(f"/v1/cases/{case_id}/documents", files=files, headers=headers or auth())


async def run_jobs(maker: Any) -> None:
    while await process_next(maker):
        pass
    while await answer_next(maker):
        pass
    while await clean_next(maker):
        pass


async def reviewed_case(client: httpx.AsyncClient, maker: Any, content: str = CONTRACT) -> tuple[str, dict[str, Any]]:
    case_id = await new_case(client)
    assert (await upload(client, case_id, content)).status_code == 202
    await run_jobs(maker)
    review = (await client.get(f"/v1/cases/{case_id}/review", headers=auth())).json()
    assert review["status"] == "completed", review
    return case_id, review


async def verified_lawyer(client: httpx.AsyncClient, sub: str = "usr_lawyer") -> str:
    body = {
        "full_name": "Test Lawyer",
        "license_number": f"L-{sub}",
        "license_authority": "Test Bar",
        "hourly_rate_irr": 10_000_000,
        "city": "تهران",
    }
    lawyer = (await client.put("/v1/lawyers/me", json=body, headers=auth(sub))).json()
    for reviewer in ("usr_staff1", "usr_staff2"):
        done = await client.post(f"/v1/console/lawyers/{lawyer['id']}/sign-off", headers=staff(reviewer))
        assert done.status_code == 200, done.text
    return str(lawyer["id"])


async def booked(client: httpx.AsyncClient, lawyer_id: str, *, confirm: bool = True, **body: Any) -> str:
    from datetime import timedelta

    from separ_api.services.reference import today

    wanted = {"lawyerId": lawyer_id, "date": str(today() + timedelta(days=2)), "time": "10:00"} | body
    response = await client.post("/v1/consultations", json=wanted, headers=auth())
    assert response.status_code == 201, response.text
    consultation_id = str(response.json()["id"])
    if confirm:
        done = await client.post(f"/v1/consultations/{consultation_id}/confirm", headers=auth("usr_lawyer"))
        assert done.status_code == 200, done.text
    return consultation_id


async def call_tool(
    client: httpx.AsyncClient, name: str, arguments: dict[str, Any], headers: dict[str, str]
) -> tuple[bool, Any]:
    """``(is_error, result)`` of one tool call over real HTTP and JSON-RPC."""
    response = await client.post(
        "/mcp/",
        headers=headers | {"Accept": "application/json, text/event-stream"},
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        },
    )
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    said = result["content"][0]["text"]
    return (True, said) if result.get("isError") else (False, json.loads(said))
