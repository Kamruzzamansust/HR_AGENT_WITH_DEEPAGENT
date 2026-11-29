"""FastAPI dependencies shared by every router: who is calling, may they chat, rate limits, which agent graph to use."""
import asyncio

import httpx
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import auth, ratelimit
from hr_agent.core.config import settings
from hr_agent.core.rbac import CHAT_ROLES
from hr_agent.modules.employees import service as employees

bearer = HTTPBearer()


async def current_ctx(creds: HTTPAuthorizationCredentials = Depends(bearer)) -> HRRequestContext:
    try:
        email = await asyncio.to_thread(auth.verify, creds.credentials)  # JWKS fetch can block
    except (jwt.PyJWKClientConnectionError, httpx.HTTPError):
        raise HTTPException(503, "Identity provider unreachable")
    except (auth.TokenError, jwt.PyJWTError):
        raise HTTPException(401, "Invalid or expired token")
    row = await employees.identity_by_email(email)
    if not row:
        raise HTTPException(401, "Unknown or inactive user")
    return HRRequestContext(tenant_id=settings.TENANT_ID, user_id=str(row["uid"]), employee_id=row["eid"], role=row["role"], department_id=row["did"], email=row["email"])


def chat_ctx(ctx: HRRequestContext = Depends(current_ctx)) -> HRRequestContext:
    if ctx.role not in CHAT_ROLES:
        raise HTTPException(403, "This role cannot use the HR chat")
    return ctx


async def rate_limited(request: Request, ctx: HRRequestContext = Depends(chat_ctx)) -> HRRequestContext:
    await ratelimit.check(request.app.state.redis, ctx.user_id)
    return ctx


def agent_for(request: Request, ctx: HRRequestContext):
    return request.app.state.agents[ctx.role]
