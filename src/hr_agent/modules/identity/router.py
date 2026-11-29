"""Sign-in helpers. Production identity comes from the OIDC provider; the dev token route exists only when ALLOW_DEV_LOGIN is set."""
from fastapi import APIRouter, Depends, HTTPException

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.core.auth import issue_token
from hr_agent.core.config import settings
from hr_agent.modules.identity.schemas import DevLogin, MeOut, TokenOut

router = APIRouter(prefix="/api/v1", tags=["identity"])


@router.post("/auth/dev-token", response_model=TokenOut)
async def dev_token(body: DevLogin):
    if not settings.ALLOW_DEV_LOGIN or not settings.JWT_SECRET:
        raise HTTPException(404)
    return TokenOut(access_token=issue_token(body.email), token_type="bearer")


@router.get("/me", response_model=MeOut)
async def me(ctx: HRRequestContext = Depends(current_ctx)):
    return MeOut(user_id=ctx.user_id, employee_id=ctx.employee_id, role=ctx.role, email=ctx.email)
