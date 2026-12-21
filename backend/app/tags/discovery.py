"""Project only the IDs and labels needed for tag and relationship navigation."""

from sqlalchemy import Integer, and_, cast, literal, null, union_all
from sqlmodel import select

from app.authorization.enums import ResourceVisibility
from app.authorization.resource_policy import PROTECTED_NOTE_DEFINITIONS, ResourceAccessPolicy
from app.models.database import Tag, TagAssignment
from app.models.enums import ResourceType

from .references import REFERENCE_MODELS


def resource_index(campaign_id: int, policy: ResourceAccessPolicy | None = None):
    """Suggest only campaign-wide names. Incoming links also include readable notes."""
    statements = []
    for kind, model in REFERENCE_MODELS.items():
        protected = PROTECTED_NOTE_DEFINITIONS.get(kind)
        label = model.title if protected or kind == ResourceType.EPISODE else model.name
        parent = model.character_person_id if protected else cast(null(), Integer)
        statement = select(
            literal(kind.value).label("kind"),
            model.id.label("resource_id"),
            label.label("label"),
            parent.label("parent_id"),
        ).where(model.campaign_id == campaign_id)
        if protected:
            statement = statement.where(
                policy.readable_clause(*protected) if policy is not None
                else model.visibility == ResourceVisibility.CAMPAIGN
            )
        statements.append(statement)
    return union_all(*statements).subquery()


def assigned_labels(index, campaign_id: int):
    return (
        select(Tag.label)
        .join_from(Tag, TagAssignment, TagAssignment.tag_id == Tag.id)
        .join(index, assignment_owner(index))
        .where(Tag.campaign_id == campaign_id, Tag.reference_type.is_(None))
        .distinct()
    )


def assignment_owner(index):
    return and_(
        index.c.kind == TagAssignment.owner_type,
        index.c.resource_id == TagAssignment.owner_id,
    )


def incoming_links(index, campaign_id: int, kind: ResourceType, resource_id: int):
    return (
        select(
            index.c.kind, index.c.resource_id, index.c.label, index.c.parent_id,
            TagAssignment.relationship_type,
        )
        .join_from(index, TagAssignment, assignment_owner(index))
        .join(Tag, Tag.id == TagAssignment.tag_id)
        .where(
            Tag.campaign_id == campaign_id,
            Tag.reference_type == kind.value,
            Tag.reference_id == resource_id,
        )
        .order_by(index.c.kind, index.c.label, index.c.resource_id, TagAssignment.relationship_type)
    )
