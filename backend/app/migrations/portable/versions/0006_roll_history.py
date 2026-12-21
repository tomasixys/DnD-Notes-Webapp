"""Track roll revisions separately for each player and session."""

from alembic import op
import sqlalchemy as sa


revision = "0006_roll_history"
down_revision = "0005_repair_issue_reports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("roll_history"):
        return

    # Histories without a counter start at revision 1, including legacy rolls.
    op.create_table(
        "roll_history",
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("session_id", "user_id"),
        sa.ForeignKeyConstraint(["session_id"], ["sessionnote.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_roll_history_revision", "roll_history", ["revision"])


def downgrade() -> None:
    op.drop_table("roll_history")
