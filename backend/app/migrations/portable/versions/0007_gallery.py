"""Add resource images with cascading parent references."""

from alembic import op
import sqlalchemy as sa


revision = "0007_gallery"
down_revision = "0006_roll_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("gallery_image"):
        return
    parents = {
        "session_id": "sessionnote", "person_id": "person",
        "location_id": "location", "faction_id": "faction",
    }
    count = " + ".join(f"CASE WHEN {key} IS NULL THEN 0 ELSE 1 END" for key in parents)
    op.create_table(
        "gallery_image",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("campaign_id", sa.Integer(), sa.ForeignKey("campaign.id", ondelete="CASCADE"), nullable=False),
        *(sa.Column(key, sa.Integer(), sa.ForeignKey(f"{table}.id", ondelete="CASCADE"))
          for key, table in parents.items()),
        sa.CheckConstraint(f"({count}) = 1", name="gallery_one_parent"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("caption", sa.String(), nullable=False),
        sa.Column("media_type", sa.String(), nullable=False),
        sa.Column("original", sa.LargeBinary(), nullable=False),
        sa.Column("thumbnail", sa.LargeBinary(), nullable=False),
    )
    for column in ("campaign_id", *parents):
        op.create_index(f"ix_gallery_image_{column}", "gallery_image", [column])


def downgrade() -> None:
    op.drop_table("gallery_image")
