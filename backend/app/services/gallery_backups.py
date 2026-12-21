from pathlib import PurePosixPath
from zipfile import ZipFile

from fastapi import HTTPException
from sqlmodel import select

from app.authorization.context import CampaignContext
from app.file_storage import IMAGE_FORMATS, inspect_image_bytes, make_thumbnail, read_archive_member
from app.models.api.backup import CampaignBackupImage
from app.models.database import GalleryImage
from app.services.gallery import PARENTS


def export_gallery(context: CampaignContext, archive: ZipFile) -> list[CampaignBackupImage]:
    images = []
    extensions = dict(IMAGE_FORMATS.values())
    statement = (
        select(GalleryImage)
        .where(GalleryImage.campaign_id == context.campaign_id)
        .order_by(GalleryImage.created_at, GalleryImage.id)
        .execution_options(yield_per=1)
    )
    for image in context.db.exec(statement):
        kind = next(key for key in PARENTS if getattr(image, f"{key}_id") is not None)
        path = f"assets/gallery/{image.id}{extensions[image.media_type]}"
        archive.writestr(path, image.original)
        images.append(CampaignBackupImage(
            parent_type=kind, parent_id=getattr(image, f"{kind}_id"),
            caption=image.caption, path=path,
        ))
    return images


def restore_gallery(
    context: CampaignContext,
    archive: ZipFile,
    images: list[CampaignBackupImage],
    parent_ids: dict[str, dict[int, int]],
) -> None:
    seen = set()
    for entry in images:
        parent_id = parent_ids[entry.parent_type].get(entry.parent_id)
        if (not parent_id or entry.path in seen or str(PurePosixPath(entry.path)) != entry.path
                or not entry.path.startswith("assets/gallery/")):
            raise HTTPException(400, "Invalid gallery image reference.")
        seen.add(entry.path)
        data = read_archive_member(archive, entry.path)
        media_type, _ = inspect_image_bytes(data)
        context.db.add(GalleryImage(
            campaign_id=context.campaign_id, **{f"{entry.parent_type}_id": parent_id},
            caption=entry.caption, media_type=media_type, original=data,
            thumbnail=make_thumbnail(data),
        ))
        context.db.flush()
