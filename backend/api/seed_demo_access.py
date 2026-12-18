"""Seed the initial preview login account from backend environment values."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from api import db
from api.accounts import (
    account_table,
    create_auth_schema,
    provision_account,
    reset_account_password,
)

TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off", ""}


class SeedConfigurationError(ValueError):
    """Raised when seed configuration is missing or invalid."""


@dataclass(frozen=True)
class SeedConfig:
    """Validated settings for initial account seeding."""

    enabled: bool
    email: str
    password: str
    role: str
    force_reset: bool


def _read_bool(name: str, *, default: bool = False) -> bool:
    raw_value = os.environ.get(name)
    if raw_value is None:
        return default

    normalized = raw_value.strip().lower()
    if normalized in TRUE_VALUES:
        return True
    if normalized in FALSE_VALUES:
        return False

    msg = f"{name} must be one of true, false, 1, 0, yes, no, on or off."
    raise SeedConfigurationError(msg)


def _required_env(name: str) -> str:
    value = os.environ.get(name)
    if value is None or not value.strip():
        msg = f"{name} is required when SEED_INITIAL_LOGIN=true."
        raise SeedConfigurationError(msg)

    return value.strip()


def load_seed_config() -> SeedConfig:
    """Load and validate seed settings from process environment."""

    enabled = _read_bool("SEED_INITIAL_LOGIN", default=False)
    force_reset = _read_bool("SEED_ADMIN_FORCE_RESET", default=False)
    if not enabled:
        return SeedConfig(False, "", "", "", force_reset)

    email = _required_env("SEED_ADMIN_EMAIL")
    password = _required_env("SEED_ADMIN_PASSWORD")
    role = _required_env("SEED_ADMIN_ROLE")
    if "@" not in email:
        msg = "SEED_ADMIN_EMAIL must be an email address."
        raise SeedConfigurationError(msg)

    return SeedConfig(
        enabled=True,
        email=email,
        password=password,
        role=role,
        force_reset=force_reset,
    )


def _validate_seed_database_url() -> None:
    settings = db.get_settings()
    database_url = settings.database_url
    if database_url is None or not database_url.strip():
        return

    scheme = urlparse(database_url).scheme
    if not scheme.startswith("postgres"):
        msg = (
            "DATABASE_URL must use PostgreSQL when set for login seeding; "
            "omit DATABASE_URL to use the local SQLite preview database."
        )
        raise SeedConfigurationError(msg)


def seed_initial_login(config: SeedConfig | None = None) -> str:
    """
    Seed the sole account if missing, preserving existing credentials normally.

    Returns a short status string intended for operators and tests. It never
    includes passwords or connection details.
    """

    seed_config = config or load_seed_config()
    if not seed_config.enabled:
        return "disabled"

    _validate_seed_database_url()
    engine = db.get_engine()
    create_auth_schema(engine)

    with engine.begin() as connection:
        existing_rows = connection.execute(select(account_table)).all()

    if len(existing_rows) > 1:
        msg = "The account table contains more than one account."
        raise RuntimeError(msg)

    if not existing_rows:
        provision_account(
            email=seed_config.email,
            password=seed_config.password,
            role=seed_config.role,
            actor="seed_demo_access",
            engine=engine,
        )
        return "created"

    if seed_config.force_reset:
        account_id = existing_rows[0]._mapping["id"]
        reset_account_password(
            new_password=seed_config.password,
            account_id=account_id,
            actor="seed_demo_access",
            engine=engine,
        )
        return "reset"

    return "unchanged"


def main() -> int:
    """Command-line entrypoint for ``python -m api.seed_demo_access``."""

    try:
        result = seed_initial_login()
    except SeedConfigurationError as exc:
        print(f"Seed configuration error: {exc}", file=sys.stderr)
        return 2
    except SQLAlchemyError:
        print(
            "Database operation failed while seeding the login account. "
            "Verify DATABASE_URL, database permissions, network access and "
            "that authentication tables can be created or migrated.",
            file=sys.stderr,
        )
        return 1
    except RuntimeError as exc:
        print(f"Seed failed: {exc}", file=sys.stderr)
        return 1

    print(f"Seed login account: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
