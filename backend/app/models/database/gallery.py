from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import CheckConstraint
from sqlmodel import Field, SQLModel


class GalleryImage(SQLModel, table=True):
    """Immutable attachments follow their parent through deletion and rollback."""

    __tablename__ = "gallery_image"
    __table_args__ = (
        CheckConstraint(
            "(CASE WHEN session_id IS NULL THEN 0 ELSE 1 END + "
            "CASE WHEN person_id IS NULL THEN 0 ELSE 1 END + "
            "CASE WHEN location_id IS NULL THEN 0 ELSE 1 END + "
            "CASE WHEN faction_id IS NULL THEN 0 ELSE 1 END) = 1",
            name="gallery_one_parent",
        ),
    )

    id: str = Field(default_factory=lambda: uuid4().hex, primary_key=True)
    campaign_id: int = Field(foreign_key="campaign.id", ondelete="CASCADE", index=True)
    session_id: int | None = Field(default=None, foreign_key="sessionnote.id", ondelete="CASCADE", index=True)
    person_id: int | None = Field(default=None, foreign_key="person.id", ondelete="CASCADE", index=True)
    location_id: int | None = Field(default=None, foreign_key="location.id", ondelete="CASCADE", index=True)
    faction_id: int | None = Field(default=None, foreign_key="faction.id", ondelete="CASCADE", index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    caption: str
    media_type: str
    original: bytes
    thumbnail: bytes
