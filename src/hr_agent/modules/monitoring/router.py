"""Monitor, compliance and anomaly findings for HR. Reads and acknowledgements are authorised and audited in the service; nothing here decides anything about a person."""
from typing import Any

from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.monitoring import service
from hr_agent.modules.monitoring.schemas import Acknowledge

router = APIRouter(prefix="/api/v1/monitoring", tags=["monitoring"])
Out = dict[str, Any]


@router.get("/overview", response_model=list[Out])
async def overview(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.overview(ctx)


@router.get("/findings", response_model=list[Out])
async def findings(monitor: str | None = None, status: str = "open", employee_code: str | None = None, limit: int = 100, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_findings(ctx, monitor=monitor, status=status, employee_code=employee_code, limit=limit)


@router.post("/findings/{finding_id}/acknowledge", response_model=Out)
async def acknowledge(finding_id: int, body: Acknowledge, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.acknowledge(ctx, finding_id, body.note)


@router.post("/run/{monitor:path}", response_model=Out)
async def run(monitor: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.run_now(ctx, monitor)
