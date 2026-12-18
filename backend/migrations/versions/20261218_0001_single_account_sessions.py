"""Create single-account authentication and audit tables.

Revision ID: 20261218_0001
Revises:
Create Date: 2026-12-18
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20261218_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create account, session and restricted audit tables."""

    op.create_table(
        "account",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("singleton_key", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("normalized_email", sa.String(length=320), nullable=False),
        sa.Column("role", sa.String(length=64), nullable=False),
        sa.Column("password_hash", sa.String(length=256), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("password_reset_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "singleton_key = 1",
            name="ck_account_singleton_key",
        ),
        sa.UniqueConstraint("normalized_email"),
        sa.UniqueConstraint(
            "singleton_key",
            name="uq_account_singleton_key",
        ),
    )
    op.create_table(
        "auth_session",
        sa.Column("verifier_digest", sa.String(length=64), primary_key=True),
        sa.Column("account_id", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["account.id"],
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_auth_session_expires_at",
        "auth_session",
        ["expires_at"],
    )
    op.create_table(
        "auth_audit",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("account_id", sa.String(length=64)),
        sa.Column("email_digest", sa.String(length=64)),
        sa.Column("actor", sa.String(length=64), nullable=False),
        sa.Column("reason", sa.String(length=128)),
    )


def downgrade() -> None:
    """Drop authentication and audit tables."""

    op.drop_table("auth_audit")
    op.drop_index("ix_auth_session_expires_at", table_name="auth_session")
    op.drop_table("auth_session")
    op.drop_table("account")
