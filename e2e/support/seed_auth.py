"""Seed the Playwright authentication database using backend helpers."""

from __future__ import annotations

import os
from pathlib import Path

from api.accounts import provision_account
from api.db import get_engine, get_settings


def main() -> None:
    database_url = os.environ["DATABASE_URL"]
    if not database_url.startswith("sqlite:///"):
        raise RuntimeError("Playwright seed database must be SQLite.")

    sqlite_path = Path(database_url.removeprefix("sqlite:///"))
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)

    get_settings.cache_clear()
    get_engine.cache_clear()
    provision_account(
        email=os.environ["SEED_ADMIN_EMAIL"],
        password=os.environ["SEED_ADMIN_PASSWORD"],
        role=os.environ["SEED_ADMIN_ROLE"],
        actor="playwright_seed",
    )


if __name__ == "__main__":
    main()
