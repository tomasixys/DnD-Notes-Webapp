"""Remove stored episode session numbers.

Revision ID: 0002_remove_session_number
Revises: 0001_current_schema
Create Date: 2026-09-10
"""

from alembic import op
import sqlalchemy as sa


revision = "0002_remove_session_number"
down_revision = "0001_current_schema"
branch_labels = None
depends_on = None


def _sessionnote_columns() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if "sessionnote" not in inspector.get_table_names():
        return set()
    return {
        column["name"]
        for column in inspector.get_columns("sessionnote")
    }


def _sessionnote_indexes() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {
        index["name"]
        for index in inspector.get_indexes("sessionnote")
        if index["name"]
    }


def upgrade() -> None:
    if "session_number" not in _sessionnote_columns():
        return

    # SQLite batch mode drops the original parent table, cascading into
    # rollentry. Use native DROP COLUMN as in the legacy SQLite v5 upgrade.
    if "ix_sessionnote_session_number" in _sessionnote_indexes():
        op.drop_index("ix_sessionnote_session_number", table_name="sessionnote")
    op.drop_column("sessionnote", "session_number")


def downgrade() -> None:
    if not _sessionnote_columns() or "session_number" in _sessionnote_columns():
        return

    # SQLite needs a default to add a non-null column without a rebuild.
    op.add_column(
        "sessionnote",
        sa.Column("session_number", sa.Integer(), nullable=False, server_default="0"),
    )
    op.execute("UPDATE sessionnote SET session_number = id")
    if op.get_bind().dialect.name != "sqlite":
        op.alter_column("sessionnote", "session_number", server_default=None)
    op.create_index(
        "ix_sessionnote_session_number",
        "sessionnote",
        ["session_number"],
    )
