from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.announcements import service
from hr_agent.modules.announcements.schemas import AnnouncementIn, AnnouncementOut

router = APIRouter(prefix="/api/v1", tags=["announcements"])


@router.get("/announcements", response_model=list[AnnouncementOut])
async def announcements(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_published(ctx)


@router.post("/announcements", status_code=201, response_model=AnnouncementOut)
async def publish(body: AnnouncementIn, ctx: HRRequestContext = Depends(current_ctx)):
    """HR manager only: publish directly. Everyone else drafts through the assistant and the HR manager approves."""
    return await service.publish_direct(ctx, body.title, body.body, body.audience)
