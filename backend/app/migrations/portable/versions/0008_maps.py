"""Introduce campaign maps, original images and optional resource links."""

from alembic import op
import sqlalchemy as sa


revision = "0008_maps"
down_revision = "0007_gallery"
branch_labels = None
depends_on = None


def upgrade() -> None:
    tables = sa.inspect(op.get_bind()).get_table_names()
    if "campaign_map" not in tables:
        op.create_table(
            "campaign_map",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("revision", sa.Integer(), nullable=False, index=True),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.Column("campaign_id", sa.Integer(), sa.ForeignKey("campaign.id", ondelete="CASCADE"),
                      nullable=False, index=True),
            *(sa.Column(key, sa.String(), nullable=False) for key in ("name", "description", "category", "tags")),
            sqlite_autoincrement=True,
        )
    if "map_image" not in tables:
        op.create_table(
            "map_image",
            sa.Column("map_id", sa.Integer(), sa.ForeignKey("campaign_map.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("media_type", sa.String(), nullable=False),
            sa.Column("original", sa.LargeBinary(), nullable=False),
            sa.Column("thumbnail", sa.LargeBinary(), nullable=False),
        )
    if "map_link" not in tables:
        targets = {
            "session_id": "sessionnote", "person_id": "person",
            "location_id": "location", "faction_id": "faction",
        }
        count = " + ".join(f"CASE WHEN {key} IS NULL THEN 0 ELSE 1 END" for key in targets)
        op.create_table(
            "map_link",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("map_id", sa.Integer(), sa.ForeignKey("campaign_map.id", ondelete="CASCADE"),
                      nullable=False, index=True),
            *(sa.Column(key, sa.Integer(), sa.ForeignKey(f"{table}.id", ondelete="CASCADE"), index=True)
              for key, table in targets.items()),
            sa.CheckConstraint(f"({count}) = 1", name="map_link_one_target"),
            *(sa.UniqueConstraint("map_id", key) for key in targets),
        )


def downgrade() -> None:
    for table in ("map_link", "map_image", "campaign_map"):
        op.drop_table(table)
