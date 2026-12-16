"""Questions are answered in the background, requests are counted per minute, and every foreign key has an index.

Revision ID: 0005_many_users
Revises: 0004_negotiation_letters
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_many_users"
down_revision: str | None = "0004_negotiation_letters"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_INDEXES = (
    ("consultations", "share_case_id"),
    ("case_shares", "case_id"),
    ("case_shares", "consultation_id"),
    ("calculations", "rule_set_id"),
)


def upgrade() -> None:
    op.add_column("questions", sa.Column("attempts", sa.Integer(), server_default="0", nullable=False))
    op.add_column(
        "questions",
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index(
        "ix_questions_due",
        "questions",
        ["next_attempt_at"],
        postgresql_where=sa.text("status IN ('queued','running')"),
    )
    op.create_table(
        "rate_windows",
        sa.Column("key", sa.String(length=160), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_rate_windows")),
    )
    for table, column in _INDEXES:
        op.create_index(op.f(f"ix_{table}_{column}"), table, [column], unique=False)


def downgrade() -> None:
    for table, column in reversed(_INDEXES):
        op.drop_index(op.f(f"ix_{table}_{column}"), table_name=table)
    op.drop_table("rate_windows")
    # the version before knows no waiting question
    op.execute("DELETE FROM questions WHERE status IN ('queued','running','failed')")
    op.drop_index("ix_questions_due", table_name="questions")
    op.drop_column("questions", "next_attempt_at")
    op.drop_column("questions", "attempts")
