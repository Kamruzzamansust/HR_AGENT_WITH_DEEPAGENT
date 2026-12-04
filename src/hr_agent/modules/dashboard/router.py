from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.dashboard import service
from hr_agent.modules.dashboard.schemas import Card

router = APIRouter(prefix="/api/v1", tags=["dashboard"])


@router.get("/dashboard", response_model=list[Card])
async def dashboard(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.cards(ctx)
