"""Stage S1, step 1: effective-dated job history and period locks."""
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
from hr_agent.core.errors import Conflict, Invalid
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.attendance import service as attendance
from hr_agent.modules.attendance.service import ImportRejected
from hr_agent.modules.employees import directory, history
from hr_agent.modules.employees import tasks as employee_tasks
from hr_agent.modules.leave import service as leave

TODAY = date(2026, 11, 27)
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
HR_MANAGER, HR_EXEC, EMPLOYEE = (USERS[k] for k in ("hr_manager", "hr_executive", "employee"))
TABLES = ("hr.assignments", "hr.notifications", "hr.attendance_records")
JOB = ("department_id", "designation_id", "manager_id", "shift_id", "work_location")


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
    rows = q(f"select id, valid_to, {', '.join(JOB)} from hr.assignments")
    emps = q(f"select id, {', '.join(JOB)} from hr.employees")
    yield
    with get_engine().begin() as c:
        c.execute(text("set local session_replication_role = replica"))
        for t in TABLES:
            c.execute(text(f"delete from {t} where id > :i"), {"i": mx[t]})
        c.execute(text(f"update hr.assignments set valid_to=:t, {', '.join(f'{f}=:{f}' for f in JOB)} where id=:i"),
                  [{"i": r[0], "t": r[1], **dict(zip(JOB, r[2:]))} for r in rows])
        c.execute(text(f"update hr.employees set {', '.join(f'{f}=:{f}' for f in JOB)} where id=:i"), [{"i": r[0], **dict(zip(JOB, r[1:]))} for r in emps])


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def hdr(c, email):
    return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}


def subject():
    """A current employee who is not a test user and manages nobody."""
    return q("select e.code from hr.employees e where e.status='active' and e.exit_date is null and e.manager_id is not null "
             "and not exists (select 1 from hr.users u where u.employee_id=e.id and (u.role <> 'employee' or lower(u.email)=lower(:me))) and not exists (select 1 from hr.employees x where x.manager_id=e.id) "
             "order by e.code limit 1", me=EMPLOYEE)[0][0]


def eid(code):
    return q("select id from hr.employees where code=:c", c=code)[0][0]


def in_tx(c, fn):
    async def run():
        async with db.session() as s, s.begin():
            return await fn(s)
    return c.portal.call(run)


def test_the_backfill_answers_what_job_a_person_had_on_any_day(c):
    before = c.get("/api/v1/employees/EMP-046/as-of", params={"date": "2026-08-13"}, headers=hdr(c, HR_MANAGER))
    after = c.get("/api/v1/employees/EMP-046/as-of", params={"date": "2026-08-14"}, headers=hdr(c, HR_MANAGER))
    assert before.status_code == 200 and before.headers["cache-control"] == "no-store"
    assert (before.json()["designation"], after.json()["designation"]) == ("Associate Software Engineer", "Senior Software Engineer")
    assert after.json()["change"] == "promotion" and after.json()["since"] == "2026-08-14"
    # a transfer moved the department; before joining the person was not employed
    t = [x["department_code"] for x in (c.get("/api/v1/employees/EMP-167/as-of", params={"date": d}, headers=hdr(c, HR_MANAGER)).json() for d in ("2026-10-04", "2026-10-05"))]
    assert t == ["OPS", "SAL"]
    join = q("select join_date from hr.employees where code='EMP-046'")[0][0]
    assert not c.get("/api/v1/employees/EMP-046/as-of", params={"date": date(join.year - 1, 1, 1).isoformat()}, headers=hdr(c, HR_MANAGER)).json()["employed"]
    hist = c.get("/api/v1/employees/EMP-046/job-history", headers=hdr(c, HR_MANAGER)).json()
    assert [h["change"] for h in hist] == ["join", "promotion"] and hist[0]["valid_to"] == "2026-08-13" and hist[1]["valid_to"] is None


def test_pay_on_a_date_is_shown_only_to_who_may_read_pay(c):
    me = q("select e.code from hr.employees e where e.id=:i", i=ctx_of(EMPLOYEE).employee_id)[0][0]
    own = c.get(f"/api/v1/employees/{me}/as-of", params={"date": "2026-10-15"}, headers=hdr(c, EMPLOYEE)).json()
    assert own["gross"] > 0
    assert c.get("/api/v1/employees/EMP-046/as-of", params={"date": "2026-10-15"}, headers=hdr(c, EMPLOYEE)).status_code == 403
    assert c.get("/api/v1/org/as-of", params={"date": "2026-10-15"}, headers=hdr(c, EMPLOYEE)).status_code == 403
    ex = c.get("/api/v1/org/as-of", params={"date": "2026-10-15"}, headers=hdr(c, HR_EXEC)).json()
    assert ex["people"] and all("gross" not in p for p in ex["people"]) and "not shown" in ex["note"]
    audit_from = q("select coalesce(max(id),0) from audit.events")[0][0]
    hm = c.get("/api/v1/org/as-of", params={"date": "2026-10-15"}, headers=hdr(c, HR_MANAGER)).json()
    paid = q("select count(*) from hr.employees where join_date <= '2026-10-15' and (exit_date is null or exit_date >= '2026-10-15')")[0][0]
    assert len(hm["people"]) == paid and any(p.get("gross") for p in hm["people"])
    assert q("select meta->>'with_pay' from audit.events where action='employee.org_as_of' and id > :i", i=audit_from) == [("true",)]


def test_who_reported_to_whom_changes_on_the_transfer_date_and_future_changes_wait_for_their_day(c):
    a = subject()
    mgr_new = q("select code from hr.employees where code <> :a and status='active' and code not in "
                "(select e.code from hr.employees e join hr.employees x on x.manager_id=e.id where x.code=:a) order by code limit 1", a=a)[0][0]
    old_mgr = q("select m.code from hr.employees e join hr.employees m on m.id=e.manager_id where e.code=:a", a=a)[0][0]
    future = date(2026, 12, 15)
    assert in_tx(c, lambda s: history.record(s, eid(a), future, "transfer", {"manager_id": eid(mgr_new)}))
    # today's record is unchanged until the day comes
    assert q("select m.code from hr.employees e join hr.employees m on m.id=e.manager_id where e.code=:a", a=a)[0][0] == old_mgr
    on = lambda d, m: {p["employee_code"] for p in c.get("/api/v1/org/as-of", params={"date": d, "manager_code": m}, headers=hdr(c, HR_MANAGER)).json()["people"]}  # noqa: E731
    assert a in on("2026-12-14", old_mgr) and a not in on("2026-12-14", mgr_new) and a in on("2026-12-15", mgr_new)
    # a change dated before one already scheduled is refused
    with pytest.raises(Conflict, match="already scheduled"):
        in_tx(c, lambda s: history.record(s, eid(a), date(2026, 12, 1), "correction", {"work_location": "Chattogram"}))
    assert employee_tasks.run(today=future) >= 1
    assert q("select m.code from hr.employees e join hr.employees m on m.id=e.manager_id where e.code=:a", a=a)[0][0] == mgr_new
    # the same change again records nothing; a change before the person joined is refused
    assert in_tx(c, lambda s: history.record(s, eid(a), future, "transfer", {"manager_id": eid(mgr_new)})) is False
    with pytest.raises(Invalid, match="before"):
        in_tx(c, lambda s: history.record(s, eid(a), date(1990, 1, 1), "correction", {"work_location": "Sylhet"}))


def test_a_closed_month_refuses_job_changes_leave_and_attendance(c):
    code = subject()
    a = eid(code)
    with pytest.raises(Conflict, match="2026-10.*handed to Finance"):
        in_tx(c, lambda s: history.record(s, a, date(2026, 10, 20), "correction", {"work_location": "Khulna"}))
    chk = call(c, leave.check, ctx_of(EMPLOYEE), "annual", date(2026, 10, 12), date(2026, 10, 13))
    assert any("handed to Finance" in e for e in chk["errors"])
    with pytest.raises(ImportRejected) as e:
        call(c, attendance.import_csv, ctx_of(HR_MANAGER), f"employee_code,date,check_in,check_out\n{code},2026-10-14,09:00,18:00\n".encode())
    assert "handed to Finance" in " ".join(e.value.errors)
    # November is still open: a shift change from today is recorded with its date
    other = q("select id from hr.shifts where id <> coalesce((select shift_id from hr.employees where code=:c), 0) order by id limit 1", c=code)[0][0]
    call(c, directory.update, ctx_of(HR_MANAGER), code, {"shift_id": other})
    row = q("select valid_from, reason, shift_id from hr.assignments where employee_id=:e and valid_to is null", e=a)[0]
    assert row == (TODAY, "shift_change", other) and q("select shift_id from hr.employees where id=:e", e=a)[0][0] == other


def test_only_hr_reads_someone_elses_job_history(c):
    with pytest.raises(Forbidden):
        call(c, history.timeline, ctx_of(EMPLOYEE), "EMP-046")
