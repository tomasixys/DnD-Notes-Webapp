from collections.abc import Iterable
from dataclasses import dataclass, field

from fastapi import HTTPException
from sqlmodel import select

from app.authorization.enums import CampaignCapability
from app.authorization.resource_policy import (
    PROTECTED_NOTE_DEFINITIONS,
    ResourceAccessPolicy,
)
from app.models.api import ResourceTagRead
from app.models.api.tag import IncomingLink, ResourceLinks, TagSuggestion
from app.models.database import CampaignMap, Tag
from app.tags.discovery import assigned_labels, incoming_links, resource_index
from app.tags.syntax import clean_tag_label, normalize_tag_label
from app.models.enums import RelationshipType, ResourceType
from app.authorization.context import CampaignContext
from app.tags.queries import get_assigned_tags, get_references_by_target
from app.tags import (
    REFERENCE_MODELS,
    get_resource_relationship,
    get_resource_tag_reads,
    get_resource_tags,
    get_resources_referencing_tag,
    get_tag_matching_owner_ids,
    get_tag_matching_owner_rows,
    handle_tags_of_deleted_resource,
    refresh_reference_tags_for_resource,
    sync_resource_relationship,
    sync_resource_tags,
)


@dataclass
class ResourceTags:
    tags: list[ResourceTagRead] = field(default_factory=list)
    relationships: dict[RelationshipType, ResourceTagRead] = field(default_factory=dict)
    people: list[ResourceTagRead] = field(default_factory=list)


class TagService:
    """Campaign-scoped tag, reference, and relationship operations."""

    def __init__(self, context: CampaignContext):
        self.context = context
        self.db = context.db
        self.policy = ResourceAccessPolicy(context)

    def suggestions(self) -> list[TagSuggestion]:
        self.context.require(CampaignCapability.SHARED_RESOURCE_READ)
        campaign_id = self.context.campaign_id
        index = resource_index(campaign_id)
        # Match the resolver's normalization. A name that maps to two records
        # cannot select one of them through the existing text format.
        unique = {}
        for kind, resource_id, label in self.db.exec(
            select(index.c.kind, index.c.resource_id, index.c.label)
        ):
            key = (kind, normalize_tag_label(label))
            if key in unique:
                unique[key].ambiguous = True
                unique[key].reference_id = None
            else:
                unique[key] = TagSuggestion(
                    label=clean_tag_label(label), reference_type=kind, reference_id=resource_id,
                )
        suggestions = list(unique.values())
        labels = {
            normalize_tag_label(label): label
            for label in self.db.exec(assigned_labels(index, campaign_id))
        }
        for tags in self.db.exec(select(CampaignMap.tags).where(
            CampaignMap.campaign_id == campaign_id, CampaignMap.tags != "",
        )):
            for label in tags.split(","):
                labels.setdefault(normalize_tag_label(label), label)
        suggestions.extend(TagSuggestion(label=label) for label in labels.values())
        return sorted(suggestions, key=lambda entry: (
            normalize_tag_label(entry.label), entry.reference_type or "",
        ))

    def links(self, kind: ResourceType, resource_id: int) -> ResourceLinks:
        self.context.require(CampaignCapability.SHARED_RESOURCE_READ)
        campaign_id = self.context.campaign_id
        index = resource_index(campaign_id, self.policy)
        target = self.db.exec(
            select(index.c.resource_id, index.c.parent_id).where(
                index.c.kind == kind.value, index.c.resource_id == resource_id,
            )
        ).first()
        if target is None:
            raise HTTPException(status_code=404, detail="Entry not found")
        rows = self.db.exec(incoming_links(index, campaign_id, kind, resource_id))
        return ResourceLinks(parent_id=target.parent_id, incoming=[
            IncomingLink(
                resource_type=row.kind, resource_id=row.resource_id,
                label=row.label, parent_id=row.parent_id, relationship=row.relationship_type,
            )
            for row in rows
        ])

    def read_many(
        self,
        owner_type: ResourceType,
        owner_ids: list[int],
        *,
        people_relationship: RelationshipType | None = None,
    ) -> dict[int, ResourceTags]:
        """Build a short-lived snapshot for one list or search result."""
        self.context.require(CampaignCapability.SHARED_RESOURCE_READ)
        result = {owner_id: ResourceTags() for owner_id in owner_ids}
        for start in range(0, len(owner_ids), 500):
            ids = self.policy.filter_readable_ids(
                owner_type, owner_ids[start:start + 500]
            )
            if not ids:
                continue
            rows = get_assigned_tags(self.db, self.context.campaign_id, owner_type, ids)
            visible = self._visible_references(tag for _, tag in rows)
            for owner_id, tag in rows:
                if not self._is_visible(tag, visible):
                    continue
                if tag.relationship_type == RelationshipType.ASSOCIATED_WITH:
                    result[owner_id].tags.append(tag)
                else:
                    result[owner_id].relationships.setdefault(tag.relationship_type, tag)
            if people_relationship is not None:
                people = get_references_by_target(
                    self.db, self.context.campaign_id, owner_type, ids,
                    ResourceType.PERSON, people_relationship,
                )
                for owner_id, links in people.items():
                    result[owner_id].people = links
        return result

    def _visible_references(
        self, tags: Iterable[Tag | ResourceTagRead]
    ) -> dict[ResourceType, set[int]]:
        protected = {kind: set() for kind in PROTECTED_NOTE_DEFINITIONS}
        for tag in tags:
            if tag.reference_id is not None and tag.reference_type in protected:
                protected[tag.reference_type].add(tag.reference_id)
        return {
            kind: set(self.policy.filter_readable_ids(kind, list(ids)))
            for kind, ids in protected.items()
        }

    @staticmethod
    def _is_visible(
        tag: Tag | ResourceTagRead, visible: dict[ResourceType, set[int]]
    ) -> bool:
        return (
            tag.reference_id is None
            or tag.reference_type not in visible
            or tag.reference_id in visible[tag.reference_type]
        )

    def _verify_owner(
        self,
        owner_type: ResourceType,
        owner_id: int,
        *,
        write: bool = False,
    ) -> None:
        self.context.require(CampaignCapability.SHARED_RESOURCE_READ)
        resource = self.db.get(
            REFERENCE_MODELS[owner_type],
            owner_id,
        )
        if (
            resource is None
            or resource.campaign_id != self.context.campaign_id
        ):
            raise HTTPException(
                status_code=404,
                detail="Tag owner not found",
            )
        definition = PROTECTED_NOTE_DEFINITIONS.get(owner_type)
        if definition is not None:
            _, grant_model = definition
            if write:
                self.policy.require_write(
                    resource,
                    grant_model,
                    detail="Tag owner not found",
                )
            else:
                self.policy.require_read(
                    resource,
                    grant_model,
                    detail="Tag owner not found",
                )

    def _filter_tag_reads(
        self,
        tags: list[ResourceTagRead],
    ) -> list[ResourceTagRead]:
        return [
            tag
            for tag in tags
            if (
                tag.reference_type is None
                or tag.reference_id is None
                or self.policy.can_read_reference(
                    tag.reference_type,
                    tag.reference_id,
                )
            )
        ]

    def list_values(
        self,
        owner_type: ResourceType,
        owner_id: int,
    ) -> list[str]:
        self._verify_owner(owner_type, owner_id)
        return [
            tag.value
            for tag in self.list_tag_reads(owner_type, owner_id)
        ]

    def list_tag_reads(
        self,
        owner_type: ResourceType,
        owner_id: int,
    ) -> list[ResourceTagRead]:
        self._verify_owner(owner_type, owner_id)
        return self._filter_tag_reads(
            get_resource_tag_reads(
                self.db,
                owner_type,
                owner_id,
            )
        )

    def get_relationship(
        self,
        owner_type: ResourceType,
        owner_id: int,
        relationship_type: RelationshipType,
    ) -> ResourceTagRead | None:
        self._verify_owner(owner_type, owner_id)
        relationship = get_resource_relationship(
            self.db,
            owner_type,
            owner_id,
            relationship_type,
        )
        if relationship is None:
            return None
        filtered = self._filter_tag_reads([relationship])
        return filtered[0] if filtered else None

    def list_referencing_resources(
        self,
        *,
        target_type: ResourceType,
        target_id: int,
        owner_type: ResourceType,
        relationship_type: RelationshipType,
    ) -> list[ResourceTagRead]:
        self._verify_owner(target_type, target_id)
        references = get_resources_referencing_tag(
            self.db,
            self.context.campaign_id,
            target_type,
            target_id,
            owner_type,
            relationship_type,
        )
        return self._filter_tag_reads(references)

    def find_matching_owner_ids(
        self,
        owner_type: ResourceType,
        pattern: str,
    ) -> list[int]:
        self.context.require(CampaignCapability.SHARED_RESOURCE_READ)
        rows = get_tag_matching_owner_rows(
            self.db,
            self.context.campaign_id,
            owner_type,
            pattern,
        )
        readable_owner_ids = self.policy.filter_readable_ids(
            owner_type,
            [owner_id for owner_id, _ in rows],
        )
        readable_owner_id_set = set(readable_owner_ids)
        visible = self._visible_references(tag for _, tag in rows)
        return list(
            dict.fromkeys(
                owner_id
                for owner_id, tag in rows
                if owner_id in readable_owner_id_set and self._is_visible(tag, visible)
            )
        )

    def stage_sync_tags(
        self,
        owner_type: ResourceType,
        owner_id: int,
        raw_tags: Iterable[str],
    ) -> None:
        self.context.require(CampaignCapability.SHARED_RESOURCE_WRITE)
        self._verify_owner(owner_type, owner_id, write=True)
        sync_resource_tags(
            self.db,
            self.context.campaign_id,
            owner_type,
            owner_id,
            raw_tags,
        )

    def stage_sync_relationship(
        self,
        owner_type: ResourceType,
        owner_id: int,
        relationship_type: RelationshipType,
        reference_type: ResourceType,
        raw_reference: str,
    ) -> None:
        self.context.require(CampaignCapability.SHARED_RESOURCE_WRITE)
        self._verify_owner(owner_type, owner_id, write=True)
        sync_resource_relationship(
            self.db,
            self.context.campaign_id,
            owner_type,
            owner_id,
            relationship_type,
            reference_type,
            raw_reference,
        )

    def stage_refresh_references(
        self,
        resource_type: ResourceType,
        resource_id: int,
        previous_labels: Iterable[str] = (),
    ) -> None:
        self.context.require(CampaignCapability.SHARED_RESOURCE_WRITE)
        self._verify_owner(resource_type, resource_id, write=True)
        refresh_reference_tags_for_resource(
            self.db,
            self.context.campaign_id,
            resource_type,
            resource_id,
            previous_labels,
        )

    def stage_handle_resource_deletion(
        self,
        owner_type: ResourceType,
        owner_id: int,
    ) -> None:
        self.context.require(CampaignCapability.SHARED_RESOURCE_WRITE)
        self._verify_owner(owner_type, owner_id, write=True)
        handle_tags_of_deleted_resource(
            self.db,
            owner_type,
            owner_id,
        )
