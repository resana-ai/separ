import time

import jwt
import pytest
from conftest import ISSUER, OTHER_KEY, PERSON_SCOPES, agent_auth, auth, new_case, staff, token

ROUTES = [
    ("GET", "/v1/me"),
    ("GET", "/v1/me/export"),
    ("DELETE", "/v1/me/data"),
    ("GET", "/v1/cases"),
    ("POST", "/v1/cases"),
    ("GET", "/v1/questions"),
    ("POST", "/v1/questions"),
    ("GET", "/v1/calculations"),
    ("GET", "/v1/consultations"),
    ("GET", "/v1/lawyers/me"),
    ("GET", "/v1/shared-cases"),
    ("GET", "/v1/usage"),
    ("GET", "/v1/console/lawyers"),
    ("GET", "/v1/console/rule-sets"),
]


def _bad_tokens():
    now = int(time.time())
    claims = {"iss": ISSUER, "aud": "resana", "sub": "usr_owner", "iat": now, "exp": now + 300, "scope": PERSON_SCOPES}
    return {
        "forged signature": token(key=OTHER_KEY),
        "expired": token(exp=now - 10),
        "another audience": token(aud="kadr"),
        "another issuer": token(iss="http://elsewhere.test"),
        "no signature": jwt.encode(claims, None, algorithm="none"),
        "shared secret": jwt.encode(claims, "a-shared-secret-of-sufficient-length", algorithm="HS256"),
        "old mock token": "mock_valid_oidc_token",
        "old test token": "test_token",
    }


@pytest.mark.parametrize("kind", list(_bad_tokens()))
async def test_a_bad_token_is_refused(client, kind):
    for path in ("/v1/cases", "/v1/console/lawyers"):
        response = await client.get(path, headers={"Authorization": f"Bearer {_bad_tokens()[kind]}"})
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
        assert response.headers["content-type"] == "application/problem+json"


@pytest.mark.parametrize(("method", "path"), ROUTES)
async def test_every_private_route_needs_a_token(client, method, path):
    assert (await client.request(method, path, headers={"X-User-ID": "usr_owner"})).status_code == 401


async def test_only_public_routes_have_no_sign_in(client):
    """Read from the API description, so a route added without sign-in fails here."""
    paths = (await client.get("/openapi.json")).json()["paths"]
    public = {
        f"{method.upper()} {path}"
        for path, item in paths.items()
        for method, op in item.items()
        if "security" not in op
    }
    assert public == {
        "GET /livez",
        "GET /readyz",
        "POST /v1/calculations/net-pay",
        "POST /v1/calculations/severance",
        "POST /v1/calculations/eidi",
        "POST /v1/calculations/scenario",
        "GET /v1/letters/templates",
        "GET /v1/rule-sets",
        "GET /v1/lawyers",
        "GET /v1/lawyers/{lawyer_id}",
        "GET /v1/neighbours",
    }


async def test_a_missing_scope_is_refused(client):
    only_read = auth(scope="separ.cases:read")
    assert (await client.get("/v1/cases", headers=only_read)).status_code == 200
    assert (await client.post("/v1/cases", json={"title": "x"}, headers=only_read)).status_code == 403


async def test_staff_pages_refuse_everyone_else(client):
    assert (await client.get("/v1/console/lawyers", headers=auth())).status_code == 403
    assert (await client.get("/v1/console/lawyers", headers=staff("usr_staff1"))).status_code == 200


async def test_services_and_agents_cannot_use_a_persons_routes(client):
    service = auth("separ-api", aud="separ", token_type="service")
    for headers in (service, agent_auth()):
        assert (await client.get("/v1/cases", headers=headers)).status_code == 403
        assert (await client.post("/v1/cases", json={"title": "x"}, headers=headers)).status_code == 403


async def test_a_delegated_token_is_bound_to_its_workspace(client):
    response = await client.get("/v1/cases", headers=agent_auth() | {"X-Resana-Org": "org_2"})
    assert response.status_code == 403


async def test_the_old_login_is_gone(client):
    response = await client.post("/v1/auth/login", json={"username": "admin", "password": "admin"})
    assert response.status_code == 404


async def test_without_a_data_key_nothing_personal_is_stored(client, monkeypatch):
    from separ_api.settings import get_settings

    monkeypatch.setenv("SEPAR_DATA_KEY", "")
    get_settings.cache_clear()
    response = await client.post("/v1/cases", json={"title": "x"}, headers=auth())
    assert (response.status_code, response.json()["code"]) == (503, "encryption_unavailable")


async def test_health(client):
    assert (await client.get("/livez")).status_code == 200
    assert (await client.get("/readyz")).status_code == 200
    assert "python_info" in (await client.get("/metrics")).text


async def test_only_named_origins_may_call(client):
    await new_case(client)
    asked = {"Origin": "https://evil.test", "Access-Control-Request-Method": "GET"}
    assert "access-control-allow-origin" not in (await client.options("/v1/cases", headers=asked)).headers
    asked["Origin"] = "http://localhost:3330"
    allowed = (await client.options("/v1/cases", headers=asked)).headers
    assert allowed["access-control-allow-origin"] == "http://localhost:3330"
