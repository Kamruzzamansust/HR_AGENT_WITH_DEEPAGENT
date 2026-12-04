"""Forecast and policy-conflict endpoints (HR only)."""
from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.insights import service
from hr_agent.modules.insights.schemas import Conflicts, Forecast

router = APIRouter(prefix="/api/v1/insights", tags=["insights"])


@router.get("/forecast/headcount", response_model=Forecast)
async def headcount(months: int = 6, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.forecast_headcount(ctx, months)


@router.get("/policy-conflicts", response_model=Conflicts)
async def policy_conflicts(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.find_conflicts(ctx)
