"""Leave credits: a compensatory day for work on a day off (manager approves; leave or overtime pay, never both), HR manual credits
(HR manager approves), lapsing compensatory days and the reminder."""
import json
from datetime import date, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db
from hr_agent.core.db import get_admin_engine as get_engine
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.main import create_app
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.attendance import rosters
from hr_agent.modules.attendance import service as attendance
from hr_agent.modules.leave import credits
from hr_agent.modules.leave import service as leave
from hr_agent.modules.payroll import overtime, policy

TODAY = date(2026, 11, 27)  # a Friday; the work week is Sunday to Thursday
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
EMPLOYEE, HR_EXEC, HR_MANAGER = USERS["employee"], USERS["hr_executive"], USERS["hr_manager"]
TABLES = ("hr.leave_credits", "hr.leave_requests", "hr.leave_balances", "hr.rosters", "hr.attendance_records", "hr.notifications", "approval.requests")


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


def boss():
    """The employee test user's line manager (has a login)."""
    return q("select u.email from hr.users u join hr.employees e on e.manager_id=u.employee_id join hr.users me on me.employee_id=e.id where me.email=:m", m=EMPLOYEE)[0][0]


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in TABLES}
    ent = q("select id, entitled from hr.leave_balances")
    rules = q("select expires_after_days, min_worked_minutes from hr.leave_policies where leave_type='compensatory'")[0]
    att = q("select id, check_in, check_out, status, worked_minutes, overtime_minutes from hr.attendance_records where work_date >= '2026-11-01'")
    yield
    with get_engine().begin() as c:
        c.execute(text("set local session_replication_role = replica"))
        for t in TABLES:
            c.execute(text(f"delete from {t} where id > :i"), {"i": mx[t]})
        c.execute(text("update hr.leave_balances set entitled=:n where id=:i and entitled<>:n"), [{"i": i, "n": n} for i, n in ent])
        c.execute(text("update hr.attendance_records set check_in=:a, check_out=:b, status=:s, worked_minutes=:w, overtime_minutes=:o where id=:i"),
                  [dict(zip(("i", "a", "b", "s", "w", "o"), r)) for r in att])
        c.execute(text("update hr.leave_policies set expires_after_days=:x, min_worked_minutes=:m where leave_type='compensatory'"), {"x": rules[0], "m": rules[1]})


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def hdr(c, email):
    return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}


def worked(c, *rows):
    me = q("select e.code from hr.employees e join hr.users u on u.employee_id=e.id where u.email=:m", m=EMPLOYEE)[0][0]
    body = "employee_code,date,check_in,check_out\n" + "".join(f"{me},{d},{a},{b}\n" for d, a, b in rows)
    call(c, attendance.import_csv, ctx_of(HR_MANAGER), body.encode())
    return me


def approval_for(credit_id):
    return q("select id from approval.requests where type='leave_credit' and (payload->>'credit_id')::int=:i", i=credit_id)[0][0]


def comp_line(c):
    return next((b for b in c.get("/api/v1/leave/balances/me", headers=hdr(c, EMPLOYEE)).json() if b["leave_type"] == "compensatory"), None)


def test_allocate_uses_the_earliest_lapsing_day_that_covers_the_leave():
    credits_ = [(1, date(2026, 11, 6), date(2027, 1, 5), 1), (2, date(2026, 11, 20), date(2027, 1, 19), 1)]
    left, short = credits.allocate(credits_, [(10, date(2027, 1, 10), date(2027, 1, 10), 1)])
    assert left == {1: 1, 2: 0} and not short  # day 1 lapses before the leave ends: day 2 pays it
    left, short = credits.allocate(credits_, [(10, date(2026, 12, 1), date(2026, 12, 2), 2)])
    assert left == {1: 0, 2: 0} and not short
    _, short = credits.allocate(credits_, [(10, date(2026, 11, 10), date(2026, 11, 11), 2)])
    assert short == {10: 1}  # day 2 was earned after the leave started


def test_a_worked_day_off_becomes_a_leave_day_after_the_managers_approval_and_is_no_longer_overtime(c):
    me = worked(c, ("2026-11-20", "09:00", "18:30"), ("2026-11-19", "09:00", "18:00"), ("2026-11-14", "10:00", "13:00"))
    eid = ctx_of(EMPLOYEE).employee_id
    with pytest.raises(Invalid, match="working day"):
        call(c, credits.claim, ctx_of(EMPLOYEE), date(2026, 11, 19), None)  # Thursday
    with pytest.raises(Invalid, match="needs at least 360"):
        call(c, credits.claim, ctx_of(EMPLOYEE), date(2026, 11, 14), None)  # Saturday, 3 hours
    with pytest.raises(Invalid, match="after the day"):
        call(c, credits.claim, ctx_of(EMPLOYEE), date(2026, 11, 28), None)
    with pytest.raises(Conflict, match="handed to Finance"):
        call(c, credits.claim, ctx_of(EMPLOYEE), date(2026, 10, 16), None)
    r = c.post("/api/v1/leave/credits/claim", json={"work_date": "2026-11-20", "note": "Server move"}, headers=hdr(c, EMPLOYEE))
    assert r.status_code == 201, r.text
    assert r.json()["approver"] == "reporting manager" and r.json()["expires_on"] == "2027-01-19"
    with pytest.raises(Conflict, match="already asked"):
        call(c, credits.claim, ctx_of(EMPLOYEE), date(2026, 11, 20), None)
    # pending: not usable yet, and the day is still overtime
    ot = policy.Overtime(enabled=True, max_level=5, requires_approval=False, daily_cap_minutes=0, weekly_cap_minutes=0)

    async def counted():
        async with db.session() as s:
            return (await overtime.counted(s, ot, [eid], date(2026, 11, 1), date(2026, 11, 30)))[eid]["counted"]
    before = c.portal.call(counted)
    day_ot = q("select overtime_minutes from hr.attendance_records where employee_id=:e and work_date='2026-11-20'", e=eid)[0][0]
    assert day_ot > 0 and before >= day_ot  # a weekly holiday: all of it is overtime
    assert not call(c, leave.check, ctx_of(EMPLOYEE), "compensatory", date(2026, 12, 2), date(2026, 12, 2))["ok"]
    desc = c.get(f"/api/v1/approvals/{r.json()['approval_id']}", headers=hdr(c, boss())).json()
    assert "minutes_worked" in json.dumps(desc)
    with pytest.raises(NotFound):
        call(c, approvals.decide, ctx_of(HR_MANAGER), r.json()["approval_id"], "approve")  # only the line manager decides
    assert call(c, approvals.decide, ctx_of(boss()), r.json()["approval_id"], "approve") == "approved"
    assert c.portal.call(counted) == before - day_ot
    assert comp_line(c) == {"leave_type": "compensatory", "year": 2026, "entitled": 1, "used": 0, "pending_or_upcoming": 0, "available": 1}
    v = call(c, leave.check, ctx_of(EMPLOYEE), "compensatory", date(2026, 12, 2), date(2026, 12, 3))
    assert not v["ok"] and "1 compensatory day" in v["errors"][0]
    assert not call(c, leave.check, ctx_of(EMPLOYEE), "compensatory", date(2027, 1, 20), date(2027, 1, 20))["ok"]  # lapsed by then
    s = call(c, leave.submit, ctx_of(EMPLOYEE), "compensatory", date(2026, 12, 2), date(2026, 12, 2), "Day in lieu")
    assert s["submitted"], s
    assert comp_line(c)["available"] == 0 and comp_line(c)["pending_or_upcoming"] == 1
    assert not call(c, leave.check, ctx_of(EMPLOYEE), "compensatory", date(2026, 12, 3), date(2026, 12, 3))["ok"]
    assert me and c.get("/api/v1/leave/credits/me", headers=hdr(c, EMPLOYEE)).json()["credits"][0]["days_left"] == 0


def test_a_rostered_day_off_on_a_weekday_counts(c):
    me = worked(c, ("2026-11-25", "09:00", "16:00"))
    with pytest.raises(Invalid, match="working day"):
        call(c, credits.claim, ctx_of(EMPLOYEE), date(2026, 11, 25), None)
    call(c, rosters.save, ctx_of(HR_MANAGER), [rosters.Entry(employee_code=me, work_date=date(2026, 11, 25), day_off=True)])
    assert call(c, credits.claim, ctx_of(EMPLOYEE), date(2026, 11, 25), None)["status"] == "pending"


def test_hr_credits_days_and_only_the_hr_manager_approves(c, monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: datetime(2026, 11, 27, 12, tzinfo=clock.TZ))
    me = q("select e.code from hr.employees e join hr.users u on u.employee_id=e.id where u.email=:m", m=EMPLOYEE)[0][0]
    bal = lambda: q("select entitled from hr.leave_balances b join hr.employees e on e.id=b.employee_id where e.code=:c and leave_type='casual' and year=2026", c=me)[0][0]  # noqa: E731
    start = bal()
    body = {"employee_code": me.lower(), "leave_type": "casual", "days": 2, "reason": "Balance fix after the HR system move"}
    assert c.post("/api/v1/leave/credits", json=body, headers=hdr(c, EMPLOYEE)).status_code == 403
    r = c.post("/api/v1/leave/credits", json=body, headers=hdr(c, HR_EXEC))
    assert r.status_code == 201, r.text
    assert bal() == start  # nothing until approved
    with pytest.raises(NotAllowed):
        call(c, credits.credit, ctx_of(HR_EXEC), q("select code from hr.employees where id=:i", i=ctx_of(HR_EXEC).employee_id)[0][0], "casual", 1, None, "Own credit")
    with pytest.raises(Invalid, match="cannot be credited"):
        call(c, credits.credit, ctx_of(HR_EXEC), me, "unpaid", 1, None, "Unpaid credit")
    with pytest.raises(Invalid, match="does not apply"):
        call(c, credits.credit, ctx_of(HR_EXEC), me, "maternity", 1, None, "Wrong type")  # the employee test user is male
    assert call(c, approvals.decide, ctx_of(HR_MANAGER), r.json()["approval_id"], "approve") == "approved"
    assert bal() == start + 2
    assert [x["status"] for x in c.get("/api/v1/leave/credits", headers=hdr(c, HR_EXEC)).json()][:1] == ["approved"]
    # a manual compensatory credit lapses N days after approval and is usable that day; HR managers cannot approve their own request
    mine = call(c, credits.credit, ctx_of(HR_MANAGER), me, "compensatory", 1, None, "Weekend trade fair")
    assert mine["expires_on"] is None and mine["approver"] == "HR manager"
    with pytest.raises(NotAllowed):
        call(c, approvals.decide, ctx_of(HR_MANAGER), mine["approval_id"], "approve")
    comp = call(c, credits.credit, ctx_of(HR_EXEC), me, "compensatory", 1, None, "Weekend trade fair")
    assert call(c, approvals.decide, ctx_of(HR_MANAGER), comp["approval_id"], "approve") == "approved"
    assert q("select expires_on from hr.leave_credits where id=:i", i=comp["credit_id"])[0][0] == date(2027, 1, 26)  # 60 days after approval
    v = call(c, leave.check, ctx_of(EMPLOYEE), "compensatory", date(2026, 11, 29), date(2026, 11, 29))  # usable right away
    assert v["ok"], v
    # an HR manager's own credit goes to their reporting manager, never to themselves
    hrm = q("select e.code, e.manager_id from hr.employees e join hr.users u on u.employee_id=e.id where lower(u.email)=lower(:m)", m=HR_MANAGER)[0]
    boss = q("select email from hr.users where employee_id=:i", i=hrm[1])[0][0]
    sent = call(c, credits.credit, ctx_of(HR_EXEC), hrm[0], "casual", 3, None, "Covering the audit weekend")
    assert sent["approver"] == "their reporting manager"
    with pytest.raises(NotFound):
        call(c, approvals.decide, ctx_of(HR_MANAGER), sent["approval_id"], "approve")
    assert call(c, approvals.decide, ctx_of(boss), sent["approval_id"], "approve") == "approved"


def test_rules_are_the_hr_managers_and_lapsing_days_are_announced(c):
    assert c.put("/api/v1/leave/policies/compensatory", json={"expires_after_days": 30, "min_worked_minutes": 240}, headers=hdr(c, HR_EXEC)).status_code == 403
    r = c.put("/api/v1/leave/policies/compensatory", json={"expires_after_days": 14, "min_worked_minutes": 240}, headers=hdr(c, HR_MANAGER))
    assert r.status_code == 200, r.text
    worked(c, ("2026-11-21", "09:00", "14:30"))  # Saturday, 4.5 hours after the break: enough now
    cl = call(c, credits.claim, ctx_of(EMPLOYEE), date(2026, 11, 21), None)
    assert cl["expires_on"] == "2026-12-05"
    call(c, approvals.decide, ctx_of(boss()), cl["approval_id"], "approve")
    assert c.portal.call(credits.remind, date(2026, 11, 28)) == 1
    assert q("select count(*) from hr.notifications where employee_id=:e and title='Compensatory leave lapsing'", e=ctx_of(EMPLOYEE).employee_id)[0][0] == 1
    assert c.portal.call(credits.remind, date(2026, 11, 29)) == 0
