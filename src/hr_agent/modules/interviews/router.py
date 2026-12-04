from fastapi import APIRouter, Depends, Request

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.core import ratelimit
from hr_agent.modules.interviews import service
from hr_agent.modules.interviews.schemas import CodeIn, InfoOut, JoinIn, JoinOut, TranscriptOut

router = APIRouter(prefix="/api/v1/interviews", tags=["interviews"])


async def _limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    await ratelimit.check(request.app.state.redis, f"interview:{ip}")  # the candidate has no login: limit by address


@router.post("/info", response_model=InfoOut, dependencies=[Depends(_limit)])
async def info(body: CodeIn):
    return await service.info(body.code)


@router.post("/join", response_model=JoinOut, dependencies=[Depends(_limit)])
async def join(body: JoinIn):
    return await service.join(body.code, body.consent, body.language)


@router.get("/{interview_id}/transcript", response_model=TranscriptOut)
async def transcript(interview_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.transcript(ctx, interview_id)
