"""Anonymous feedback. The submit endpoint is a plain form on purpose: the assistant cannot submit it, because a chat thread belongs to a user and would not be anonymous."""
from typing import Any

from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.feedback import service
from hr_agent.modules.feedback.schemas import SubmitFeedback

router = APIRouter(prefix="/api/v1/feedback", tags=["feedback"])
Out = dict[str, Any]


@router.post("", response_model=Out)
async def submit(body: SubmitFeedback, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.submit(ctx, body.topic, body.rating, body.comment)


@router.get("/summary", response_model=Out)
async def summary(months: int = 6, department_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.summary(ctx, months=months, department_code=department_code)
