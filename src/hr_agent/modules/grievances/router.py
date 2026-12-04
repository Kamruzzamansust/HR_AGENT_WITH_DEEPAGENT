"""Grievance endpoints. Intake records a category only; officers acknowledge and move cases along. Access is enforced in the service and by row-level security."""
from fastapi import APIRouter, Depends, Response

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.grievances import service
from hr_agent.modules.grievances.schemas import CaseFile, CaseOut, CaseStep, NoteIn, Officer, ReassignIn, RegisteredOut, RegisterRequest, StatusRequest

router = APIRouter(prefix="/api/v1", tags=["grievances"])


@router.post("/grievances", status_code=201, response_model=RegisteredOut)
async def register(body: RegisterRequest, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.register(ctx, body.category)


@router.get("/grievances/mine", response_model=list[CaseOut])
async def mine(response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers["Cache-Control"] = "no-store"
    return await service.my_cases(ctx)


@router.get("/grievances", response_model=list[CaseOut])
async def cases(response: Response, status: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    response.headers["Cache-Control"] = "no-store"
    return await service.list_cases(ctx, status=status)


@router.post("/grievances/{case_code}/acknowledge", response_model=CaseStep)
async def acknowledge(case_code: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.acknowledge(ctx, case_code)


@router.post("/grievances/{case_code}/status", response_model=CaseStep)
async def status(case_code: str, body: StatusRequest, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.set_status(ctx, case_code, body.status)


@router.get("/grievances/officers", response_model=list[Officer])
async def officers(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.officers(ctx)


@router.get("/grievances/{case_code}", response_model=CaseFile)
async def case_file(case_code: str, response: Response, ctx: HRRequestContext = Depends(current_ctx)):
    """The officer's case file. Confidential: the assigned officer and the HR manager only; every read is audited."""
    response.headers["Cache-Control"] = "no-store"
    return await service.case_file(ctx, case_code)


@router.post("/grievances/{case_code}/notes", status_code=201, response_model=CaseStep)
async def add_note(case_code: str, body: NoteIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.add_note(ctx, case_code, body.body)


@router.post("/grievances/{case_code}/assign", response_model=CaseStep)
async def reassign(case_code: str, body: ReassignIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.reassign(ctx, case_code, body.officer_code)
