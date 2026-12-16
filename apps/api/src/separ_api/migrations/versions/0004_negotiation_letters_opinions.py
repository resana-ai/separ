"""Negotiation plans, letters, a lawyer's opinion on a finding, and how a person weighs offers.

Revision ID: 0004_negotiation_letters
Revises: 0003_offers_and_reminders
Create Date: 2026-12-23
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_negotiation_letters"
down_revision: str | None = "0003_offers_and_reminders"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _row() -> list[sa.Column[Any]]:
    return [
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    ]


def upgrade() -> None:
    op.add_column("cases", sa.Column("plan_enc", sa.Text(), nullable=True))
    op.add_column("cases", sa.Column("handover_id", sa.UUID(), nullable=True))
    op.create_unique_constraint(op.f("uq_cases_handover_id"), "cases", ["handover_id"])
    op.create_table(
        "dismissed_advice",
        sa.Column("user_id", sa.String(length=128), nullable=False),
        sa.Column("key", sa.String(length=120), nullable=False),
        sa.PrimaryKeyConstraint("user_id", "key", name=op.f("pk_dismissed_advice")),
    )
    op.create_table(
        "offer_weights",
        sa.Column("user_id", sa.String(length=128), nullable=False),
        sa.Column("weights", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_offer_weights")),
    )
    op.create_table(
        "letters",
        sa.Column("user_id", sa.String(length=128), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("data_enc", sa.Text(), nullable=False),
        sa.Column("case_id", sa.UUID(), nullable=True),
        *_row(),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], name=op.f("fk_letters_case_id_cases"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_letters")),
    )
    op.create_index(op.f("ix_letters_user_id"), "letters", ["user_id"], unique=False)
    op.create_index(op.f("ix_letters_case_id"), "letters", ["case_id"], unique=False)
    op.create_table(
        "opinions",
        sa.Column("flag_id", sa.UUID(), nullable=False),
        sa.Column("lawyer_id", sa.UUID(), nullable=False),
        sa.Column("verdict", sa.String(length=16), nullable=False),
        sa.Column("note_enc", sa.Text(), nullable=True),
        *_row(),
        sa.ForeignKeyConstraint(["flag_id"], ["flags.id"], name=op.f("fk_opinions_flag_id_flags"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lawyer_id"], ["lawyers.id"], name=op.f("fk_opinions_lawyer_id_lawyers")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_opinions")),
        sa.UniqueConstraint("flag_id", "lawyer_id", name=op.f("uq_opinions_flag_id")),
    )
    op.create_index(op.f("ix_opinions_lawyer_id"), "opinions", ["lawyer_id"], unique=False)


def downgrade() -> None:
    op.drop_table("opinions")
    op.drop_table("letters")
    op.drop_table("offer_weights")
    op.drop_table("dismissed_advice")
    op.drop_constraint(op.f("uq_cases_handover_id"), "cases", type_="unique")
    op.drop_column("cases", "handover_id")
    op.drop_column("cases", "plan_enc")
