"""A tool call of an agent acts once.

Revision ID: 0006_agent_calls
Revises: 0005_many_users
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_agent_calls"
down_revision: str | None = "0005_many_users"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "agent_calls",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=128), nullable=False),
        sa.Column("call", sa.String(length=64), nullable=False),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_calls")),
    )
    op.create_index(op.f("ix_agent_calls_user_id"), "agent_calls", ["user_id"])
    op.create_index(op.f("ix_agent_calls_created_at"), "agent_calls", ["created_at"])


def downgrade() -> None:
    op.drop_table("agent_calls")
