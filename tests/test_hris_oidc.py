"""HRIS phase H7b: company sign-in (authorization code + PKCE, code exchanged by the API), against a fake identity provider."""
import time

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from fakes import scripted
from hr_agent.core import auth
from hr_agent.core.config import settings
from hr_agent.main import create_app
from test_api import USERS

ISSUER = "https://idp.test.example"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def id_token(email: str, nonce: str, aud: str = "hr-app", verified: bool | None = True) -> str:
    now = int(time.time())
    claims = {"iss": ISSUER, "aud": aud, "sub": "u1", "email": email, "nonce": nonce, "iat": now, "exp": now + 600}
    if verified is not None:
        claims["email_verified"] = verified
    return jwt.encode(claims, KEY, algorithm="RS256")


@pytest.fixture
def idp(monkeypatch):
    """Company sign-in switched on, with the IdP's endpoints, keys and token endpoint faked."""
    for k, v in {"OIDC_ISSUER": ISSUER, "OIDC_CLIENT_ID": "hr-app", "OIDC_REDIRECT_URI": "http://localhost:5173/auth/callback", "OIDC_AUDIENCE": ""}.items():
        monkeypatch.setattr(settings, k, v)
    monkeypatch.setattr(auth, "discovery", lambda: {"authorization_endpoint": f"{ISSUER}/authorize", "token_endpoint": f"{ISSUER}/token", "jwks_uri": f"{ISSUER}/keys"})
    monkeypatch.setattr(auth, "_signing_key", lambda token: KEY.public_key())
    sent = {}

    def token_endpoint(url, data, **_):
        sent.update(data)
        if data["code"] == "bad":
            return httpx.Response(400, json={"error": "invalid_grant"})
        email, _, flag = data["code"].partition("|")  # the fake IdP takes the email (and optionally "unverified") from the code
        return httpx.Response(200, json={"id_token": id_token(email, "n" * 20, verified=None if flag == "unverified" else True)})
    monkeypatch.setattr(auth.httpx, "post", token_endpoint)
    return sent


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as client:
        yield client


def test_without_company_sign_in_the_page_offers_only_what_is_on(c, monkeypatch):
    monkeypatch.setattr(settings, "OIDC_ISSUER", "")
    cfg = c.get("/api/v1/auth/config").json()
    assert cfg["oidc"] is None and cfg["dev_login"] is True


def test_company_sign_in_exchanges_the_code_on_the_server_and_the_token_works(c, idp):
    cfg = c.get("/api/v1/auth/config").json()["oidc"]
    assert cfg == {"authorization_endpoint": f"{ISSUER}/authorize", "client_id": "hr-app", "redirect_uri": "http://localhost:5173/auth/callback", "scope": "openid email profile"}
    r = c.post("/api/v1/auth/oidc/token", json={"code": USERS["employee"], "code_verifier": "v" * 43, "nonce": "n" * 20})
    assert r.status_code == 200, r.text
    assert idp["redirect_uri"] == "http://localhost:5173/auth/callback" and idp["code_verifier"] == "v" * 43  # the configured redirect, never the browser's
    me = c.get("/api/v1/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.status_code == 200 and me.json()["email"].lower() == USERS["employee"].lower()


def test_a_refused_code_a_foreign_nonce_or_an_unknown_person_is_refused(c, idp):
    assert c.post("/api/v1/auth/oidc/token", json={"code": "bad", "code_verifier": "v" * 43, "nonce": "n" * 20}).status_code == 401
    assert c.post("/api/v1/auth/oidc/token", json={"code": USERS["employee"], "code_verifier": "v" * 43, "nonce": "m" * 20}).status_code == 401
    assert c.post("/api/v1/auth/oidc/token", json={"code": "stranger@elsewhere.example", "code_verifier": "v" * 43, "nonce": "n" * 20}).status_code == 403


def test_a_trailing_slash_in_the_issuer_setting_does_not_break_sign_in(c, idp, monkeypatch):
    monkeypatch.setattr(settings, "OIDC_ISSUER", ISSUER + "/")
    r = c.post("/api/v1/auth/oidc/token", json={"code": USERS["employee"], "code_verifier": "v" * 43, "nonce": "n" * 20})
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"


def test_an_email_the_idp_has_not_verified_is_refused_unless_configured_otherwise(c, idp, monkeypatch):
    body = {"code": USERS["employee"] + "|unverified", "code_verifier": "v" * 43, "nonce": "n" * 20}
    assert c.post("/api/v1/auth/oidc/token", json=body).status_code == 401
    monkeypatch.setattr(settings, "OIDC_REQUIRE_EMAIL_VERIFIED", False)  # an IdP that never sends the claim (managed accounts)
    assert c.post("/api/v1/auth/oidc/token", json=body).status_code == 200
