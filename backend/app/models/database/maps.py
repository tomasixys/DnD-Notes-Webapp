from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlmodel import Field, SQLModel

from .revision import MutableAggregate


class CampaignMap(MutableAggregate, SQLModel, table=True):
    __tablename__ = "campaign_map"
    __table_args__ = {"sqlite_autoincrement": True}

    id: int | None = Field(default=None, primary_key=True)
    campaign_id: int = Field(foreign_key="campaign.id", ondelete="CASCADE", index=True)
    name: str
    description: str = ""
    category: str
    tags: str = ""


class MapImage(SQLModel, table=True):
    __tablename__ = "map_image"

    map_id: int = Field(foreign_key="campaign_map.id", primary_key=True, ondelete="CASCADE")
    media_type: str
    original: bytes
    thumbnail: bytes


class MapLink(SQLModel, table=True):
    """Deleting the linked resource removes its link and leaves the map intact."""

    __tablename__ = "map_link"
    __table_args__ = (
        CheckConstraint(
            "(CASE WHEN session_id IS NULL THEN 0 ELSE 1 END + "
            "CASE WHEN person_id IS NULL THEN 0 ELSE 1 END + "
            "CASE WHEN location_id IS NULL THEN 0 ELSE 1 END + "
            "CASE WHEN faction_id IS NULL THEN 0 ELSE 1 END) = 1",
            name="map_link_one_target",
        ),
        *(UniqueConstraint("map_id", f"{kind}_id") for kind in ("session", "person", "location", "faction")),
    )

    id: int | None = Field(default=None, primary_key=True)
    map_id: int = Field(foreign_key="campaign_map.id", ondelete="CASCADE", index=True)
    session_id: int | None = Field(default=None, foreign_key="sessionnote.id", ondelete="CASCADE", index=True)
    person_id: int | None = Field(default=None, foreign_key="person.id", ondelete="CASCADE", index=True)
    location_id: int | None = Field(default=None, foreign_key="location.id", ondelete="CASCADE", index=True)
    faction_id: int | None = Field(default=None, foreign_key="faction.id", ondelete="CASCADE", index=True)
