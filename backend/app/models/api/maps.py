from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.api.gallery import ImageParent


MapCategory = Literal["World", "Region", "Settlement", "Building", "Dungeon", "Battlemap", "Other"]


class MapReference(BaseModel):
    kind: ImageParent
    id: int = Field(gt=0)


class MapTarget(MapReference):
    label: str
    character: bool = False


class MapData(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=255)
    category: MapCategory = "Other"
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    links: list[MapReference] = Field(default_factory=list)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, tags: list[str]) -> list[str]:
        labels = {}
        for tag in tags:
            if "," in tag:
                raise ValueError("Separate tags with commas.")
            label = " ".join(tag.split())
            if label:
                labels.setdefault(label.casefold(), label)
        return list(labels.values())


class MapRead(MapData):
    id: int
    revision: int
    links: list[MapTarget]
