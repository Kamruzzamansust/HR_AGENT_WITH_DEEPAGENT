"""POST /api/v1/voice/token: who may start a voice session and what the token lets them do."""
import jwt
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.core.config import settings
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.main import create_app
from test_security_hitl import USERS, login


@pytest.fixture
def voice_on(monkeypatch):
    monkeypatch.setattr(settings, "VOICE_ENABLED", True)
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", "test-key-not-real")
    monkeypatch.setattr(settings, "LIVEKIT_API_SECRET", "test-secret-not-real-0123456789-0123456789")


@pytest.fixture
def client():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as c:
        yield c


def test_token_identifies_the_user_by_id_and_limits_what_the_browser_may_do(client, voice_on):
    h = login(client, "employee")
    me = client.get("/api/v1/me", headers=h).json()
    r = client.post("/api/v1/voice/token", headers=h)
    assert r.status_code == 200
    body = r.json()
    claims = jwt.decode(body["token"], settings.LIVEKIT_API_SECRET, algorithms=["HS256"], options={"verify_aud": False})
    assert claims["sub"] == str(me["user_id"])  # an opaque id, not a name or email
    assert USERS["employee"] not in str(claims) and "@" not in str(claims)
    grant = claims["video"]
    assert grant["room"] == body["room"] and grant["roomJoin"] is True
    assert grant["canPublishSources"] == ["microphone"] and not grant.get("canPublishData")
    assert 0 < claims["exp"] - claims["nbf"] <= 600 and body["expires_in"] == 600
    assert claims["roomConfig"]["agents"][0]["agentName"] == "hr-voice"  # explicit dispatch: only the HR voice worker is sent to this room


def test_every_session_gets_its_own_room_and_an_audit_row(client, voice_on):
    h = login(client, "employee")
    before = client.get("/api/v1/me", headers=h).json()["user_id"]
    rooms = {client.post("/api/v1/voice/token", headers=h).json()["room"] for _ in range(2)}
    assert len(rooms) == 2
    with get_engine().connect() as c:
        n = c.execute(text("select count(*) from audit.events where action='voice.token_issued' and actor_id=:a"), {"a": before}).scalar()
    assert n >= 2


def test_it_needs_a_login_and_a_role_that_may_chat(client, voice_on):
    assert client.post("/api/v1/voice/token").status_code in (401, 403)
    assert client.post("/api/v1/voice/token", headers=login(client, "sysadmin")).status_code == 403  # sysadmin has no HR chat


def test_it_is_off_unless_switched_on(client, monkeypatch):
    monkeypatch.setattr(settings, "VOICE_ENABLED", False)
    assert client.post("/api/v1/voice/token", headers=login(client, "employee")).status_code == 503


def test_it_refuses_without_livekit_keys(client, monkeypatch):
    monkeypatch.setattr(settings, "VOICE_ENABLED", True)
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", "")
    assert client.post("/api/v1/voice/token", headers=login(client, "employee")).status_code == 503
