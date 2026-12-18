"""Single-account storage and administrator provisioning helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    UniqueConstraint,
    and_,
    insert,
    select,
    update,
)
from sqlalchemy.engine import Connection, Engine

from api.audit import AUDIT_METADATA, record_audit_event
from api.credentials import hash_password, normalize_email
from api.db import get_engine

SOLE_ACCOUNT_ID = "sole-account"

AUTH_METADATA = MetaData()

account_table = Table(
    "account",
    AUTH_METADATA,
    Column("id", String(64), primary_key=True),
    Column("singleton_key", Integer, nullable=False, default=1),
    Column("email", String(320), nullable=False),
    Column("normalized_email", String(320), nullable=False, unique=True),
    Column("role", String(64), nullable=False),
    Column("password_hash", String(256), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("password_reset_at", DateTime(timezone=True), nullable=True),
    CheckConstraint("singleton_key = 1", name="ck_account_singleton_key"),
    UniqueConstraint("singleton_key", name="uq_account_singleton_key"),
)

session_table = Table(
    "auth_session",
    AUTH_METADATA,
    Column("verifier_digest", String(64), primary_key=True),
    Column(
        "account_id",
        String(64),
        ForeignKey("account.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False, index=True),
    Column("revoked_at", DateTime(timezone=True), nullable=True),
)


@dataclass(frozen=True)
class Account:
    """Authenticated account identity used by route dependencies."""

    id: str
    email: str
    normalized_email: str
    role: str
    password_hash: str


def utc_now() -> datetime:
    """Return the current timezone-aware UTC time."""

    return datetime.now(UTC)


def create_auth_schema(engine: Engine | None = None) -> None:
    """Create authentication and audit tables for local preview/tests."""

    runtime_engine = engine or get_engine()
    AUTH_METADATA.create_all(runtime_engine)
    AUDIT_METADATA.create_all(runtime_engine)


def _row_to_account(row: object | None) -> Account | None:
    if row is None:
        return None

    mapping = row._mapping
    return Account(
        id=mapping["id"],
        email=mapping["email"],
        normalized_email=mapping["normalized_email"],
        role=mapping["role"],
        password_hash=mapping["password_hash"],
    )


def get_account_by_email(
    connection: Connection,
    email: str,
) -> Account | None:
    """Return the sole account by normalized email."""

    normalized = normalize_email(email)
    row = connection.execute(
        select(account_table).where(
            account_table.c.normalized_email == normalized,
        ),
    ).first()
    return _row_to_account(row)


def get_account_by_id(
    connection: Connection,
    account_id: str,
) -> Account | None:
    """Return the sole account by stable identifier."""

    row = connection.execute(
        select(account_table).where(account_table.c.id == account_id),
    ).first()
    return _row_to_account(row)


def provision_account(
    *,
    email: str,
    password: str,
    role: str = "administrator",
    account_id: str = SOLE_ACCOUNT_ID,
    actor: str = "administrator",
    engine: Engine | None = None,
) -> Account:
    """Create or update the database-enforced sole account."""

    runtime_engine = engine or get_engine()
    create_auth_schema(runtime_engine)
    normalized = normalize_email(email)
    now = utc_now()

    with runtime_engine.begin() as connection:
        existing = connection.execute(select(account_table)).first()
        password_digest = hash_password(password)

        if existing is None:
            connection.execute(
                insert(account_table).values(
                    id=account_id,
                    singleton_key=1,
                    email=email.strip(),
                    normalized_email=normalized,
                    role=role,
                    password_hash=password_digest,
                    created_at=now,
                    updated_at=now,
                ),
            )
        else:
            connection.execute(
                update(account_table)
                .where(account_table.c.id == existing._mapping["id"])
                .values(
                    email=email.strip(),
                    normalized_email=normalized,
                    role=role,
                    password_hash=password_digest,
                    updated_at=now,
                ),
            )
            account_id = existing._mapping["id"]

        record_audit_event(
            connection,
            event_type="account_provisioned",
            outcome="success",
            account_id=account_id,
            normalized_email=normalized,
            actor=actor,
        )
        account = get_account_by_id(connection, account_id)

    if account is None:
        msg = "Provisioned account could not be loaded."
        raise RuntimeError(msg)

    return account


def reset_account_password(
    *,
    new_password: str,
    account_id: str = SOLE_ACCOUNT_ID,
    actor: str = "administrator",
    engine: Engine | None = None,
) -> Account:
    """Reset the sole account password and atomically revoke sessions."""

    runtime_engine = engine or get_engine()
    create_auth_schema(runtime_engine)
    now = utc_now()

    with runtime_engine.begin() as connection:
        account = get_account_by_id(connection, account_id)
        if account is None:
            msg = "Account is not provisioned."
            raise RuntimeError(msg)

        connection.execute(
            update(account_table)
            .where(account_table.c.id == account_id)
            .values(
                password_hash=hash_password(new_password),
                updated_at=now,
                password_reset_at=now,
            ),
        )
        connection.execute(
            update(session_table)
            .where(
                and_(
                    session_table.c.account_id == account_id,
                    session_table.c.revoked_at.is_(None),
                ),
            )
            .values(revoked_at=now),
        )
        record_audit_event(
            connection,
            event_type="password_reset",
            outcome="success",
            account_id=account_id,
            normalized_email=account.normalized_email,
            actor=actor,
        )
        reset_account = get_account_by_id(connection, account_id)

    if reset_account is None:
        msg = "Reset account could not be loaded."
        raise RuntimeError(msg)

    return reset_account
