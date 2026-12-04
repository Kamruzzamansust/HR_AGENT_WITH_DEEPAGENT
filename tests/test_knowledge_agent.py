"""Agent-level flow with scripted models: supervisor -> hr-knowledge subagent -> tools, including the confirm-before-ticket pause."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted, tool_call
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.main import create_app

USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]


@pytest.fixture(autouse=True)
def clean_test_tickets():
    def wipe():
        with get_engine().begin() as c:
            c.execute(text("delete from hr.hr_tickets where subject like 'TEST %'"))
    wipe()
    yield
    wipe()


def login(c, role="employee"):
    r = c.post("/api/v1/auth/dev-token", json={"email": USERS[role]})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def stream(c, method_url, headers, body):
    events, name = [], None
    with c.stream("POST", method_url, json=body, headers=headers) as r:
        assert r.status_code == 200, r.read()
        for line in r.iter_lines():
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                events.append((name, json.loads(line[6:])))
    return events


def tickets(subject):
    with get_engine().connect() as c:
        return c.execute(text("select employee_id, status from hr.hr_tickets where subject=:s"), {"s": subject}).all()


def delegate(prompt="ask hr-knowledge"):
    return tool_call("task", {"description": prompt, "subagent_type": "hr-knowledge"}, "t1")


def test_ticket_is_only_created_after_the_user_approves():
    subject = "TEST approve-flow ticket"
    model = scripted(delegate(), tool_call("create_hr_ticket", {"subject": subject, "details": "policy gap"}, "k1"),
                     AIMessage("Ticket opened."), AIMessage("I opened a ticket for you."))
    with TestClient(create_app(model=model)) as c:
        h = login(c)
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        ev = stream(c, f"/api/v1/threads/{tid}/messages", h, {"text": "Open a ticket about X"})
        assert "confirm_required" in [e[0] for e in ev] and ev[-1][0] != "error"
        assert tickets(subject) == []  # paused: nothing written yet
        assert c.get(f"/api/v1/threads/{tid}", headers=h).json()["pending_confirmation"] is True
        ev2 = stream(c, f"/api/v1/threads/{tid}/resume", h, {"decisions": [{"type": "approve"}]})
        assert ev2[-1][0] == "done"
    rows = tickets(subject)
    assert len(rows) == 1 and rows[0][1] == "open"


def test_rejected_ticket_is_never_created():
    subject = "TEST reject-flow ticket"
    model = scripted(delegate(), tool_call("create_hr_ticket", {"subject": subject, "details": "x"}, "k1"),
                     AIMessage("Understood, no ticket."), AIMessage("Okay, I did not open a ticket."))
    with TestClient(create_app(model=model)) as c:
        h = login(c)
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        stream(c, f"/api/v1/threads/{tid}/messages", h, {"text": "Open a ticket about Y"})
        stream(c, f"/api/v1/threads/{tid}/resume", h, {"decisions": [{"type": "reject", "message": "User declined."}]})
    assert tickets(subject) == []


def test_policy_search_runs_as_the_callers_role_through_the_agent():
    """The subagent calls search_hr_documents; the audit log records it under the caller's role, never another."""
    model = scripted(delegate(), tool_call("search_hr_documents", {"query": "annual leave days"}, "s1"),
                     AIMessage("Annual leave is 18 days [Leave Policy v2.0 §1.1]."), AIMessage("You get 18 days [Leave Policy v2.0 §1.1]."))
    with TestClient(create_app(model=model)) as c:
        h = login(c, "manager")
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        ev = stream(c, f"/api/v1/threads/{tid}/messages", h, {"text": "How many annual leave days?"})
        assert "18 days" in "".join(d["text"] for n, d in ev if n == "token")
    with get_engine().connect() as conn:
        n = conn.execute(text("select count(*) from audit.events where action='tool:search_hr_documents' and role='manager' and status='ok'")).scalar()
    assert n >= 1


def test_ticket_creation_is_audited_with_the_callers_identity():
    subject = "TEST audit ticket"
    model = scripted(delegate(), tool_call("create_hr_ticket", {"subject": subject, "details": "x"}, "k1"), AIMessage("done"), AIMessage("done"))
    with TestClient(create_app(model=model)) as c:
        h = login(c, "payroll_officer")
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        stream(c, f"/api/v1/threads/{tid}/messages", h, {"text": "ticket please"})
        stream(c, f"/api/v1/threads/{tid}/resume", h, {"decisions": [{"type": "approve"}]})
    with get_engine().connect() as conn:
        assert conn.execute(text("select count(*) from audit.events where action='tool:create_hr_ticket' and role='payroll_officer' and status='ok'")).scalar() >= 1
