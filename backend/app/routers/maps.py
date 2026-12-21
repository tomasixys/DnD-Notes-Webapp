from fastapi import APIRouter, Depends, Form, HTTPException, Query, Response, UploadFile
from pydantic import ValidationError

from app.authorization.context import CampaignContext
from app.authorization.dependencies import get_shared_read_context, get_shared_write_context
from app.models.api import DeleteResponse
from app.models.api.maps import MapData, MapRead, MapTarget
from app.routers.assets import IMAGE_RESPONSE, PRIVATE_ASSET_HEADERS
from app.services.maps import MapService


router = APIRouter(prefix="/api/campaigns/{campaign_id}/maps", tags=["maps"])


def map_details(details: str = Form(...)) -> MapData:
    try:
        return MapData.model_validate_json(details)
    except ValidationError as error:
        raise HTTPException(422, "Invalid map details. Check the name, category and links.") from error


@router.get("")
def list_maps(context: CampaignContext = Depends(get_shared_read_context)) -> list[MapRead]:
    return MapService(context).list_maps()


@router.get("/targets")
def targets(context: CampaignContext = Depends(get_shared_read_context)) -> list[MapTarget]:
    return MapService(context).targets()


@router.get("/{map_id}/image", responses=IMAGE_RESPONSE, response_class=Response)
def map_image(
    map_id: int, thumbnail: bool = False,
    context: CampaignContext = Depends(get_shared_read_context),
) -> Response:
    data, media_type = MapService(context).content(map_id, thumbnail)
    return Response(data, media_type=media_type, headers=PRIVATE_ASSET_HEADERS)


@router.post("", status_code=201)
def create_map(
    data: MapData = Depends(map_details), image: UploadFile | None = None,
    gallery_id: str | None = Form(None),
    context: CampaignContext = Depends(get_shared_write_context),
) -> MapRead:
    return MapService(context).save(data, image, gallery_id=gallery_id)


@router.put("/{map_id}")
def update_map(
    map_id: int, data: MapData = Depends(map_details), image: UploadFile | None = None,
    expected_revision: int = Query(..., ge=1),
    context: CampaignContext = Depends(get_shared_write_context),
) -> MapRead:
    return MapService(context).save(data, image, map_id=map_id, revision=expected_revision)


@router.delete("/{map_id}")
def delete_map(
    map_id: int, expected_revision: int = Query(..., ge=1),
    context: CampaignContext = Depends(get_shared_write_context),
) -> DeleteResponse:
    MapService(context).delete(map_id, expected_revision)
    return DeleteResponse(deleted_id=map_id)
