from pathlib import PurePosixPath
from zipfile import ZipFile

from fastapi import HTTPException
from sqlmodel import select

from app.authorization.context import CampaignContext
from app.file_storage import IMAGE_FORMATS, inspect_image_bytes, make_thumbnail, read_archive_member
from app.models.api.backup import CampaignBackupMap
from app.models.api.maps import MapReference
from app.models.database import CampaignMap, MapImage
from app.services.maps import MapService


def export_maps(context: CampaignContext, archive: ZipFile) -> list[CampaignBackupMap]:
    items = {item.id: item for item in MapService(context).list_maps()}
    extensions = dict(IMAGE_FORMATS.values())
    statement = (
        select(MapImage.map_id, MapImage.original, MapImage.media_type)
        .join(CampaignMap).where(CampaignMap.campaign_id == context.campaign_id)
        .order_by(MapImage.map_id).execution_options(yield_per=1)
    )
    result = []
    for map_id, original, media_type in context.db.exec(statement):
        item = items[map_id]
        path = f"assets/maps/{map_id}{extensions[media_type]}"
        archive.writestr(path, original)
        result.append(CampaignBackupMap(
            name=item.name, category=item.category, description=item.description,
            tags=item.tags, path=path,
            links=[MapReference(kind=link.kind, id=link.id) for link in item.links],
        ))
    return result


def restore_maps(
    context: CampaignContext, archive: ZipFile, maps: list[CampaignBackupMap],
    parent_ids: dict[str, dict[int, int]],
) -> None:
    seen = set()
    service = MapService(context)
    for entry in maps:
        path = PurePosixPath(entry.path)
        if path.parent != PurePosixPath("assets/maps") or path in seen:
            raise HTTPException(400, "Invalid map image reference.")
        seen.add(path)
        links = set()
        for link in entry.links:
            target_id = parent_ids[link.kind].get(link.id)
            if target_id is None:
                raise HTTPException(400, "Missing map link target.")
            links.add((link.kind, target_id))
        original = read_archive_member(archive, entry.path)
        media_type, _ = inspect_image_bytes(original)
        item = CampaignMap(
            campaign_id=context.campaign_id, name=entry.name, category=entry.category,
            description=entry.description, tags=",".join(entry.tags),
        )
        context.db.add(item)
        context.db.flush()
        context.db.add(MapImage(
            map_id=item.id, media_type=media_type, original=original, thumbnail=make_thumbnail(original),
        ))
        service.stage_links(item.id, links)
