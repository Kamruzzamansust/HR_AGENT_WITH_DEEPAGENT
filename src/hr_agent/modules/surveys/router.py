"""Anonymous engagement surveys: HR writes, opens and reads closed results; everyone answers once. Thin: one service call each."""
from fastapi import APIRouter, Depends, Response

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.surveys import service
from hr_agent.modules.surveys.schemas import AnswersIn, SurveyIn, SurveyOut

router = APIRouter(prefix="/api/v1", tags=["surveys"])


@router.post("/surveys", response_model=SurveyOut, status_code=201)
async def create(body: SurveyIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.create(ctx, body.title, body.intro, [q.model_dump() for q in body.questions], body.closes_on)


@router.get("/surveys", response_model=list[SurveyOut])
async def listing(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.listing(ctx)


@router.get("/surveys/open", response_model=list[SurveyOut])
async def open_for_me(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.open_for_me(ctx)


@router.post("/surveys/{sid}/open")
async def open_survey(sid: int, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.open_survey(ctx, sid)


@router.post("/surveys/{sid}/close")
async def close_survey(sid: int, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.close_survey(ctx, sid)


@router.post("/surveys/{sid}/respond")
async def respond(sid: int, body: AnswersIn, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    return await service.respond(ctx, sid, body.answers)


@router.get("/surveys/{sid}/results")
async def results(sid: int, response: Response, ctx: HRRequestContext = Depends(current_ctx)) -> dict:
    response.headers["Cache-Control"] = "no-store"
    return await service.results(ctx, sid)
