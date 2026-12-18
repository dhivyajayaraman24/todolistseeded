"""Persistent account-scoped task storage."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    MetaData,
    String,
    Table,
    UniqueConstraint,
    desc,
    insert,
    select,
    update,
)
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from api.accounts import account_table
from api.db import get_engine

TASK_STATUS_OPEN = "open"
TASK_STATUS_DONE = "done"
TASK_STATUSES = {TASK_STATUS_OPEN, TASK_STATUS_DONE}

TASK_METADATA = MetaData(
    naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    },
)

task_table = Table(
    "task",
    TASK_METADATA,
    Column(
        "creation_sequence",
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    ),
    Column("id", String(64), nullable=False),
    Column("account_id", String(64), nullable=False),
    Column("title", String(500), nullable=False),
    Column("status", String(16), nullable=False),
    Column("creation_request_id", String(128), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    CheckConstraint(
        "status in ('open', 'done')",
        name="ck_task_status_open_done",
    ),
    CheckConstraint(
        "creation_sequence > 0",
        name="ck_task_creation_sequence_positive",
    ),
    ForeignKeyConstraint(
        ["account_id"],
        [account_table.c.id],
        name="fk_task_account_id_account",
        ondelete="CASCADE",
    ),
    UniqueConstraint("id", name="uq_task_id"),
    UniqueConstraint(
        "account_id",
        "creation_request_id",
        name="uq_task_account_creation_request",
    ),
)


@dataclass(frozen=True)
class TaskRecord:
    """Committed task record returned to API callers."""

    id: str
    account_id: str
    title: str
    status: str
    creation_order: str
    creation_request_id: str


class TaskRepositoryError(Exception):
    """Base exception for task persistence failures."""


class TaskStorageError(TaskRepositoryError):
    """Raised when task storage cannot complete a definite operation."""


class TaskCreationConflict(TaskRepositoryError):
    """Raised when a creation request id is reused for another title."""


class TaskNotFound(TaskRepositoryError):
    """Raised when an account-scoped task id is not present."""


def create_task_schema(engine: Engine | None = None) -> None:
    """Create task tables for local preview and tests."""

    runtime_engine = engine or get_engine()
    TASK_METADATA.create_all(runtime_engine)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _record_from_row(row: object) -> TaskRecord:
    mapping = row._mapping
    return TaskRecord(
        id=mapping["id"],
        account_id=mapping["account_id"],
        title=mapping["title"],
        status=mapping["status"],
        creation_order=str(mapping["creation_sequence"]),
        creation_request_id=mapping["creation_request_id"],
    )


def _select_by_id(
    connection: Connection,
    *,
    account_id: str,
    task_id: str,
) -> TaskRecord | None:
    row = connection.execute(
        select(task_table).where(
            task_table.c.account_id == account_id,
            task_table.c.id == task_id,
        ),
    ).first()
    if row is None:
        return None

    return _record_from_row(row)


def _select_by_creation_request(
    connection: Connection,
    *,
    account_id: str,
    creation_request_id: str,
) -> TaskRecord | None:
    row = connection.execute(
        select(task_table).where(
            task_table.c.account_id == account_id,
            task_table.c.creation_request_id == creation_request_id,
        ),
    ).first()
    if row is None:
        return None

    return _record_from_row(row)


class TaskRepository:
    """SQL-backed task repository with committed response semantics."""

    def __init__(self, engine: Engine | None = None) -> None:
        self._engine = engine or get_engine()

    def list_tasks(self, account_id: str) -> list[TaskRecord]:
        """Return account tasks in deterministic newest-first order."""

        try:
            with self._engine.connect() as connection:
                rows = connection.execute(
                    select(task_table)
                    .where(task_table.c.account_id == account_id)
                    .order_by(desc(task_table.c.creation_sequence)),
                ).all()
        except SQLAlchemyError as exc:
            raise TaskStorageError from exc

        return [_record_from_row(row) for row in rows]

    def create_task(
        self,
        *,
        account_id: str,
        title: str,
        creation_request_id: str,
    ) -> tuple[TaskRecord, bool]:
        """Create a task or return the exact replayed prior creation."""

        task_id = uuid4().hex
        now = _utc_now()
        try:
            with self._engine.begin() as connection:
                connection.execute(
                    insert(task_table).values(
                        id=task_id,
                        account_id=account_id,
                        title=title,
                        status=TASK_STATUS_OPEN,
                        creation_request_id=creation_request_id,
                        created_at=now,
                        updated_at=now,
                    ),
                )
                created = _select_by_id(
                    connection,
                    account_id=account_id,
                    task_id=task_id,
                )
        except IntegrityError as exc:
            return self._resolve_creation_integrity_error(
                account_id=account_id,
                title=title,
                creation_request_id=creation_request_id,
                source=exc,
            )
        except SQLAlchemyError as exc:
            raise TaskStorageError from exc

        if created is None:
            raise TaskStorageError()

        return created, True

    def update_status(
        self,
        *,
        account_id: str,
        task_id: str,
        status: str,
    ) -> TaskRecord:
        """Set the explicit target status without toggling."""

        try:
            with self._engine.begin() as connection:
                existing = _select_by_id(
                    connection,
                    account_id=account_id,
                    task_id=task_id,
                )
                if existing is None:
                    raise TaskNotFound

                if existing.status != status:
                    connection.execute(
                        update(task_table)
                        .where(
                            task_table.c.account_id == account_id,
                            task_table.c.id == task_id,
                        )
                        .values(status=status),
                    )

                updated = _select_by_id(
                    connection,
                    account_id=account_id,
                    task_id=task_id,
                )
        except TaskNotFound:
            raise
        except SQLAlchemyError as exc:
            raise TaskStorageError from exc

        if updated is None:
            raise TaskStorageError()

        return updated

    def _resolve_creation_integrity_error(
        self,
        *,
        account_id: str,
        title: str,
        creation_request_id: str,
        source: IntegrityError,
    ) -> tuple[TaskRecord, bool]:
        try:
            with self._engine.connect() as connection:
                existing = _select_by_creation_request(
                    connection,
                    account_id=account_id,
                    creation_request_id=creation_request_id,
                )
        except SQLAlchemyError as exc:
            raise TaskStorageError from exc

        if existing is None:
            raise TaskStorageError from source
        if existing.title != title:
            raise TaskCreationConflict from source

        return existing, False
