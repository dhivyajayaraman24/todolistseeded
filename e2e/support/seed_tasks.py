"""Reset and seed Playwright task records through backend table definitions."""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import delete, insert

from api.accounts import SOLE_ACCOUNT_ID, create_auth_schema
from api.db import get_engine, get_settings
from api.task_repository import create_task_schema, task_table


def _fixture_tasks(seed_path: Path, task_ids: list[str]) -> list[dict[str, str]]:
    seed = json.loads(seed_path.read_text(encoding="utf-8"))
    tasks_by_id = {task["id"]: task for task in seed["tasks"]}
    return [tasks_by_id[task_id] for task_id in task_ids]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--task-id", action="append", default=[])
    args = parser.parse_args()

    database_url = os.environ["DATABASE_URL"]
    if not database_url.startswith("sqlite:///"):
        raise RuntimeError("Playwright task seed database must be SQLite.")

    get_settings.cache_clear()
    get_engine.cache_clear()
    engine = get_engine()
    create_auth_schema(engine)
    create_task_schema(engine)

    tasks = _fixture_tasks(Path(args.seed), args.task_id)
    now = datetime.now(UTC)

    with engine.begin() as connection:
        connection.execute(delete(task_table))
        if tasks:
            connection.execute(
                insert(task_table),
                [
                    {
                        "creation_sequence": int(task["creation_order"]),
                        "id": task["id"],
                        "account_id": SOLE_ACCOUNT_ID,
                        "title": task["title"],
                        "status": task["status"],
                        "creation_request_id": f"seed-{task['id']}",
                        "created_at": now,
                        "updated_at": now,
                    }
                    for task in tasks
                ],
            )


if __name__ == "__main__":
    main()
