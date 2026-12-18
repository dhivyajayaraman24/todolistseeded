"""Database configuration and readiness helpers."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

LOCAL_SQLITE_PATH = Path(__file__).resolve().parents[1] / "local_preview.sqlite3"
DEPLOYED_ENVIRONMENTS = {"production", "acceptance", "staging", "render"}


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables."""

    database_url: str | None = Field(default=None, alias="DATABASE_URL")
    app_env: str = Field(default="local", alias="APP_ENV")
    render: str | None = Field(default=None, alias="RENDER")
    render_service_name: str | None = Field(default=None, alias="RENDER_SERVICE_NAME")
    trusted_origins: str = Field(default="", alias="TRUSTED_ORIGINS")
    static_dir: Path = Field(
        default=Path(__file__).resolve().parents[2] / "frontend" / "dist",
        alias="STATIC_DIR",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @computed_field
    @property
    def runtime_environment(self) -> str:
        """Return the normalized deployment environment name."""

        return self.app_env.strip().lower()

    @computed_field
    @property
    def is_render_environment(self) -> bool:
        """Detect Render-hosted runtime from the environment."""

        return bool(self.render or self.render_service_name)

    @computed_field
    @property
    def requires_postgres(self) -> bool:
        """Require configured PostgreSQL for deployed environments."""

        return (
            self.runtime_environment in DEPLOYED_ENVIRONMENTS
            or self.is_render_environment
        )


def _postgres_url_with_tls(database_url: str) -> str:
    parsed = urlparse(database_url)
    query = parse_qs(parsed.query, keep_blank_values=True)
    ssl_modes = query.get("sslmode", [])

    if ssl_modes and ssl_modes[-1] in {"require", "verify-ca", "verify-full"}:
        return database_url

    query["sslmode"] = ["require"]
    return urlunparse(parsed._replace(query=urlencode(query, doseq=True)))


def _database_kind(database_url: str) -> Literal["postgresql", "sqlite"]:
    scheme = urlparse(database_url).scheme
    if scheme.startswith("postgres"):
        return "postgresql"
    if scheme.startswith("sqlite"):
        return "sqlite"
    msg = f"Unsupported DATABASE_URL scheme: {scheme}"
    raise RuntimeError(msg)


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""

    return Settings()


def resolve_database_url(settings: Settings | None = None) -> str:
    """Resolve the database URL according to local and deployed rules."""

    runtime_settings = settings or get_settings()

    if not runtime_settings.database_url:
        if runtime_settings.requires_postgres:
            msg = "DATABASE_URL is required for deployed Render environments."
            raise RuntimeError(msg)
        return f"sqlite:///{LOCAL_SQLITE_PATH}"

    database_url = runtime_settings.database_url
    database_kind = _database_kind(database_url)

    if runtime_settings.requires_postgres and database_kind != "postgresql":
        msg = "Deployed Render environments must use PostgreSQL."
        raise RuntimeError(msg)

    if runtime_settings.requires_postgres:
        return _postgres_url_with_tls(database_url)

    return database_url


@lru_cache
def get_engine() -> Engine:
    """Create the SQLAlchemy engine for the configured runtime."""

    database_url = resolve_database_url()
    connect_args = {}
    if _database_kind(database_url) == "sqlite":
        connect_args = {"check_same_thread": False}

    return create_engine(
        database_url,
        connect_args=connect_args,
        future=True,
        pool_pre_ping=True,
    )


def check_database_ready() -> bool:
    """Verify database connectivity without exposing implementation details."""

    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return False

    return True
