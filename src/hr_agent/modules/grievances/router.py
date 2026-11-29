"""Grievance endpoints. Intake records a category only; officers acknowledge and move cases along. Access is enforced in the service and by row-level security."""
from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.grievances import service
from hr_agent.modules.grievances.schemas import CaseOut, RegisteredOut, RegisterRequest, StatusRequest

router = APIRouter(prefix="/api/v1", tags=["grievances"])


@router.post("/grievances", status_code=201, response_model=RegisteredOut)
async def register(body: RegisterRequest, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.register(ctx, body.category)


@router.get("/grievances/mine", response_model=list[CaseOut])
async def mine(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.my_cases(ctx)


@router.get("/grievances", response_model=list[CaseOut])
async def cases(status: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.list_cases(ctx, status=status)


@router.post("/grievances/{case_code}/acknowledge")
async def acknowledge(case_code: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.acknowledge(ctx, case_code)


@router.post("/grievances/{case_code}/status")
async def status(case_code: str, body: StatusRequest, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.set_status(ctx, case_code, body.status)
