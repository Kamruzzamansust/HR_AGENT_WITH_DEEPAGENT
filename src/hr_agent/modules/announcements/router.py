from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.announcements import service
from hr_agent.modules.announcements.schemas import AnnouncementIn, AnnouncementOut, Drafted, DraftRow

router = APIRouter(prefix="/api/v1", tags=["announcements"])


@router.get("/announcements", response_model=list[AnnouncementOut])
async def announcements(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_published(ctx)


@router.post("/announcements", status_code=201, response_model=AnnouncementOut)
async def publish(body: AnnouncementIn, ctx: HRRequestContext = Depends(current_ctx)):
    """HR manager only: publish directly. Everyone else drafts through the assistant and the HR manager approves."""
    return await service.publish_direct(ctx, body.title, body.body, body.audience)


@router.post("/announcements/drafts", status_code=201, response_model=Drafted)
async def draft(body: AnnouncementIn, ctx: HRRequestContext = Depends(current_ctx)):
    """An HR executive's announcement goes to the HR manager for approval; nothing is sent until it is approved."""
    return await service.draft(ctx, body.title, body.body, body.audience)


@router.get("/announcements/drafts", response_model=list[DraftRow])
async def drafts(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_drafts(ctx)
