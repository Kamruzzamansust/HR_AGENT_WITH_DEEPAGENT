"""Home office: asked in advance, line manager approves, capped per month; an approved day is a full present day with no overtime."""
import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock
from hr_agent.core.db import get_admin_engine as get_engine
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.attendance import absences, home_office

TODAY = date(2026, 11, 27)  # Friday; Sunday to Thursday is the work week
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
EMPLOYEE, HR_MANAGER = USERS["employee"], USERS["hr_manager"]
TABLES = ("hr.home_office_requests", "hr.notifications", "approval.requests")
COLS = "id, employee_id, work_date, check_in, check_out, status, worked_minutes, overtime_minutes, overtime_approved_by_id, overtime_approved_at"


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def x(sql, **p):
    with get_engine().begin() as c:
        c.execute(text(sql), p)


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


ME = None


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    global ME
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    ME = ctx_of(EMPLOYEE).employee_id
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in TABLES}
    mine = [r._asdict() for r in q(f"select {COLS} from hr.attendance_records where employee_id=:e and work_date >= '2026-11-01'", e=ME)]
    pol = q("select enabled, max_days_per_month, set_by_id, updated_at from hr.home_office_policy where id=1")[0]
    yield
    with get_engine().begin() as c:
        c.execute(text("set local session_replication_role = replica"))
        for t, i in mx.items():
            c.execute(text(f"delete from {t} where id > :i"), {"i": i})
        c.execute(text("delete from hr.attendance_records where employee_id=:e and work_date >= '2026-11-01'"), {"e": ME})
        if mine:
            c.execute(text(f"insert into hr.attendance_records ({COLS}) values ({', '.join(':' + k.strip() for k in COLS.split(','))})"), mine)
        c.execute(text("update hr.home_office_policy set enabled=:a, max_days_per_month=:b, set_by_id=:c, updated_at=:d where id=1"),
                  dict(zip("abcd", pol)))


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def hdr(c, email):
    return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}


def status(d):
    r = q("select status, worked_minutes, overtime_minutes from hr.attendance_records where employee_id=:e and work_date=:d", e=ME, d=d)
    return tuple(r[0]) if r else None


def test_ask_in_advance_capped_per_month_and_the_manager_approves(c):
    me = ctx_of(EMPLOYEE)
    with pytest.raises(Invalid, match="does not offer"):
        call(c, home_office.request, me, date(2026, 12, 1), date(2026, 12, 3), "Plumber visit")
    with pytest.raises(Forbidden):
        call(c, home_office.set_policy, me, True, 3)
    assert c.put("/api/v1/attendance/home-office/policy", json={"enabled": True, "max_days_per_month": 3}, headers=hdr(c, HR_MANAGER)).status_code == 200
    with pytest.raises(Invalid, match="past"):
        call(c, home_office.request, me, date(2026, 11, 26), date(2026, 11, 26), "Late ask")
    with pytest.raises(Invalid, match="one calendar month"):
        call(c, home_office.request, me, date(2026, 11, 29), date(2026, 12, 1), "Spans months")
    with pytest.raises(Invalid, match="work day"):
        call(c, home_office.request, me, date(2026, 12, 4), date(2026, 12, 5), "Weekend")  # Friday and Saturday
    r = c.post("/api/v1/attendance/home-office", json={"start_date": "2026-12-01", "end_date": "2026-12-05", "reason": "Plumber visit"}, headers=hdr(c, EMPLOYEE))
    assert r.status_code == 201, r.text
    sent = r.json()
    assert sent["days"] == 3 and sent["approver"] == "reporting manager"  # Tue to Thu; the weekend does not count
    with pytest.raises(Conflict):
        call(c, home_office.request, me, date(2026, 12, 3), date(2026, 12, 3), "Overlap")
    with pytest.raises(Invalid, match="at most 3"):
        call(c, home_office.request, me, date(2026, 12, 7), date(2026, 12, 7), "Over the cap")  # pending days count toward the cap
    assert call(c, home_office.request, me, date(2027, 1, 4), date(2027, 1, 4), "Next month")["days"] == 1  # another month, its own cap
    with pytest.raises(NotFound):
        call(c, approvals.decide, ctx_of(HR_MANAGER), sent["approval_id"], "approve")  # the line manager decides
    boss = q("select u.email from hr.users u join hr.employees e on e.manager_id=u.employee_id where e.id=:e", e=ME)[0][0]
    assert call(c, approvals.decide, ctx_of(boss), sent["approval_id"], "approve") == "approved"
    for d in (1, 2, 3):
        assert status(date(2026, 12, d)) == ("home_office", 480, 0)  # full present day, no overtime
    assert status(date(2026, 12, 4)) is None
    got = c.get("/api/v1/attendance/home-office/me", headers=hdr(c, EMPLOYEE)).json()
    assert got["enabled"] and got["max_days_per_month"] == 3
    assert [r["status"] for r in got["requests"]][:2] == ["pending", "approved"]  # January first (latest start)


def test_cancel_and_absences_skip_home_office_days(c):
    me = ctx_of(EMPLOYEE)
    call(c, home_office.set_policy, ctx_of(HR_MANAGER), True, 5)
    sent = call(c, home_office.request, me, date(2026, 12, 6), date(2026, 12, 6), "Child sick")
    assert c.post(f"/api/v1/attendance/home-office/{sent['home_office_id']}/cancel", headers=hdr(c, EMPLOYEE)).json()["cancelled"]
    assert q("select status from hr.home_office_requests where id=:i", i=sent["home_office_id"])[0][0] == "cancelled"
    with pytest.raises(Conflict):
        call(c, home_office.cancel, me, sent["home_office_id"])
    # an approved home office day in the past is never marked absent
    x("delete from hr.attendance_records where employee_id=:e and work_date in ('2026-11-23','2026-11-24')", e=ME)
    x("insert into hr.home_office_requests (employee_id, start_date, end_date, days, reason, status, created_at) "
      "values (:e,'2026-11-24','2026-11-24',1,'test','approved',now())", e=ME)
    c.portal.call(absences.mark, TODAY)
    assert status(date(2026, 11, 24)) is None and status(date(2026, 11, 23))[0] == "absent"
