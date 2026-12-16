"""Lawyers are found by name, city and words of their profile, in one spelling.

Revision ID: 0008_lawyer_search
Revises: 0007_open_work
"""

import sqlalchemy as sa
from alembic import op

from separ_api.domain.text import search_text

revision = "0008_lawyer_search"
down_revision = "0007_open_work"
branch_labels = None
depends_on = None

_NAMES = ("full_name", "city", "bio", "license_authority")


def upgrade() -> None:
    op.add_column("lawyers", sa.Column("search_text", sa.Text(), server_default="", nullable=False))
    lawyers = sa.table(
        "lawyers", sa.column("id", sa.Uuid()), *(sa.column(n, sa.Text()) for n in (*_NAMES, "search_text"))
    )
    connection = op.get_bind()
    for row in connection.execute(sa.select(lawyers)).mappings().all():
        found_by = search_text(*(row[name] for name in _NAMES))
        connection.execute(sa.update(lawyers).where(lawyers.c.id == row["id"]).values(search_text=found_by))


def downgrade() -> None:
    op.drop_column("lawyers", "search_text")
