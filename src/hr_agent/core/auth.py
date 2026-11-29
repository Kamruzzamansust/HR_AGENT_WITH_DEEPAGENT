"""Bearer-token verification. Two separate paths, each with a pinned algorithm and key:
 - dev tokens (HS256, shared secret): only when ALLOW_DEV_LOGIN is on
 - OIDC tokens (RS256/ES256, IdP public keys from JWKS): when OIDC_ISSUER is configured
The token's `iss` only *routes* to a path; it is never trusted for validity (the signature check decides).
The frontend runs the IdP login (authorization-code + PKCE) and sends the ID/access token as a Bearer token.
"""
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import httpx
import jwt
from jwt import PyJWKClient

from hr_agent.core.config import settings

DEV_ISSUER = "hr-agent-dev"


class TokenError(Exception):
    pass


def issue_token(email: str, minutes: int = 60) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": email, "iss": DEV_ISSUER, "iat": now, "exp": now + timedelta(minutes=minutes)}, settings.JWT_SECRET, algorithm="HS256")


@lru_cache(maxsize=1)
def _jwks_client() -> PyJWKClient:
    url = settings.OIDC_JWKS_URL or httpx.get(f"{settings.OIDC_ISSUER.rstrip('/')}/.well-known/openid-configuration", timeout=10).json()["jwks_uri"]
    return PyJWKClient(url, cache_keys=True)


def _signing_key(token: str):
    return _jwks_client().get_signing_key_from_jwt(token).key


def verify(token: str) -> str:
    """Return the caller's lowercase email, or raise TokenError / jwt.PyJWTError."""
    iss = jwt.decode(token, options={"verify_signature": False}).get("iss")
    if iss == DEV_ISSUER:
        if not (settings.ALLOW_DEV_LOGIN and settings.JWT_SECRET):
            raise TokenError("dev tokens are disabled")
        claims = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"], issuer=DEV_ISSUER, options={"require": ["exp", "sub"]})
        return claims["sub"].lower()
    if settings.OIDC_ISSUER and iss == settings.OIDC_ISSUER:
        if not settings.OIDC_AUDIENCE:
            raise TokenError("OIDC_AUDIENCE is not configured")
        claims = jwt.decode(token, _signing_key(token), algorithms=["RS256", "ES256"], issuer=settings.OIDC_ISSUER, audience=settings.OIDC_AUDIENCE,
                            leeway=30, options={"require": ["exp", "iat", "sub"]})
        if claims.get("email_verified") is False:
            raise TokenError("email not verified")
        email = claims.get("email") or claims.get("preferred_username") or claims.get("upn") or ""
        if "@" not in email:
            raise TokenError("token has no email claim")
        return email.lower()
    raise TokenError("unknown issuer")
