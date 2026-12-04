"""Monitor, compliance and anomaly findings for HR. Reads and acknowledgements are authorised and audited in the service; nothing here decides anything about a person."""
from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.monitoring import service
from hr_agent.modules.monitoring.schemas import Acknowledge, Acknowledged, Finding, MonitorRow, RunResult

router = APIRouter(prefix="/api/v1/monitoring", tags=["monitoring"])


@router.get("/overview", response_model=list[MonitorRow])
async def overview(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.overview(ctx)


@router.get("/findings", response_model=list[Finding])
async def findings(monitor: str | None = None, status: str = "open", employee_code: str | None = None, limit: int = 100, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_findings(ctx, monitor=monitor, status=status, employee_code=employee_code, limit=limit)


@router.post("/findings/{finding_id}/acknowledge", response_model=Acknowledged)
async def acknowledge(finding_id: int, body: Acknowledge, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.acknowledge(ctx, finding_id, body.note)


@router.post("/run/{monitor:path}", response_model=RunResult)
async def run(monitor: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.run_now(ctx, monitor)
