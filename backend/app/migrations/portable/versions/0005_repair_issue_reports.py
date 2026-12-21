"""Repair SQLite databases stamped at 0004 before users existed during v7."""

from alembic import op

from app.migrations.v7 import migrate_to_v7


revision = "0005_repair_issue_reports"
down_revision = "0004_add_issue_reports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    if connection.dialect.name == "sqlite":
        migrate_to_v7(connection)


def downgrade() -> None:
    # The repaired table already belongs to 0004.
    pass
