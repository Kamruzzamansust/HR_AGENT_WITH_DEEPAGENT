"""Recruitment endpoints for people (the HR dashboard). The assistant uses the same services through its own tools."""
from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.recruitment import service
from hr_agent.modules.recruitment.schemas import ApplicationDetail, ApplicationRow, BatchStatus, ScreeningStarted, Shortlist, ShortlistOut

router = APIRouter(prefix="/api/v1", tags=["recruitment"])


@router.post("/vacancies/{code}/screening", status_code=202, response_model=ScreeningStarted)
async def start_screening(code: str, ctx: HRRequestContext = Depends(current_ctx)):
    """Queue CV screening for every application of a vacancy. Poll /screening/batches/{id}."""
    return await service.start_screening(ctx, code)


@router.get("/screening/batches/{batch_id}", response_model=BatchStatus)
async def screening_status(batch_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.batch_status(ctx, batch_id)


@router.get("/applications", response_model=list[ApplicationRow])
async def applications(vacancy: str | None = None, min_score: int | None = None, status: str | None = None, skill: str | None = None, limit: int = 25,
                       ctx: HRRequestContext = Depends(current_ctx)):
    return await service.search(ctx, vacancy=vacancy, min_score=min_score, status=status, skill=skill, limit=limit)


@router.get("/applications/{ref}", response_model=ApplicationDetail)
async def application_detail(ref: str, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.get_application(ctx, ref)


@router.post("/applications/{ref}/shortlist", response_model=ShortlistOut)
async def shortlist(ref: str, body: Shortlist, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.shortlist(ctx, ref, body.shortlisted)
