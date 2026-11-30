from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import rate_limited
from hr_agent.modules.voice import service
from hr_agent.modules.voice.schemas import VoiceToken

router = APIRouter(prefix="/api/v1/voice", tags=["voice"])


@router.post("/token", response_model=VoiceToken)
async def voice_token(ctx: HRRequestContext = Depends(rate_limited)):
    return await service.start_session(ctx)
