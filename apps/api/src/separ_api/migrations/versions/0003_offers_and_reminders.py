"""Offer terms, reminders and calculations kept with a case.

Revision ID: 0003_offers_and_reminders
Revises: 0002_core_backend
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_offers_and_reminders"
down_revision: str | None = "0002_core_backend"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("cases", sa.Column("terms_enc", sa.Text(), nullable=True))
    op.add_column("calculations", sa.Column("case_id", sa.UUID(), nullable=True))
    op.create_foreign_key(
        op.f("fk_calculations_case_id_cases"), "calculations", "cases", ["case_id"], ["id"], ondelete="SET NULL"
    )
    op.create_index(op.f("ix_calculations_case_id"), "calculations", ["case_id"], unique=False)
    op.create_table(
        "linked_applications",
        sa.Column("application_id", sa.String(length=128), nullable=False),
        sa.Column("user_id", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("application_id", name=op.f("pk_linked_applications")),
    )
    op.create_index(op.f("ix_linked_applications_user_id"), "linked_applications", ["user_id"], unique=False)
    op.create_table(
        "reminders",
        sa.Column("user_id", sa.String(length=128), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("topic", sa.String(length=32), nullable=True),
        sa.Column("note_enc", sa.Text(), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("ref", sa.String(length=128), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("due_on", sa.Date(), nullable=True),
        sa.Column("remind_on", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("case_id", sa.UUID(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], name=op.f("fk_reminders_case_id_cases"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reminders")),
    )
    for column in ("user_id", "ref", "remind_on", "case_id"):
        op.create_index(op.f(f"ix_reminders_{column}"), "reminders", [column], unique=False)


def downgrade() -> None:
    op.drop_table("reminders")
    op.drop_table("linked_applications")
    op.drop_index(op.f("ix_calculations_case_id"), table_name="calculations")
    op.drop_constraint(op.f("fk_calculations_case_id_cases"), "calculations", type_="foreignkey")
    op.drop_column("calculations", "case_id")
    op.drop_column("cases", "terms_enc")
