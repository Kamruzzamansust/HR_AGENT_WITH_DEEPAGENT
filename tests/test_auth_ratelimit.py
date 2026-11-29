"""OIDC verification and rate limiting, with a locally generated RSA key (no IdP, no Redis server needed)."""
import json
import time
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fakeredis import FakeAsyncRedis
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from redis.exceptions import RedisError

from fakes import scripted
from hr_agent.core import auth
from hr_agent.core.config import settings
from hr_agent.main import create_app

USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
ISS, AUD = "https://idp.meghnadigital.example", "hr-agent-api"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(autouse=True)
def oidc(monkeypatch):
    monkeypatch.setattr(settings, "OIDC_ISSUER", ISS)
    monkeypatch.setattr(settings, "OIDC_AUDIENCE", AUD)
    monkeypatch.setattr(auth, "_signing_key", lambda token: KEY.public_key())  # stands in for the JWKS lookup


def tok(email=USERS["employee"], key=KEY, alg="RS256", **over):
    now = int(time.time())
    claims = {"iss": ISS, "aud": AUD, "sub": "abc", "email": email, "email_verified": True, "iat": now, "exp": now + 600, **over}
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm=alg)


def me(c, token):
    return c.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})


def test_valid_oidc_token_maps_to_the_right_user():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as c:
        r = me(c, tok(email=USERS["hr_manager"].upper()))  # email case is normalised
        assert r.status_code == 200 and r.json()["role"] == "hr_manager"


@pytest.mark.parametrize("bad", [
    dict(aud="someone-else"), dict(iss="https://evil.example"), dict(exp=int(time.time()) - 600), dict(email_verified=False),
    dict(email="nobody@meghnadigital.example"), dict(email=None), dict(email="not-an-email"),
], ids=["wrong-audience", "wrong-issuer", "expired", "unverified-email", "unknown-user", "no-email", "bad-email"])
def test_bad_oidc_tokens_are_rejected(bad):
    with TestClient(create_app(model=scripted(AIMessage("x")))) as c:
        assert me(c, tok(**bad)).status_code == 401


def test_token_signed_by_another_key_is_rejected():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as c:
        assert me(c, tok(key=OTHER)).status_code == 401


def test_algorithm_confusion_is_rejected():
    forged = jwt.encode({"iss": ISS, "aud": AUD, "sub": "x", "email": USERS["hr_manager"], "iat": int(time.time()), "exp": int(time.time()) + 600},
                        "secret-the-attacker-chose", algorithm="HS256")
    with TestClient(create_app(model=scripted(AIMessage("x")))) as c:
        assert me(c, forged).status_code == 401


def test_dev_tokens_only_work_when_enabled(monkeypatch):
    with TestClient(create_app(model=scripted(AIMessage("x")))) as c:
        dev = auth.issue_token(USERS["employee"])
        monkeypatch.setattr(settings, "ALLOW_DEV_LOGIN", True)
        assert me(c, dev).status_code == 200
        monkeypatch.setattr(settings, "ALLOW_DEV_LOGIN", False)
        assert me(c, dev).status_code == 401
        assert c.post("/api/v1/auth/dev-token", json={"email": USERS["employee"]}).status_code == 404


def chat(c, headers, tid):
    return c.post(f"/api/v1/threads/{tid}/messages", json={"text": "hi"}, headers=headers)


def test_rate_limit_per_user_with_retry_after(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_PER_MIN", 2)
    msgs = scripted(*[AIMessage("ok")] * 5)
    with TestClient(create_app(model=msgs, redis=FakeAsyncRedis())) as c:
        a = {"Authorization": f"Bearer {tok(USERS['employee'])}"}
        b = {"Authorization": f"Bearer {tok(USERS['manager'])}"}
        ta = c.post("/api/v1/threads", headers=a).json()["thread_id"]
        tb = c.post("/api/v1/threads", headers=b).json()["thread_id"]
        assert [chat(c, a, ta).status_code for _ in range(2)] == [200, 200]
        r = chat(c, a, ta)
        assert r.status_code == 429 and 1 <= int(r.headers["Retry-After"]) <= 60
        assert chat(c, b, tb).status_code == 200  # another user is unaffected


def test_daily_limit(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_PER_DAY", 1)
    with TestClient(create_app(model=scripted(AIMessage("ok"), AIMessage("ok")), redis=FakeAsyncRedis())) as c:
        a = {"Authorization": f"Bearer {tok(USERS['employee'])}"}
        t = c.post("/api/v1/threads", headers=a).json()["thread_id"]
        assert chat(c, a, t).status_code == 200
        assert chat(c, a, t).status_code == 429


def test_rate_limiter_fails_open_when_redis_is_down():
    class Down:
        def pipeline(self):
            raise RedisError("down")

        async def aclose(self):
            pass

    with TestClient(create_app(model=scripted(AIMessage("ok")), redis=Down())) as c:
        a = {"Authorization": f"Bearer {tok(USERS['employee'])}"}
        t = c.post("/api/v1/threads", headers=a).json()["thread_id"]
        assert chat(c, a, t).status_code == 200
