"""Keep the prior dates with the reminder so deletion also removes their history."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009_reminder_history"
down_revision = "0008_lawyer_search"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("reminders", sa.Column("schedule_history", postgresql.JSONB(), server_default="[]", nullable=False))


def downgrade() -> None:
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT FROM reminders WHERE schedule_history <> '[]')")):
        raise RuntimeError("Reminders have saved dates. Downgrading would discard history.")
    op.drop_column("reminders", "schedule_history")
