from collections import defaultdict

from fastapi import HTTPException, UploadFile
from sqlalchemy import delete, literal, union_all
from sqlmodel import select

from app.authorization.context import CampaignContext
from app.authorization.enums import CampaignCapability
from app.concurrency import claim_revision
from app.file_storage import make_thumbnail, read_image_upload
from app.models.api.maps import MapData, MapRead, MapTarget
from app.models.database import CampaignMap, CharacterProfile, MapImage, MapLink, Person
from app.services.campaign_changes import CampaignChangeService
from app.services.gallery import GalleryService, PARENTS


class MapService:
    def __init__(self, context: CampaignContext):
        self.context = context
        self.campaign_id = context.campaign_id
        self.db = context.db

    def _targets(self, linked: bool, map_id: int | None = None):
        """Resolve current names in one query, even when multiple records share a name."""
        statements = []
        for kind, (model, label, _) in PARENTS.items():
            character = CharacterProfile.person_id.is_not(None) if model is Person else literal(False)
            query = select(
                MapLink.map_id if linked else literal(0), literal(kind), model.id, label, character,
            ).select_from(model).where(model.campaign_id == self.campaign_id)
            if model is Person:
                query = query.outerjoin(CharacterProfile, CharacterProfile.person_id == model.id)
            if linked:
                query = query.join(MapLink, getattr(MapLink, f"{kind}_id") == model.id)
                if map_id is not None:
                    query = query.where(MapLink.map_id == map_id)
            statements.append(query)
        targets = defaultdict(list)
        for owner, kind, target_id, name, character in self.db.execute(union_all(*statements)):
            targets[owner].append(MapTarget(kind=kind, id=target_id, label=name, character=character))
        for entries in targets.values():
            entries.sort(key=lambda item: (item.kind, item.label.casefold(), item.id))
        return targets

    def targets(self) -> list[MapTarget]:
        self.context.require(CampaignCapability.SHARED_RESOURCE_READ)
        return self._targets(False)[0]

    def _get(self, map_id: int) -> CampaignMap:
        item = self.db.get(CampaignMap, map_id)
        if item is None or item.campaign_id != self.campaign_id:
            raise HTTPException(404, "Map not found.")
        return item

    @staticmethod
    def _read(item: CampaignMap, links: list[MapTarget]) -> MapRead:
        return MapRead(
            id=item.id, revision=item.revision, name=item.name, category=item.category,
            description=item.description, tags=item.tags.split(",") if item.tags else [], links=links,
        )

    def list_maps(self) -> list[MapRead]:
        self.context.require(CampaignCapability.SHARED_RESOURCE_READ)
        items = self.db.exec(select(CampaignMap).where(
            CampaignMap.campaign_id == self.campaign_id,
        ).order_by(CampaignMap.name, CampaignMap.id)).all()
        links = self._targets(True)
        return [self._read(item, links[item.id]) for item in items]

    def content(self, map_id: int, thumbnail: bool) -> tuple[bytes, str]:
        self.context.require(CampaignCapability.SHARED_RESOURCE_READ)
        column = MapImage.thumbnail if thumbnail else MapImage.original
        row = self.db.exec(
            select(column, MapImage.media_type).join(CampaignMap).where(
                CampaignMap.id == map_id, CampaignMap.campaign_id == self.campaign_id,
            )
        ).one_or_none()
        if row is None:
            raise HTTPException(404, "Map image not found.")
        return row[0], "image/webp" if thumbnail else row[1]

    def stage_links(self, map_id: int, links: set[tuple[str, int]]) -> None:
        for kind, (model, _, _) in PARENTS.items():
            ids = {target_id for key, target_id in links if key == kind}
            if not ids:
                continue
            found = self.db.exec(select(model.id).where(
                model.campaign_id == self.campaign_id, model.id.in_(ids),
            )).all()
            if set(found) != ids:
                raise HTTPException(422, "A linked entry is unavailable in this campaign.")
            for target_id in ids:
                self.db.add(MapLink(map_id=map_id, **{f"{kind}_id": target_id}))
        self.db.flush()

    def save(
        self, data: MapData, image: UploadFile | None = None, *,
        gallery_id: str | None = None, map_id: int | None = None, revision: int | None = None,
    ) -> MapRead:
        self.context.require(CampaignCapability.SHARED_RESOURCE_WRITE)
        creating = map_id is None
        if creating and bool(image) == bool(gallery_id):
            raise HTTPException(422, "Choose one map image.")
        if not creating and (gallery_id or revision is None):
            raise HTTPException(422, "Expected a map revision and optional replacement file.")
        try:
            links = {(link.kind, link.id) for link in data.links}
            if creating:
                item = CampaignMap(campaign_id=self.campaign_id)
            else:
                item = self._get(map_id)
                claim_revision(self.db, item, revision, resource_type="map")
                self.db.execute(delete(MapLink).where(MapLink.map_id == map_id))
            item.name = data.name
            item.category = data.category
            item.description = data.description
            item.tags = ",".join(data.tags)
            self.db.add(item)
            self.db.flush()
            if gallery_id:
                attachment, kind, target_id = GalleryService(self.context).stage_remove(gallery_id)
                links.add((kind, target_id))
                self.db.add(MapImage(
                    map_id=item.id, media_type=attachment.media_type,
                    original=attachment.original, thumbnail=attachment.thumbnail,
                ))
            elif image:
                original, media_type, _ = read_image_upload(image)
                self.db.merge(MapImage(
                    map_id=item.id, media_type=media_type, original=original,
                    thumbnail=make_thumbnail(original),
                ))
            self.stage_links(item.id, links)
            CampaignChangeService(self.context).stage_record(
                "map", item.id, action="created" if creating else "updated", revision=item.revision,
            )
            result = self._read(item, self._targets(True, item.id)[item.id])
            self.db.commit()
            return result
        except Exception:
            self.db.rollback()
            raise

    def delete(self, map_id: int, revision: int) -> None:
        self.context.require(CampaignCapability.SHARED_RESOURCE_WRITE)
        try:
            item = self._get(map_id)
            claim_revision(self.db, item, revision, resource_type="map")
            self.db.delete(item)
            CampaignChangeService(self.context).stage_record(
                "map", map_id, action="deleted", revision=None,
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
