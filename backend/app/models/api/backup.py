from datetime import datetime

from sqlmodel import Field, SQLModel

from app.models.api.gallery import ImageParent
from app.models.api.maps import MapData
from app.models.enums import (
    InventoryAccessRole,
    ItemCategory,
    ItemRarity,
)
from app.authorization.enums import ResourceVisibility

CAMPAIGN_BACKUP_SCHEMA_VERSION = 7


class CampaignBackupCampaign(SQLModel):
    name: str
    player_character: str = ""
    description: str = ""
    image_archive_path: str = ""
    banner_archive_path: str = ""
    active_character_person_backup_id: int | None = None


class CampaignBackupEpisode(SQLModel):
    backup_id: int | None = None
    date: str
    title: str
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    rolls: list[int] = Field(default_factory=list)


class CampaignBackupPerson(SQLModel):
    backup_id: int | None = None
    name: str
    role: str = ""
    faction: str = ""
    location: str = ""
    description: str = ""
    tags: list[str] = Field(default_factory=list)


class CampaignBackupCharacterNote(SQLModel):
    title: str
    content: str = ""
    tags: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    visibility: ResourceVisibility = ResourceVisibility.CAMPAIGN


class CampaignBackupLegacyCharacterEntry(CampaignBackupCharacterNote):
    entry_type: str


class CampaignBackupCharacter(SQLModel):
    person_backup_id: int
    short_bio: str = ""
    appearance: str = ""
    image_archive_path: str = ""
    notes: list[CampaignBackupCharacterNote] = Field(default_factory=list)
    backstory_notes: list[CampaignBackupCharacterNote] = Field(default_factory=list)
    entries: list[CampaignBackupLegacyCharacterEntry] = Field(
        default_factory=list
    )


class CampaignBackupLocation(SQLModel):
    backup_id: int | None = None
    name: str
    type: str = ""
    parent_location: str = ""
    description: str = ""
    tags: list[str] = Field(default_factory=list)


class CampaignBackupFaction(SQLModel):
    backup_id: int | None = None
    name: str
    type: str = ""
    location: str = ""
    description: str = ""
    tags: list[str] = Field(default_factory=list)


class CampaignBackupPurse(SQLModel):
    cp: int = Field(default=0, ge=0)
    sp: int = Field(default=0, ge=0)
    ep: int = Field(default=0, ge=0)
    gp: int = Field(default=0, ge=0)
    pp: int = Field(default=0, ge=0)


class CampaignBackupInventoryMember(SQLModel):
    person_backup_id: int
    role: InventoryAccessRole


class CampaignBackupInventoryItem(SQLModel):
    name: str
    description: str = ""
    category: ItemCategory
    rarity: ItemRarity | None = None
    quantity: int = Field(default=1, gt=0)
    unit_value_cp: int | None = Field(default=None, ge=0)


class CampaignBackupInventory(SQLModel):
    name: str
    description: str = ""
    purse: CampaignBackupPurse = Field(default_factory=CampaignBackupPurse)
    members: list[CampaignBackupInventoryMember] = Field(default_factory=list)
    items: list[CampaignBackupInventoryItem] = Field(default_factory=list)


class CampaignBackupImage(SQLModel):
    parent_type: ImageParent
    parent_id: int
    caption: str = Field(max_length=255)
    path: str


class CampaignBackupMap(MapData):
    path: str


class CampaignBackup(SQLModel):
    maps: list[CampaignBackupMap] = Field(default_factory=list)
    gallery: list[CampaignBackupImage] = Field(default_factory=list)
    schema_version: int = CAMPAIGN_BACKUP_SCHEMA_VERSION
    access_filtered: bool = False
    campaign: CampaignBackupCampaign
    # Keep the serialized key for backup-schema compatibility.
    sessions: list[CampaignBackupEpisode] = Field(default_factory=list)
    people: list[CampaignBackupPerson] = Field(default_factory=list)
    locations: list[CampaignBackupLocation] = Field(default_factory=list)
    factions: list[CampaignBackupFaction] = Field(default_factory=list)
    characters: list[CampaignBackupCharacter] = Field(default_factory=list)
    inventories: list[CampaignBackupInventory] = Field(default_factory=list)
