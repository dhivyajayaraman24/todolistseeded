"""Create account-scoped task records.

Revision ID: 20261218_0002_tasks
Revises: 20261218_0001
Create Date: 2026-12-18
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20261218_0002_tasks"
down_revision = "20261218_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the committed task source-of-truth table."""

    op.create_table(
        "task",
        sa.Column(
            "creation_sequence",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            sa.Identity(always=True),
            primary_key=True,
        ),
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("account_id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("creation_request_id", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status in ('open', 'done')",
            name="ck_task_status_open_done",
        ),
        sa.CheckConstraint(
            "creation_sequence > 0",
            name="ck_task_creation_sequence_positive",
        ),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["account.id"],
            name="fk_task_account_id_account",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("id", name="uq_task_id"),
        sa.UniqueConstraint(
            "account_id",
            "creation_request_id",
            name="uq_task_account_creation_request",
        ),
    )
    op.create_index(
        "ix_task_account_sequence",
        "task",
        ["account_id", "creation_sequence"],
    )


def downgrade() -> None:
    """Drop task persistence."""

    op.drop_index("ix_task_account_sequence", table_name="task")
    op.drop_table("task")
