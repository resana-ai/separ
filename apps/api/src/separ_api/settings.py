"""Separ's own settings. Core's (``CORE_*``) are read by ``core_auth`` and ``core_client``."""

import json
import os
from functools import lru_cache
from typing import Annotated, Any, Self
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", hide_input_in_errors=True)

    ENVIRONMENT: str = "development"  # "production" refuses to start on local or missing settings
    DATABASE_URL: str = "postgresql+asyncpg://separ:separ@localhost:5432/separ"
    # Wraps each person's own key; without it nothing personal can be stored (503), never stored in clear.
    # Make one with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    SEPAR_DATA_KEY: str = ""
    # Each API replica and each worker opens at most DB_POOL_SIZE + DB_MAX_OVERFLOW connections. None is held while
    # Core, a model or another product is asked. WEB_CONCURRENCY (read by uvicorn) starts more API processes.
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 5
    WORKER_JOBS: int = 4  # reviews, and as many questions, one worker does at the same time
    PERSON_WRITES_PER_MINUTE: int = 120
    COMPANY_AI_PER_MINUTE: int = 60
    KAFKA_BOOTSTRAP: str = ""
    SEPAR_WEB_URL: str = "http://localhost:3330"
    SEPAR_API_URL: str = "http://localhost:9330"
    CORS_ORIGINS: Annotated[list[str], NoDecode] = ["http://localhost:3330"]
    MCP_ALLOWED_HOSTS: Annotated[list[str], NoDecode] = ["localhost:*", "127.0.0.1:*"]
    LOG_LEVEL: str = "INFO"
    ROOT_PATH: str = ""

    @field_validator("CORS_ORIGINS", "MCP_ALLOWED_HOSTS", mode="before")
    @classmethod
    def _split(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        return json.loads(value) if value.startswith("[") else [v.strip() for v in value.split(",") if v.strip()]

    @field_validator("CORS_ORIGINS")
    @classmethod
    def _no_wildcard(cls, value: list[str]) -> list[str]:
        if "*" in value:
            raise ValueError("name the web origins: credentials are allowed, so '*' is not")
        return value

    @model_validator(mode="after")
    def _fit_for_production(self) -> Self:
        if self.ENVIRONMENT != "production":
            return self
        wrong = []
        database = urlsplit(self.DATABASE_URL)
        if not database.password or database.password == database.username:
            wrong.append("DATABASE_URL")
        try:
            Fernet(self.SEPAR_DATA_KEY)
        except ValueError:
            wrong.append("SEPAR_DATA_KEY")
        public = {
            "SEPAR_WEB_URL": self.SEPAR_WEB_URL,
            "SEPAR_API_URL": self.SEPAR_API_URL,
            "CORE_ISSUER": os.environ.get("CORE_ISSUER", ""),
        }
        wrong += [name for name, url in public.items() if not url.startswith("https://")]
        if any(not origin.startswith("https://") for origin in self.CORS_ORIGINS):
            wrong.append("CORS_ORIGINS")
        if not os.environ.get("CORE_API_URL"):
            wrong.append("CORE_API_URL")
        secret = os.environ.get("CORE_CLIENT_SECRET", "")
        if len(secret) < 16 or secret.endswith("dev-secret"):
            wrong.append("CORE_CLIENT_SECRET")
        if not self.KAFKA_BOOTSTRAP:  # without it no event and no deletion request arrives
            wrong.append("KAFKA_BOOTSTRAP")
        if self.LOG_LEVEL.upper() == "DEBUG":
            wrong.append("LOG_LEVEL")
        if wrong:
            raise ValueError(f"not fit for production, set: {', '.join(wrong)}")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
