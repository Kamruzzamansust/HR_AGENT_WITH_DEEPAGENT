"""Anonymous feedback. The submit endpoint is a plain form on purpose: the assistant cannot submit it, because a chat thread belongs to a user and would not be anonymous."""
from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.feedback import service
from hr_agent.modules.feedback.schemas import Received, SubmitFeedback, Summary

router = APIRouter(prefix="/api/v1/feedback", tags=["feedback"])


@router.post("", response_model=Received)
async def submit(body: SubmitFeedback, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.submit(ctx, body.topic, body.rating, body.comment)


@router.get("/summary", response_model=Summary)
async def summary(months: int = 6, department_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.summary(ctx, months=months, department_code=department_code)
