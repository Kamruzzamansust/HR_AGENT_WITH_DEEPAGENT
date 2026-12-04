"""Security & HITL hardening tests: interrupt/resume across restart, decision validation,
role-downgrade thread isolation, PII memory guard, and runaway model/tool call limits."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted, tool_call
from hr_agent.agents import middleware as run_limits
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.main import create_app

USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]


@pytest.fixture(autouse=True)
def clean_test_artifacts():
    def wipe():
        with get_engine().begin() as c:
            c.execute(text("delete from hr.hr_tickets where subject like 'TEST_HITL %'"))
            c.execute(text("delete from store where key like '/blocked_%'"))
    wipe()
    yield
    wipe()


def login(c, role="employee"):
    r = c.post("/api/v1/auth/dev-token", json={"email": USERS[role]})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def stream(c, url, headers, body):
    events, name = [], None
    with c.stream("POST", url, json=body, headers=headers) as r:
        assert r.status_code == 200, r.read()
        for line in r.iter_lines():
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                events.append((name, json.loads(line[6:])))
    return events


def delegate(prompt="ask hr-knowledge"):
    return tool_call("task", {"description": prompt, "subagent_type": "hr-knowledge"}, "t1")


def test_hitl_resume_persists_across_app_restart():
    """Interrupt pauses in App 1, survives a full app restart via Postgres checkpointer, and resumes cleanly in App 2."""
    subject = "TEST_HITL restart persistence ticket"
    model1 = scripted(delegate(), tool_call("create_hr_ticket", {"subject": subject, "details": "policy gap"}, "k1"))
    with TestClient(create_app(model=model1)) as c1:
        h1 = login(c1, "employee")
        tid = c1.post("/api/v1/threads", headers=h1).json()["thread_id"]
        ev1 = stream(c1, f"/api/v1/threads/{tid}/messages", h1, {"text": "Please open a ticket"})
        assert "confirm_required" in [e[0] for e in ev1]

    with get_engine().connect() as conn:
        assert conn.execute(text("select count(*) from hr.hr_tickets where subject=:s"), {"s": subject}).scalar() == 0

    # Simulated server restart: brand-new FastAPI app + checkpointer pool against the same Postgres DB
    model2 = scripted(AIMessage("Ticket opened."), AIMessage("Done, ticket opened."))
    with TestClient(create_app(model=model2)) as c2:
        h2 = login(c2, "employee")
        state = c2.get(f"/api/v1/threads/{tid}", headers=h2).json()
        assert state["pending_confirmation"] is True
        ev2 = stream(c2, f"/api/v1/threads/{tid}/resume", h2, {"decisions": [{"type": "approve"}]})
        assert ev2[-1][0] == "done"

    with get_engine().connect() as conn:
        assert conn.execute(text("select count(*) from hr.hr_tickets where subject=:s and status='open'"), {"s": subject}).scalar() == 1


@pytest.mark.parametrize("payload", [
    {"decisions": []},
    {"decisions": [{"type": "unknown"}]},
    {"decisions": [{"type": "edit"}]},
], ids=["empty", "unknown-type", "edit-missing-action"])
def test_resume_validates_decisions_schema(payload):
    with TestClient(create_app(model=scripted(AIMessage("ok")))) as c:
        h = login(c, "employee")
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        assert c.post(f"/api/v1/threads/{tid}/resume", json=payload, headers=h).status_code == 422


def test_role_downgrade_blocks_access_to_old_thread():
    """If a user's role changes (e.g. hr_manager -> employee), prior-role threads become inaccessible (404)."""
    email = USERS["hr_manager"]
    with TestClient(create_app(model=scripted(AIMessage("Confidential HR summary")))) as c:
        h = login(c, "hr_manager")
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        stream(c, f"/api/v1/threads/{tid}/messages", h, {"text": "Hi"})
        try:
            with get_engine().begin() as conn:
                conn.execute(text("update hr.users set role='employee' where lower(email)=:e"), {"e": email})
            assert c.get(f"/api/v1/threads/{tid}", headers=h).status_code == 404
            assert c.post(f"/api/v1/threads/{tid}/messages", json={"text": "more"}, headers=h).status_code == 404
            assert c.post(f"/api/v1/threads/{tid}/resume", json={"decisions": [{"type": "approve"}]}, headers=h).status_code == 404
            assert tid not in [t["thread_id"] for t in c.get("/api/v1/threads", headers=h).json()]
        finally:
            with get_engine().begin() as conn:
                conn.execute(text("update hr.users set role='hr_manager' where lower(email)=:e"), {"e": email})


@pytest.mark.parametrize("key,content", [
    ("/memories/blocked_nid.md", "My NID is 1990123456789"),
    ("/memories/blocked_fake_nid.md", "NID: [FAKE-NID-0042]"),
    ("/memories/blocked_phone.md", "Call me on 01712345678"),
    ("/memories/blocked_salary.md", "My salary is BDT 85,000"),
    ("/memories/blocked_email.md", "Contact private@meghnadigital.example"),
], ids=["nid", "fake-nid", "phone", "salary", "email"])
def test_pii_guard_blocks_sensitive_writes_to_memory(key, content):
    model = scripted(tool_call("write_file", {"file_path": key, "content": content}, "w1"), AIMessage("Not stored."))
    with TestClient(create_app(model=model)) as c:
        h = login(c, "employee")
        uid = c.get("/api/v1/me", headers=h).json()["user_id"]
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        ev = stream(c, f"/api/v1/threads/{tid}/messages", h, {"text": "remember this"})
        assert ev[-1][0] == "done"

    store_key = key.removeprefix("/memories")
    with get_engine().connect() as conn:
        stored = conn.execute(text("select count(*) from store where prefix=:p and key=:k"),
                              {"p": f"meghna.users.{uid}", "k": store_key}).scalar()
        blocked = conn.execute(text("select count(*) from audit.events where action='tool:write_file' and status='blocked' and target=:t"),
                               {"t": key}).scalar()
    assert stored == 0
    assert blocked >= 1


def test_model_call_limit_caps_runaway_loop(monkeypatch):
    monkeypatch.setattr(run_limits, "MAX_MODEL_CALLS_PER_RUN", 2)
    loop_calls = [tool_call("get_my_profile", {}, f"c{i}") for i in range(6)]
    model = scripted(*loop_calls, AIMessage("should not reach"))
    with TestClient(create_app(model=model)) as c:
        h = login(c, "employee")
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        ev = stream(c, f"/api/v1/threads/{tid}/messages", h, {"text": "loop"})
        assert ev[-1][0] == "done"
        state = c.get(f"/api/v1/threads/{tid}", headers=h).json()
    assert any("limit" in m["content"].lower() for m in state["messages"] if m["role"] == "ai")


def test_tool_call_limit_caps_runaway_tools(monkeypatch):
    monkeypatch.setattr(run_limits, "MAX_TOOL_CALLS_PER_RUN", 1)
    model = scripted(
        tool_call("get_my_profile", {}, "t1"),
        tool_call("get_my_profile", {}, "t2"),
        AIMessage("should not reach"),
    )
    with TestClient(create_app(model=model)) as c:
        h = login(c, "employee")
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        ev = stream(c, f"/api/v1/threads/{tid}/messages", h, {"text": "call twice"})
        assert ev[-1][0] == "done"
        state = c.get(f"/api/v1/threads/{tid}", headers=h).json()
    assert any("limit" in m["content"].lower() for m in state["messages"] if m["role"] == "ai")
