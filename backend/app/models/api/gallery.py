from typing import Literal

from sqlmodel import Field, SQLModel


ImageParent = Literal["session", "person", "location", "faction"]


class GalleryEntry(SQLModel):
    url: str
    caption: str
    source: str
    parent_type: ImageParent | None = None
    parent_id: int | None = None
    character: bool = False
    can_delete: bool = False


class LinkedMap(SQLModel):
    id: int
    name: str
    category: str
    revision: int


class GalleryRead(SQLModel):
    maps: list[LinkedMap] = Field(default_factory=list)
    images: list[GalleryEntry]
    can_upload: bool


class GalleryDeleteResponse(SQLModel):
    deleted_id: str
