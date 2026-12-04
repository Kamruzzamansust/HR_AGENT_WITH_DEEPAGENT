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
def discovery() -> dict:
    """The IdP's published endpoints (authorization, token, keys). Fetched once per process."""
    r = httpx.get(f"{_issuer()}/.well-known/openid-configuration", timeout=10)
    r.raise_for_status()
    doc = r.json()
    if str(doc.get("issuer", "")).rstrip("/") != _issuer():
        raise TokenError("the discovery document names a different issuer")
    if settings.is_production and not all(str(doc.get(k, "")).startswith("https://") for k in ("authorization_endpoint", "token_endpoint", "jwks_uri")):
        raise TokenError("the identity provider's endpoints must use https")
    return doc


def _issuer() -> str:
    """The configured issuer without a trailing slash (IdPs differ; the comparison must not)."""
    return settings.OIDC_ISSUER.rstrip("/")


@lru_cache(maxsize=1)
def _jwks_client() -> PyJWKClient:
    return PyJWKClient(settings.OIDC_JWKS_URL or discovery()["jwks_uri"], cache_keys=True)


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
    if settings.OIDC_ISSUER and isinstance(iss, str) and iss.rstrip("/") == _issuer():
        audience = settings.OIDC_AUDIENCE or settings.OIDC_CLIENT_ID
        if not audience:
            raise TokenError("OIDC_AUDIENCE (or OIDC_CLIENT_ID) is not configured")
        claims = jwt.decode(token, _signing_key(token), algorithms=["RS256", "ES256"], issuer=iss, audience=audience,
                            leeway=30, options={"require": ["exp", "iat", "sub"]})
        # one configured claim, never a fallback chain: preferred_username or upn can be set by the user on some IdPs
        email = str(claims.get(settings.OIDC_EMAIL_CLAIM) or "")
        if settings.OIDC_REQUIRE_EMAIL_VERIFIED and claims.get("email_verified") is not True:
            raise TokenError("email not verified")
        if "@" not in email:
            raise TokenError("token has no email claim")
        return email.lower()
    raise TokenError("unknown issuer")


def exchange_code(code: str, code_verifier: str, nonce: str) -> tuple[str, str]:
    """Authorization code + PKCE verifier -> (ID token, email), at the IdP's token endpoint, from the server.

    The redirect URI is the configured one, never one the browser sends. The ID token is verified like any bearer token, and its nonce
    must be the one this browser generated for this sign-in (so a token issued for another sign-in is refused)."""
    if not (settings.OIDC_ISSUER and settings.OIDC_CLIENT_ID and settings.OIDC_REDIRECT_URI):
        raise TokenError("company sign-in is not configured")
    form = {"grant_type": "authorization_code", "code": code, "redirect_uri": settings.OIDC_REDIRECT_URI, "client_id": settings.OIDC_CLIENT_ID, "code_verifier": code_verifier}
    if settings.OIDC_CLIENT_SECRET:
        form["client_secret"] = settings.OIDC_CLIENT_SECRET
    r = httpx.post(discovery()["token_endpoint"], data=form, headers={"Accept": "application/json"}, timeout=15)
    if r.status_code != 200:
        raise TokenError("the sign-in code was refused by the identity provider")
    id_token = r.json().get("id_token") or ""
    email = verify(id_token)
    if jwt.decode(id_token, options={"verify_signature": False}).get("nonce") != nonce:  # signature already checked by verify()
        raise TokenError("the sign-in does not match this browser")
    return id_token, email
