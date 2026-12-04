"""Stage S1, steps 2 to 4: weekly rosters, overtime as policy data with manager approval, yearly leave encashment."""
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
from hr_agent.core.errors import Conflict, Invalid, NotAllowed
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.attendance import overtime, rosters
from hr_agent.modules.attendance import service as attendance
from hr_agent.modules.payroll import encashment, policy
from hr_agent.modules.payroll import overtime as pay_overtime

TODAY = date(2026, 11, 27)
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
HR_MANAGER, PAYROLL, MANAGER, EMPLOYEE = (USERS[k] for k in ("hr_manager", "payroll_officer", "manager", "employee"))
TABLES = ("hr.rosters", "hr.attendance_records", "hr.pay_policies", "hr.payroll_adjustments", "hr.leave_balances", "hr.notifications", "approval.requests")


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in TABLES}
    att = q("select id, check_in, check_out, status, worked_minutes, overtime_minutes from hr.attendance_records where work_date >= '2026-11-01'")
    yield
    with get_engine().begin() as c:
        c.execute(text("set local session_replication_role = replica"))
        for t in TABLES:
            c.execute(text(f"delete from {t} where id > :i"), {"i": mx[t]})
        c.execute(text("update hr.attendance_records set overtime_approved_by_id=null, overtime_approved_at=null where overtime_approved_at is not null"))
        if att:
            c.execute(text("update hr.attendance_records set check_in=:a, check_out=:b, status=:s, worked_minutes=:w, overtime_minutes=:o where id=:i"),
                      [dict(zip(("i", "a", "b", "s", "w", "o"), r)) for r in att])


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def hdr(c, email):
    return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}


def report():
    """A direct report of the test manager."""
    return q("select e.code, e.id from hr.employees e join hr.users u on u.employee_id=e.manager_id where u.email=:m and e.status='active' order by e.code limit 1", m=MANAGER)[0]


def other_team():
    return q("select e.code from hr.employees e join hr.users u on u.employee_id=e.manager_id where u.email<>:m and e.status='active' "
             "and e.manager_id <> (select employee_id from hr.users where email=:m) order by e.code limit 1", m=MANAGER)[0][0]


def set_policy(c, **parts):
    return call(c, policy.save, ctx_of(HR_MANAGER), policy.Policy.model_validate(parts))


def att_row(code, d):
    return q("select a.status, a.worked_minutes, a.overtime_minutes from hr.attendance_records a join hr.employees e on e.id=a.employee_id where e.code=:c and a.work_date=:d", c=code, d=d)[0]


# ---- rosters ---------------------------------------------------------------------------------------------------------------------------
def test_a_manager_rosters_their_team_and_the_import_reads_the_rostered_shift(c):
    code, _ = report()
    evening = q("select id from hr.shifts where name='Support Evening'")[0][0]
    body = {"entries": [{"employee_code": code, "work_date": "2026-11-20", "day_off": True},
                        {"employee_code": code, "work_date": "2026-11-21", "shift_id": evening}]}
    assert c.put("/api/v1/rosters", json=body, headers=hdr(c, EMPLOYEE)).status_code == 403
    with pytest.raises(NotAllowed):
        call(c, rosters.save, ctx_of(MANAGER), [rosters.Entry(employee_code=other_team(), work_date=date(2026, 11, 20), day_off=True)])
    with pytest.raises(Conflict, match="handed to Finance"):
        call(c, rosters.save, ctx_of(MANAGER), [rosters.Entry(employee_code=code, work_date=date(2026, 10, 20), day_off=True)])
    r = c.put("/api/v1/rosters", json=body, headers=hdr(c, MANAGER))
    assert r.status_code == 200, r.text
    wk = c.get("/api/v1/rosters", params={"start": "2026-11-20", "days": 3}, headers=hdr(c, MANAGER)).json()
    days = next(p for p in wk["people"] if p["employee_code"] == code)["days"]
    assert [(d["day_off"], d["shift"], d["rostered"]) for d in days] == [(True, "General", True), (False, "Support Evening", True), (False, "General", False)]
    assert q("select count(*) from hr.notifications n join hr.employees e on e.id=n.employee_id where e.code=:c and n.title='Your roster changed'", c=code)[0][0] == 1
    # the import: worked on the day off -> all overtime; on the evening shift 14:05 is on time (on the default shift it is late)
    csv_ = f"employee_code,date,check_in,check_out\n{code},2026-11-20,10:00,15:00\n{code},2026-11-21,14:05,23:30\n{code},2026-11-22,14:05,23:30\n"
    call(c, attendance.import_csv, ctx_of(HR_MANAGER), csv_.encode())
    assert att_row(code, date(2026, 11, 20)) == ("present", 240, 240)
    assert att_row(code, date(2026, 11, 21))[0] == "present" and att_row(code, date(2026, 11, 22))[0] == "late"
    # clearing returns the day to the default shift
    call(c, rosters.save, ctx_of(MANAGER), [rosters.Entry(employee_code=code, work_date=date(2026, 11, 21))])
    assert not q("select 1 from hr.rosters r join hr.employees e on e.id=r.employee_id where e.code=:c and r.work_date='2026-11-21'", c=code)
    me = c.get("/api/v1/rosters/me", params={"start": "2026-11-20"}, headers=hdr(c, EMPLOYEE)).json()
    assert len(me["days"]) == 7


# ---- overtime ---------------------------------------------------------------------------------------------------------------------------
def test_overtime_is_paid_only_as_the_policy_says_and_after_the_managers_approval(c):
    code, eid = report()
    call(c, attendance.import_csv, ctx_of(HR_MANAGER), f"employee_code,date,check_in,check_out\n{code},2026-11-18,09:00,21:00\n{code},2026-11-19,09:00,19:30\n".encode())
    assert att_row(code, date(2026, 11, 18))[2] == 180 and att_row(code, date(2026, 11, 19))[2] == 90

    async def counted(ot):
        async with db.session() as s:
            return (await pay_overtime.counted(s, ot, [eid], date(2026, 11, 1), date(2026, 11, 30)))[eid]
    off = c.portal.call(counted, policy.Overtime())
    assert off["recorded"] >= 270 and off["counted"] == 0  # off by default
    rule = policy.Overtime(enabled=True, max_level=5, daily_cap_minutes=120, requires_approval=True)
    set_policy(c, overtime=rule.model_dump())
    team = c.get("/api/v1/attendance/overtime", params={"month": "2026-11"}, headers=hdr(c, MANAGER)).json()
    row = next(p for p in team["people"] if p["employee_code"] == code)
    assert team["requires_approval"] and row["counted"] == 0 and row["waiting"] == row["recorded"]
    with pytest.raises(NotAllowed):
        call(c, overtime.approve, ctx_of(MANAGER), other_team(), "2026-11")
    with pytest.raises(NotAllowed, match="own"):
        call(c, overtime.approve, ctx_of(HR_MANAGER), q("select code from hr.employees where id=:i", i=ctx_of(HR_MANAGER).employee_id)[0][0], "2026-11")
    with pytest.raises(Conflict, match="handed to Finance"):
        call(c, overtime.approve, ctx_of(MANAGER), code, "2026-10")
    r = c.post("/api/v1/attendance/overtime/approve", json={"employee_code": code, "month": "2026-11"}, headers=hdr(c, MANAGER))
    assert r.status_code == 200 and r.json()["minutes"] == row["recorded"]
    after = c.portal.call(counted, rule)
    assert after["approved"] == after["recorded"] and after["counted"] <= after["recorded"]
    assert c.portal.call(counted, policy.Overtime(enabled=True, max_level=5, daily_cap_minutes=120, requires_approval=True)) == after
    # the 180-minute day counts 120; a person above the eligible level gets nothing
    assert c.portal.call(counted, policy.Overtime(enabled=True, max_level=3, requires_approval=False))["counted"] == 0  # the report is level 4
    # a changed import needs approving again
    call(c, attendance.import_csv, ctx_of(HR_MANAGER), f"employee_code,date,check_in,check_out\n{code},2026-11-18,09:00,20:30\n".encode())
    assert q("select overtime_approved_by_id from hr.attendance_records where employee_id=:e and work_date='2026-11-18'", e=eid)[0][0] is None
    assert q("select overtime_approved_by_id is not null from hr.attendance_records where employee_id=:e and work_date='2026-11-19'", e=eid)[0][0]


def test_overtime_pay_uses_the_policy_rate():
    rule = policy.Overtime(enabled=True, base="gross", multiplier=1.5, hours_per_month=200)
    assert pay_overtime.pay(100_000, 120, rule, policy.SalaryStructure()) == round(2 * (100_000 / 200) * 1.5)
    assert pay_overtime.pay(100_000, 0, rule, policy.SalaryStructure()) == 0


# ---- leave encashment ---------------------------------------------------------------------------------------------------------------------
def test_leave_encashment_pays_days_that_would_be_lost_and_always_goes_to_the_hr_manager(c):
    with pytest.raises(Invalid, match="does not offer"):
        call(c, encashment.calculate, ctx_of(PAYROLL), 2025)
    set_policy(c, leave_encashment={"enabled": True, "max_days": 5, "base": "basic", "days_per_month": 30})
    with pytest.raises(Invalid, match="ends on"):
        call(c, encashment.calculate, ctx_of(PAYROLL), 2026)
    with pytest.raises(Forbidden):
        call(c, encashment.calculate, ctx_of(EMPLOYEE), 2025)
    r = c.get("/api/v1/payroll/leave-encashment", params={"year": 2025}, headers=hdr(c, PAYROLL))
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    calc = r.json()
    assert calc["carry_forward_max"] == 10 and calc["people"] > 0 and not calc["already_sent"]
    assert all(1 <= x["days"] <= 5 for x in calc["lines"])
    officer = q("select code from hr.employees where id=:i", i=ctx_of(PAYROLL).employee_id)[0][0]
    assert officer not in {x["employee_code"] for x in calc["lines"]}
    one = calc["lines"][0]
    gross = q("select h.new_gross from hr.salary_history h join hr.employees e on e.id=h.employee_id where e.code=:c and h.effective_date <= '2025-12-31' "
              "order by h.effective_date desc, h.id desc limit 1", c=one["employee_code"])[0][0]
    assert one["amount"] == round(policy.base_amount(gross, "basic", policy.SalaryStructure()) / 30 * one["days"])
    s = c.post("/api/v1/payroll/leave-encashment", json={"year": 2025, "pay_year": 2026, "pay_month": 12}, headers=hdr(c, PAYROLL))
    assert s.status_code == 201, s.text
    assert s.json()["status"] == "pending" and s.json()["approval_id"] and s.json()["total"] == calc["total"]  # never counts at once
    with pytest.raises(Conflict, match="already sent"):
        call(c, encashment.send, ctx_of(PAYROLL), 2025, 2026, 12)
    after = call(c, encashment.calculate, ctx_of(PAYROLL), 2025)  # per person: those sent are left out, not the whole year locked
    assert after["already_sent"] == calc["people"] and after["lines"] == []
