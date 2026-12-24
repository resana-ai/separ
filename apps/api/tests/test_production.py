"""The program refuses to start on local settings in production, and a request has a size limit."""

import pytest
from conftest import auth
from cryptography.fernet import Fernet
from pydantic import ValidationError

from separ_api import migrate
from separ_api.settings import Settings

GOOD = {
    "ENVIRONMENT": "production",
    "DATABASE_URL": "postgresql+asyncpg://separ:a-long-password@db.internal:5432/separ",
    "SEPAR_DATA_KEY": Fernet.generate_key().decode(),
    "SEPAR_WEB_URL": "https://separ.example.test",
    "SEPAR_API_URL": "https://separ-api.example.test",
    "CORS_ORIGINS": "https://separ.example.test",
    "KAFKA_BOOTSTRAP": "kafka:9092",
    "LOG_LEVEL": "INFO",
    "CORE_ISSUER": "https://core.example.test",
    "CORE_API_URL": "http://core:8080",
    "CORE_CLIENT_SECRET": "x" * 40,
}


@pytest.fixture
def production(monkeypatch):
    for name, value in GOOD.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


def test_complete_settings_start(production):
    assert Settings().ENVIRONMENT == "production"


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("DATABASE_URL", "postgresql+asyncpg://separ:separ@db:5432/separ"),
        ("SEPAR_DATA_KEY", ""),
        ("SEPAR_WEB_URL", "http://localhost:3330"),
        ("SEPAR_API_URL", "http://localhost:9330"),
        ("CORS_ORIGINS", "http://localhost:3330"),
        ("KAFKA_BOOTSTRAP", ""),
        ("LOG_LEVEL", "debug"),
        ("CORE_ISSUER", "http://localhost:8000"),
        ("CORE_API_URL", ""),
        ("CORE_CLIENT_SECRET", "separ-api-dev-secret"),
    ],
)
def test_local_settings_do_not_start(production, name, value):
    production.setenv(name, value)
    with pytest.raises(ValidationError, match=name) as refused:
        Settings()
    assert GOOD["CORE_CLIENT_SECRET"] not in str(refused.value) and "a-long-password" not in str(refused.value)


async def test_a_request_that_is_too_large_is_refused(client):
    answer = await client.post("/v1/cases", content=b" " * (1024 * 1024 + 1), headers=auth())
    assert (answer.status_code, answer.json()["code"]) == (413, "too_large")

    async def chunks():
        for _ in range(20):
            yield b" " * 100_000

    streamed = await client.post("/v1/cases", content=chunks(), headers=auth())
    assert streamed.status_code == 413


async def test_answers_are_not_cached_or_guessed_at(client):
    headers = (await client.get("/livez")).headers
    assert (headers["cache-control"], headers["x-content-type-options"]) == ("no-store", "nosniff")


def test_the_migration_job_needs_only_its_database(monkeypatch):
    """In the chart it runs before the other settings exist."""
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DATABASE_URL", GOOD["DATABASE_URL"])
    assert migrate.config().get_main_option("sqlalchemy.url") == GOOD["DATABASE_URL"]
