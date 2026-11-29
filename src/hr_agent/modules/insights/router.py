"""Forecast and policy-conflict endpoints (HR only)."""
from typing import Any

from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.insights import service

router = APIRouter(prefix="/api/v1/insights", tags=["insights"])
Out = dict[str, Any]


@router.get("/forecast/headcount", response_model=Out)
async def headcount(months: int = 6, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.forecast_headcount(ctx, months)


@router.get("/policy-conflicts", response_model=Out)
async def policy_conflicts(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.find_conflicts(ctx)
