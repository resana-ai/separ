"""Search verified lawyers by text and order cases within one owner. No decrypted values."""

import sqlalchemy as sa
from alembic import op

revision = "0010_search_indexes"
down_revision = "0009_reminder_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.create_index(
        "ix_lawyers_search_text",
        "lawyers",
        ["search_text"],
        postgresql_using="gin",
        postgresql_ops={"search_text": "gin_trgm_ops"},
        postgresql_where=sa.text("status = 'verified'"),
    )
    op.create_index("ix_cases_owner_recent", "cases", ["user_id", sa.text("updated_at DESC"), "id"])


def downgrade() -> None:
    op.drop_index("ix_cases_owner_recent", table_name="cases")
    op.drop_index("ix_lawyers_search_text", table_name="lawyers")
    # Do not remove pg_trgm. Another application may have installed it.
