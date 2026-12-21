from sqlmodel import SQLModel

from app.models.enums import RelationshipType, ResourceType, TagResolutionState


class ResourceTagRead(SQLModel):
    value: str
    label: str
    reference_type: ResourceType | None = None
    reference_id: int | None = None
    relationship_type: RelationshipType | None = None
    resolution_state: TagResolutionState


class TagSuggestion(SQLModel):
    label: str
    reference_type: ResourceType | None = None
    reference_id: int | None = None
    ambiguous: bool = False


class IncomingLink(SQLModel):
    resource_type: ResourceType
    resource_id: int
    parent_id: int | None
    label: str
    relationship: RelationshipType


class ResourceLinks(SQLModel):
    parent_id: int | None
    incoming: list[IncomingLink]
