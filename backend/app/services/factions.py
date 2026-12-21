from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import func
from sqlmodel import select

from app.models.api import (
    CampaignBackupFaction,
    DeleteResponse,
    FactionData,
    FactionRead,
)
from app.models.database import Faction
from app.models.enums import RelationshipType, ResourceType
from app.authorization.context import CampaignContext
from app.services.tags import ResourceTags, TagService
from app.concurrency import claim_revision
from app.services.campaign_changes import CampaignChangeService


class FactionService:
    def __init__(self, context: CampaignContext):
        self.context = context
        self.db = context.db
        self.tags = TagService(context)
        self.changes = CampaignChangeService(context)

    def to_read(self, faction: Faction) -> FactionRead:
        if faction.campaign_id != self.context.campaign_id:
            raise HTTPException(status_code=404, detail="Faction not found")
        links = self.tags.read_many(
            ResourceType.FACTION, [faction.id], people_relationship=RelationshipType.MEMBER_OF
        )
        return self._serialize(faction, links[faction.id])

    def list_reads(self) -> list[FactionRead]:
        rows = self.list()
        links = self.tags.read_many(
            ResourceType.FACTION, [row.id for row in rows],
            people_relationship=RelationshipType.MEMBER_OF,
        )
        return [self._serialize(row, links[row.id]) for row in rows]

    @staticmethod
    def _serialize(faction: Faction, links: ResourceTags) -> FactionRead:
        return FactionRead(
            revision=faction.revision,
            updated_at=faction.updated_at,
            id=faction.id,
            campaign_id=faction.campaign_id,
            name=faction.name,
            type=faction.type,
            location=links.relationships.get(RelationshipType.BASED_IN),
            members=links.people,
            description=faction.description,
            tags=links.tags,
        )

    def get(self, faction_id: int) -> Faction:
        faction = self.db.get(Faction, faction_id)
        if (
            faction is None
            or faction.campaign_id != self.context.campaign_id
        ):
            raise HTTPException(status_code=404, detail="Faction not found")
        return faction

    def list(self) -> list[Faction]:
        statement = (
            select(Faction)
            .where(Faction.campaign_id == self.context.campaign_id)
            .order_by(func.lower(Faction.name), Faction.id)
        )
        return self.db.exec(statement).all()

    def _stage_insert(
        self,
        *,
        name: str,
        faction_type: str,
        description: str,
        location: str,
        tags: list[str],
    ) -> Faction:
        faction = Faction(
            campaign_id=self.context.campaign_id,
            name=name,
            type=faction_type,
            description=description,
        )
        self.db.add(faction)
        self.db.flush()
        self.tags.stage_sync_tags(
            ResourceType.FACTION,
            faction.id,
            tags,
        )
        self.tags.stage_sync_relationship(
            ResourceType.FACTION,
            faction.id,
            RelationshipType.BASED_IN,
            ResourceType.LOCATION,
            location,
        )
        self.tags.stage_refresh_references(
            ResourceType.FACTION,
            faction.id,
        )
        self.changes.stage_record(
            ResourceType.FACTION.value,
            faction.id,
            action="created",
            revision=faction.revision,
        )
        return faction

    def stage_create(self, faction_data: FactionData) -> Faction:
        return self._stage_insert(
            name=faction_data.name,
            faction_type=faction_data.type,
            description=faction_data.description,
            location=faction_data.location,
            tags=faction_data.tags,
        )

    def create(self, faction_data: FactionData) -> FactionRead:
        try:
            faction = self.stage_create(faction_data)
            self.db.commit()
            self.db.refresh(faction)
            return self.to_read(faction)
        except Exception:
            self.db.rollback()
            raise

    def stage_update(
        self,
        faction_id: int,
        faction_data: FactionData,
        expected_revision: int | None = None,
    ) -> Faction:
        faction = self.get(faction_id)
        claim_revision(
            self.db,
            faction,
            expected_revision or faction.revision,
            resource_type=ResourceType.FACTION.value,
        )
        previous_name = faction.name
        faction.name = faction_data.name
        faction.type = faction_data.type
        faction.description = faction_data.description
        self.db.add(faction)
        self.db.flush()
        self.tags.stage_sync_tags(
            ResourceType.FACTION,
            faction.id,
            faction_data.tags,
        )
        self.tags.stage_sync_relationship(
            ResourceType.FACTION,
            faction.id,
            RelationshipType.BASED_IN,
            ResourceType.LOCATION,
            faction_data.location,
        )
        self.tags.stage_refresh_references(
            ResourceType.FACTION,
            faction.id,
            previous_labels=[previous_name],
        )
        self.changes.stage_record(
            ResourceType.FACTION.value,
            faction.id,
            action="updated",
            revision=faction.revision,
        )
        return faction

    def update(
        self,
        faction_id: int,
        faction_data: FactionData,
        expected_revision: int | None = None,
    ) -> FactionRead:
        try:
            faction = self.stage_update(
                faction_id,
                faction_data,
                expected_revision,
            )
            self.db.commit()
            self.db.refresh(faction)
            return self.to_read(faction)
        except Exception:
            self.db.rollback()
            raise

    def stage_delete(
        self,
        faction_id: int,
        expected_revision: int | None = None,
    ) -> None:
        faction = self.get(faction_id)
        claim_revision(
            self.db,
            faction,
            expected_revision or faction.revision,
            resource_type=ResourceType.FACTION.value,
        )
        self.tags.stage_handle_resource_deletion(
            ResourceType.FACTION,
            faction.id,
        )
        self.changes.stage_record(
            ResourceType.FACTION.value,
            faction.id,
            action="deleted",
            revision=faction.revision,
        )
        self.db.delete(faction)
        self.db.flush()

    def delete(
        self,
        faction_id: int,
        expected_revision: int | None = None,
    ) -> DeleteResponse:
        try:
            self.stage_delete(faction_id, expected_revision)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        return DeleteResponse(deleted_id=faction_id)

    def to_backup(self, faction: Faction) -> CampaignBackupFaction:
        relationship = self.tags.get_relationship(
            ResourceType.FACTION,
            faction.id,
            RelationshipType.BASED_IN,
        )
        return CampaignBackupFaction(
            backup_id=faction.id,
            name=faction.name,
            type=faction.type,
            location=relationship.label if relationship else "",
            description=faction.description,
            tags=self.tags.list_values(
                ResourceType.FACTION,
                faction.id,
            ),
        )

    def list_backup_entries(self) -> list[CampaignBackupFaction]:
        factions = sorted(
            self.list(),
            key=lambda faction: (
                faction.name.lower(),
                faction.id or 0,
            ),
        )
        return [self.to_backup(faction) for faction in factions]

    def stage_restore(
        self,
        faction_backup: CampaignBackupFaction,
    ) -> Faction:
        return self._stage_insert(
            name=faction_backup.name,
            faction_type=faction_backup.type,
            description=faction_backup.description,
            location=faction_backup.location,
            tags=faction_backup.tags,
        )
