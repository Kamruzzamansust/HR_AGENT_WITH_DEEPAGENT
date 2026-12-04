"""HRIS phase H2: leave, attendance, own profile, tickets and the approvals inbox through the web API. Same services as the assistant."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.core import clock
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from test_api import login, sql


def write(q, **p):
    """Committed write (test_api.sql only reads: its connection rolls back)."""
    with get_engine().begin() as c:
        return c.execute(text(q), p).rowcount


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app_once()) as c:
        yield c


def create_app_once():
    from hr_agent.main import create_app
    return create_app(model=scripted(AIMessage("x")))


def first_ok_day(c, h):
    """A one-day annual leave that passes the policy check (notice period, no holiday, balance)."""
    day = clock.today() + timedelta(days=10)
    for _ in range(40):
        r = c.post("/api/v1/leave/requests/check", headers=h, json={"leave_type": "annual", "start_date": day.isoformat(), "end_date": day.isoformat()})
        assert r.status_code == 200, r.text
        if r.json()["ok"]:
            return day.isoformat()
        day += timedelta(days=1)
    pytest.skip("no free annual-leave day found in the seed data")


def test_leave_request_from_the_web_follows_the_same_rules_and_can_be_withdrawn(client):
    h = login(client, "employee")
    before = {b["leave_type"]: b for b in client.get("/api/v1/leave/balances/me", headers=h).json()}
    day = first_ok_day(client, h)
    out = client.post("/api/v1/leave/requests", headers=h, json={"leave_type": "annual", "start_date": day, "end_date": day, "reason": "Family visit"}).json()
    assert out["submitted"] is True and out["status"] == "pending"
    lr, ap = out["leave_request_id"], out["approval_id"]
    try:
        assert any(r["id"] == lr and r["status"] == "pending" for r in client.get("/api/v1/leave/requests/me", headers=h).json())
        assert any(r["id"] == ap and r["status"] == "pending" for r in client.get("/api/v1/approvals/mine", headers=h).json())
        after = {b["leave_type"]: b for b in client.get("/api/v1/leave/balances/me", headers=h).json()}
        assert after["annual"]["pending_or_upcoming"] == before["annual"]["pending_or_upcoming"] + out["days"]
    finally:
        assert client.post(f"/api/v1/leave/requests/{lr}/cancel", headers=h).json()["cancelled"] is True
    assert any(r["id"] == ap and r["status"] == "cancelled" for r in client.get("/api/v1/approvals/mine", headers=h).json())
    again = {b["leave_type"]: b for b in client.get("/api/v1/leave/balances/me", headers=h).json()}
    assert again["annual"]["pending_or_upcoming"] == before["annual"]["pending_or_upcoming"]


def test_a_policy_failure_is_reported_not_submitted(client):
    h = login(client, "employee")
    past = (clock.today() - timedelta(days=30)).isoformat()
    out = client.post("/api/v1/leave/requests", headers=h, json={"leave_type": "annual", "start_date": past, "end_date": past}).json()
    assert out["submitted"] is False and out["errors"]


def test_someone_elses_leave_request_cannot_be_cancelled(client):
    other = sql("select r.id from hr.leave_requests r join hr.users u on u.employee_id<>r.employee_id where lower(u.email)=lower(:e) and r.status='pending' limit 1",
                e=__import__("test_api").USERS["employee"])
    if other:
        assert client.post(f"/api/v1/leave/requests/{other[0][0]}/cancel", headers=login(client, "employee")).json()["cancelled"] is False


def test_team_calendar_is_for_managers_and_hr_and_never_shows_the_leave_type(client):
    today = clock.today()
    q = f"start={today.isoformat()}&end={(today + timedelta(days=30)).isoformat()}"
    assert client.get(f"/api/v1/leave/calendar?{q}", headers=login(client, "employee")).status_code == 403
    for role in ("manager", "hr_manager"):
        r = client.get(f"/api/v1/leave/calendar?{q}", headers=login(client, role))
        assert r.status_code == 200 and all("leave_type" not in row for row in r.json())
    too_long = f"start={today.isoformat()}&end={(today + timedelta(days=120)).isoformat()}"
    assert client.get(f"/api/v1/leave/calendar?{too_long}", headers=login(client, "hr_manager")).status_code == 422


def test_own_profile_shows_contact_details_and_only_the_phone_can_be_changed(client):
    h = login(client, "employee")
    rec = client.get("/api/v1/employees/me", headers=h).json()
    assert rec["employee_code"] and rec["email"]
    original = rec["phone"]
    try:
        assert client.patch("/api/v1/employees/me/phone", headers=h, json={"phone": "+880 1700-000000"}).json()["phone"] == "+880 1700-000000"
        assert client.patch("/api/v1/employees/me/phone", headers=h, json={"phone": "call me maybe"}).status_code == 422
    finally:
        assert write("update hr.employees set phone=:p where code=:c", p=original, c=rec["employee_code"]) == 1
    assert client.get("/api/v1/employees/me", headers=h).json()["phone"] == original
    assert sql("select count(*) from audit.events where action='profile.update_phone'")[0][0] >= 1


def test_tickets_are_created_and_listed_for_their_owner_only(client):
    h = login(client, "employee")
    t = client.post("/api/v1/tickets", headers=h, json={"subject": "Question about my ID card", "details": "When will it be ready?"})
    assert t.status_code == 201
    tid = t.json()["ticket_id"]
    try:
        assert any(r["ticket_id"] == tid for r in client.get("/api/v1/tickets/me", headers=h).json())
        assert all(r["ticket_id"] != tid for r in client.get("/api/v1/tickets/me", headers=login(client, "manager")).json())
        assert sql("select details from hr.hr_tickets where id=:i", i=tid)[0][0] == "When will it be ready?"  # stored, not dropped
        assert sql("select count(*) from audit.events where action='ticket.create' and target=:t", t=f"ticket:{tid}")[0][0] == 1
    finally:
        write("delete from hr.hr_tickets where id=:i", i=tid)


def test_attendance_month_summary_validates_the_month(client):
    h = login(client, "employee")
    assert client.get("/api/v1/attendance/me", headers=h).json()["month"] == clock.today().strftime("%Y-%m")
    assert client.get("/api/v1/attendance/me?month=2026-13", headers=h).status_code == 422


def test_my_requests_never_include_the_proposal_payload(client):
    for role in ("employee", "hr_executive", "manager"):
        for r in client.get("/api/v1/approvals/mine", headers=login(client, role)).json():
            assert set(r) == {"id", "type", "status", "created_at", "decided_at"}
