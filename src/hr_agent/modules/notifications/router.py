from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.notifications import service
from hr_agent.modules.notifications.schemas import MarkRead, NotificationOut, ReadOut

router = APIRouter(prefix="/api/v1", tags=["notifications"])


@router.get("/notifications", response_model=list[NotificationOut])
async def notifications(unread_only: bool = False, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_mine(ctx, unread_only=unread_only)


@router.post("/notifications/read", response_model=ReadOut)
async def mark_read(body: MarkRead, ctx: HRRequestContext = Depends(current_ctx)):
    return ReadOut(marked=await service.mark_read(ctx, body.ids))
