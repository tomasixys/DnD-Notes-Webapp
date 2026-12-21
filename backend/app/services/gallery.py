from pathlib import Path

from fastapi import HTTPException, UploadFile
from sqlmodel import select

from app.authorization.context import CampaignContext
from app.authorization.enums import CampaignCapability
from app.file_storage import (
    build_campaign_asset_url, build_character_asset_url, make_thumbnail, read_image_upload,
)
from app.models.api.gallery import GalleryEntry, GalleryRead, ImageParent
from app.models.database import (
    CharacterProfile, Episode, Faction, GalleryImage, Location, Person,
)
from app.services.campaign_changes import CampaignChangeService


PARENTS = {
    "session": (Episode, Episode.title, GalleryImage.session_id),
    "person": (Person, Person.name, GalleryImage.person_id),
    "location": (Location, Location.name, GalleryImage.location_id),
    "faction": (Faction, Faction.name, GalleryImage.faction_id),
}


class GalleryService:
    def __init__(self, context: CampaignContext):
        self.context = context
        self.db = context.db
        self.campaign_id = context.campaign_id

    def _parent(self, kind: ImageParent, parent_id: int) -> bool:
        """Check membership before looking up a possible character profile."""
        model = PARENTS[kind][0]
        parent = self.db.get(model, parent_id)
        if parent is None or parent.campaign_id != self.campaign_id:
            raise HTTPException(404, "Image parent not found.")
        return kind == "person" and self.db.get(CharacterProfile, parent_id) is not None

    def _writable(self, character: bool, parent_id: int) -> bool:
        return self.context.can(CampaignCapability.SHARED_RESOURCE_WRITE) and (
            not character or self.context.can_write_character(parent_id)
        )

    def list_images(
        self, kind: ImageParent | None = None, parent_id: int | None = None,
    ) -> GalleryRead:
        self.context.require(CampaignCapability.SHARED_RESOURCE_READ)
        images = []
        can_upload = False
        if kind is not None:
            can_upload = self._writable(self._parent(kind, parent_id), parent_id)
        else:
            campaign = self.context.campaign
            for asset, path, label in (
                ("image", campaign.image_path, "Campaign cover"),
                ("banner", campaign.banner_image_path, "Campaign banner"),
            ):
                if path:
                    images.append(GalleryEntry(
                        url=build_campaign_asset_url(self.campaign_id, asset),
                        caption=label, source=campaign.name,
                    ))

        characters = set()
        if kind in (None, "person"):
            profiles = (
                select(Person.id, Person.name, CharacterProfile.image_path)
                .join(CharacterProfile, CharacterProfile.person_id == Person.id)
                .where(Person.campaign_id == self.campaign_id)
                .order_by(Person.name, Person.id)
            )
            if parent_id is not None:
                profiles = profiles.where(Person.id == parent_id)
            for person_id, name, path in self.db.exec(profiles):
                characters.add(person_id)
                if path:
                    images.append(GalleryEntry(
                        url=build_character_asset_url(self.campaign_id, person_id),
                        caption="Portrait", source=name, parent_type="person",
                        parent_id=person_id, character=True,
                    ))

        # Project metadata only. Neither binary column belongs in the listing.
        entries = []
        for key, (model, title, column) in PARENTS.items():
            if kind and kind != key:
                continue
            query = (
                select(GalleryImage.created_at, GalleryImage.id, GalleryImage.caption, column, title)
                .join_from(GalleryImage, model, column == model.id)
                .where(GalleryImage.campaign_id == self.campaign_id, model.campaign_id == self.campaign_id)
            )
            if parent_id is not None:
                query = query.where(column == parent_id)
            for created, image_id, caption, resource_id, name in self.db.exec(query):
                character = key == "person" and resource_id in characters
                entries.append((created, image_id, GalleryEntry(
                    url=f"campaigns/{self.campaign_id}/gallery/{image_id}",
                    caption=caption, source=name, parent_type=key, parent_id=resource_id,
                    character=character, can_delete=self._writable(character, resource_id),
                )))
        images.extend(entry for _, _, entry in sorted(entries, reverse=True))
        return GalleryRead(images=images, can_upload=can_upload)

    def content(self, image_id: str, thumbnail: bool) -> tuple[bytes, str]:
        self.context.require(CampaignCapability.SHARED_RESOURCE_READ)
        column = GalleryImage.thumbnail if thumbnail else GalleryImage.original
        row = self.db.exec(select(column, GalleryImage.media_type).where(
            GalleryImage.id == image_id, GalleryImage.campaign_id == self.campaign_id,
        )).one_or_none()
        if row is None:
            raise HTTPException(404, "Image not found.")
        return row[0], "image/webp" if thumbnail else row[1]

    def upload(self, kind: ImageParent, parent_id: int, image: UploadFile, caption: str):
        self.context.require(CampaignCapability.SHARED_RESOURCE_WRITE)
        if self._parent(kind, parent_id):
            self.context.require_character_write(parent_id)
        data, media_type, _ = read_image_upload(image)
        attachment = GalleryImage(
            campaign_id=self.campaign_id, **{f"{kind}_id": parent_id},
            caption=caption.strip() or Path(image.filename).stem,
            media_type=media_type, original=data, thumbnail=make_thumbnail(data),
        )
        self.db.add(attachment)
        self._commit(parent_id, "created")

    def delete(self, image_id: str):
        self.context.require(CampaignCapability.SHARED_RESOURCE_WRITE)
        image = self.db.exec(select(GalleryImage).where(
            GalleryImage.id == image_id, GalleryImage.campaign_id == self.campaign_id,
        )).one_or_none()
        if image is None:
            raise HTTPException(404, "Image not found.")
        for kind in PARENTS:
            parent_id = getattr(image, f"{kind}_id")
            if parent_id is not None:
                if self._parent(kind, parent_id):
                    self.context.require_character_write(parent_id)
                self.db.delete(image)
                self._commit(parent_id, "deleted")
                return

    def _commit(self, parent_id: int, action: str):
        try:
            CampaignChangeService(self.context).stage_record(
                "gallery", parent_id, action=action, revision=None,
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
