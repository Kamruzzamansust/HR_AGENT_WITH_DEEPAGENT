"""Sign-in helpers. Production identity comes from the OIDC provider; the dev token route exists only when ALLOW_DEV_LOGIN is set."""
import asyncio

import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.core import auth, db, ratelimit
from hr_agent.core.auth import issue_token
from hr_agent.core.config import settings
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.employees import service as employees
from hr_agent.modules.identity import service
from hr_agent.modules.identity.schemas import AuthConfig, DevLogin, MeOut, OidcCallback, OidcConfig, TokenOut

router = APIRouter(prefix="/api/v1", tags=["identity"])
_NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}  # token responses (RFC 6749 section 5.1)
SIGNIN_PER_MIN, SIGNIN_PER_DAY = 30, 3000  # per client IP; generous because an office shares one address


@router.get("/auth/config", response_model=AuthConfig)
async def auth_config():
    """What the sign-in page offers. Public: it holds no secret (the client secret, if any, never leaves the server)."""
    oidc = None
    if settings.OIDC_ISSUER and settings.OIDC_CLIENT_ID and settings.OIDC_REDIRECT_URI:
        try:
            endpoint = (await asyncio.to_thread(auth.discovery))["authorization_endpoint"]
        except (httpx.HTTPError, KeyError, auth.TokenError):
            raise HTTPException(503, "Identity provider unreachable")
        oidc = OidcConfig(authorization_endpoint=endpoint, client_id=settings.OIDC_CLIENT_ID, redirect_uri=settings.OIDC_REDIRECT_URI, scope=settings.OIDC_SCOPES)
    return AuthConfig(dev_login=bool(settings.ALLOW_DEV_LOGIN and settings.JWT_SECRET), oidc=oidc)


@router.post("/auth/oidc/token", response_model=TokenOut)
async def oidc_token(body: OidcCallback, request: Request, response: Response):
    """Finish company sign-in: the code from the IdP redirect is exchanged on the server; the verified ID token becomes the bearer token."""
    response.headers.update(_NO_STORE)
    await ratelimit.check(request.app.state.redis, f"signin:{request.client.host if request.client else 'unknown'}", SIGNIN_PER_MIN, SIGNIN_PER_DAY)
    try:
        token, email = await asyncio.to_thread(auth.exchange_code, body.code, body.code_verifier, body.nonce)
    except httpx.HTTPError:
        raise HTTPException(503, "Identity provider unreachable")
    except (auth.TokenError, jwt.PyJWTError):
        raise HTTPException(401, "Sign-in failed. Try again.")
    who = await employees.identity_by_email(email)
    async with db.session() as s, s.begin():
        s.add(AuditEvent(actor_id=who["uid"] if who else None, role=who["role"] if who else None, action="auth.sign_in", target=None,
                         status="ok" if who else "denied", meta={"method": "oidc"}))
    if not who:
        raise HTTPException(403, "Your company account has no active login in the HR system. Ask HR.")
    return TokenOut(access_token=token, token_type="bearer")


@router.post("/auth/dev-token", response_model=TokenOut)
async def dev_token(body: DevLogin, response: Response):
    response.headers.update(_NO_STORE)
    if not settings.ALLOW_DEV_LOGIN or not settings.JWT_SECRET:
        raise HTTPException(404)
    return TokenOut(access_token=issue_token(body.email), token_type="bearer")


@router.get("/me", response_model=MeOut)
async def me(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.me(ctx)
