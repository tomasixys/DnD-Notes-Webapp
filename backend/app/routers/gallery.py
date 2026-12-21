from fastapi import APIRouter, Depends, Form, Response, UploadFile

from app.authorization.context import CampaignContext
from app.authorization.dependencies import get_shared_read_context, get_shared_write_context
from app.models.api.gallery import GalleryDeleteResponse, GalleryRead, ImageParent
from app.routers.assets import IMAGE_RESPONSE, PRIVATE_ASSET_HEADERS
from app.services.gallery import GalleryService


router = APIRouter(prefix="/api/campaigns/{campaign_id}/gallery", tags=["gallery"])


@router.get("")
def gallery(context: CampaignContext = Depends(get_shared_read_context)) -> GalleryRead:
    return GalleryService(context).list_images()


@router.get("/{kind}/{parent_id}")
def resource_images(
    kind: ImageParent, parent_id: int,
    context: CampaignContext = Depends(get_shared_read_context),
) -> GalleryRead:
    return GalleryService(context).list_images(kind, parent_id)


@router.post("/{kind}/{parent_id}", status_code=201)
def upload_image(
    kind: ImageParent, parent_id: int, image: UploadFile,
    caption: str = Form("", max_length=180),
    context: CampaignContext = Depends(get_shared_write_context),
) -> GalleryRead:
    service = GalleryService(context)
    service.upload(kind, parent_id, image, caption)
    return service.list_images(kind, parent_id)


@router.get("/{image_id}", responses=IMAGE_RESPONSE, response_class=Response)
def read_image(
    image_id: str, thumbnail: bool = False,
    context: CampaignContext = Depends(get_shared_read_context),
) -> Response:
    data, media_type = GalleryService(context).content(image_id, thumbnail)
    return Response(data, media_type=media_type, headers=PRIVATE_ASSET_HEADERS)


@router.delete("/{image_id}")
def delete_image(
    image_id: str, context: CampaignContext = Depends(get_shared_write_context),
) -> GalleryDeleteResponse:
    GalleryService(context).delete(image_id)
    return GalleryDeleteResponse(deleted_id=image_id)
