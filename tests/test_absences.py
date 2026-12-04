"""Unrecorded work days become absent (and unpaid); half-day leave; a short day without it is half a day unpaid."""
import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db
from hr_agent.core.db import get_admin_engine as get_engine
from hr_agent.main import create_app
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.attendance import absences, rosters
from hr_agent.modules.attendance import service as attendance
from hr_agent.modules.leave import service as leave
from hr_agent.modules.payroll import service as payroll

TODAY = date(2026, 11, 27)  # Friday; Sunday to Thursday is the work week
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
EMPLOYEE, HR_MANAGER = USERS["employee"], USERS["hr_manager"]
TABLES = ("hr.leave_requests", "hr.leave_balances", "hr.rosters", "hr.notifications", "approval.requests", "hr.attendance_records")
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
    bal = q("select id, entitled, used, pending from hr.leave_balances where employee_id=:e", e=ME)
    yield
    with get_engine().begin() as c:
        c.execute(text("set local session_replication_role = replica"))
        for t in TABLES:
            c.execute(text(f"delete from {t} where id > :i"), {"i": mx[t]})
        c.execute(text("delete from hr.attendance_records where employee_id=:e and work_date >= '2026-11-01'"), {"e": ME})
        c.execute(text(f"insert into hr.attendance_records ({COLS}) values ({', '.join(':' + k.strip() for k in COLS.split(','))})"), mine)
        c.execute(text("update hr.leave_balances set entitled=:n, used=:u, pending=:p where id=:i"), [{"i": i, "n": n, "u": u, "p": p} for i, n, u, p in bal])


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def status(d):
    r = q("select status from hr.attendance_records where employee_id=:e and work_date=:d", e=ME, d=d)
    return r[0][0] if r else None


def unpaid(c):
    async def run():
        async with db.session() as s:
            calc, _ = await payroll.calculate(s, 2026, 11)
        return calc[ME]["days_unpaid"]
    return c.portal.call(run)


def code():
    return q("select code from hr.employees where id=:i", i=ME)[0][0]


def test_a_work_day_with_nothing_recorded_is_absent_and_unpaid(c):
    before = unpaid(c)
    x("delete from hr.attendance_records where employee_id=:e and work_date in ('2026-11-24','2026-11-25')", e=ME)
    call(c, rosters.save, ctx_of(HR_MANAGER), [rosters.Entry(employee_code=code(), work_date=date(2026, 11, 25), day_off=True),
                                               rosters.Entry(employee_code=code(), work_date=date(2026, 11, 21), shift_id=1)])
    assert c.portal.call(absences.mark, TODAY) >= 2
    assert status(date(2026, 11, 24)) == "absent"  # Tuesday, nothing recorded
    assert status(date(2026, 11, 25)) is None  # rostered day off
    assert status(date(2026, 11, 21)) == "absent"  # Saturday, but rostered to work
    assert status(date(2026, 11, 20)) is None  # Friday: weekly holiday
    note = q("select body from hr.notifications where employee_id=:e and title='Marked absent'", e=ME)
    assert len(note) == 1 and "2026-11-21, 2026-11-24" in note[0][0]
    assert c.portal.call(absences.mark, TODAY) == 0  # once only
    assert unpaid(c) == before + 2
    # the attendance file arriving later replaces the absence
    call(c, attendance.import_csv, ctx_of(HR_MANAGER), f"employee_code,date,check_in,check_out\n{code()},2026-11-24,09:00,18:00\n".encode())
    assert status(date(2026, 11, 24)) == "present" and unpaid(c) == before + 1


def test_half_day_leave_takes_half_a_day_and_a_short_day_without_it_is_half_unpaid(c):
    v = call(c, leave.check, ctx_of(EMPLOYEE), "annual", date(2026, 12, 10), half_day=True)
    assert v["ok"] and v["days"] == 0.5 and v["end_date"] == "2026-12-10"
    assert "half-day request" in call(c, leave.check, ctx_of(EMPLOYEE), "unpaid", date(2026, 12, 10), half_day=True)["errors"][0]
    avail = lambda: next(b for b in call(c, leave.balances, ctx_of(EMPLOYEE)) if b["leave_type"] == "annual")["available"]  # noqa: E731
    start = avail()
    s = call(c, leave.submit, ctx_of(EMPLOYEE), "annual", date(2026, 12, 10), date(2026, 12, 10), "Bank visit", True)
    assert s["submitted"] and s["days"] == 0.5 and avail() == start - 0.5
    boss = q("select u.email from hr.users u join hr.employees e on e.manager_id=u.employee_id where e.id=:e", e=ME)[0][0]
    assert call(c, approvals.decide, ctx_of(boss), s["approval_id"], "approve") == "approved"
    assert status(date(2026, 12, 10)) == "half_leave"
    assert [r for r in call(c, leave.my_requests, ctx_of(EMPLOYEE)) if r["id"] == s["leave_request_id"]][0]["half_day"]
    # a past half-day leave (recorded as HR would) and a short day without one, through the import
    x("insert into hr.leave_requests (employee_id, leave_type, start_date, end_date, days, half_day, reason, status, created_at) "
      "values (:e,'casual','2026-11-23','2026-11-23',0.5,true,'test','approved',now())", e=ME)
    before = unpaid(c)
    call(c, attendance.import_csv, ctx_of(HR_MANAGER),
         f"employee_code,date,check_in,check_out\n{code()},2026-11-23,13:00,18:00\n{code()},2026-11-22,09:00,13:00\n".encode())
    assert status(date(2026, 11, 23)) == "half_leave" and status(date(2026, 11, 22)) == "half_absent"
    assert unpaid(c) == before + 0.5
    # half-day leave and never came in: half absent once the day is over
    x("update hr.attendance_records set status='half_leave', check_in=null, check_out=null, worked_minutes=0 where employee_id=:e and work_date='2026-11-26'", e=ME)
    c.portal.call(absences.mark, TODAY)
    assert status(date(2026, 11, 26)) == "half_absent"
