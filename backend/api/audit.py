"""Restricted audit persistence for authentication events."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from hashlib import sha256

from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    MetaData,
    String,
    Table,
    delete,
    insert,
)
from sqlalchemy.engine import Connection

AUDIT_RETENTION_DAYS = 30

AUDIT_METADATA = MetaData()

audit_table = Table(
    "auth_audit",
    AUDIT_METADATA,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
    Column("event_type", String(64), nullable=False),
    Column("outcome", String(32), nullable=False),
    Column("account_id", String(64), nullable=True),
    Column("email_digest", String(64), nullable=True),
    Column("actor", String(64), nullable=False),
    Column("reason", String(128), nullable=True),
)


def email_digest(normalized_email: str | None) -> str | None:
    """Return a non-reversible digest for an email value."""

    if normalized_email is None:
        return None

    return sha256(normalized_email.encode("utf-8")).hexdigest()


def record_audit_event(
    connection: Connection,
    *,
    event_type: str,
    outcome: str,
    actor: str,
    account_id: str | None = None,
    normalized_email: str | None = None,
    reason: str | None = None,
) -> None:
    """Persist an audit event without raw credentials or session values."""

    now = datetime.now(UTC)
    retention_cutoff = now - timedelta(days=AUDIT_RETENTION_DAYS)
    connection.execute(
        delete(audit_table).where(audit_table.c.occurred_at < retention_cutoff),
    )
    connection.execute(
        insert(audit_table).values(
            occurred_at=now,
            event_type=event_type,
            outcome=outcome,
            account_id=account_id,
            email_digest=email_digest(normalized_email),
            actor=actor,
            reason=reason,
        ),
    )
