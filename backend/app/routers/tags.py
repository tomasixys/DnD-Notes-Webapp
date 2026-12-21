from fastapi import APIRouter, Depends

from app.authorization.context import CampaignContext
from app.authorization.dependencies import get_shared_read_context
from app.models.api.tag import ResourceLinks, TagSuggestion
from app.models.enums import ResourceType
from app.services.tags import TagService

router = APIRouter(prefix="/api/campaigns/{campaign_id}/tags", tags=["tags"])


@router.get("/suggestions")
def tag_suggestions(
    context: CampaignContext = Depends(get_shared_read_context),
) -> list[TagSuggestion]:
    return TagService(context).suggestions()


@router.get("/{kind}/{resource_id}/links")
def resource_links(
    kind: ResourceType,
    resource_id: int,
    context: CampaignContext = Depends(get_shared_read_context),
) -> ResourceLinks:
    return TagService(context).links(kind, resource_id)
