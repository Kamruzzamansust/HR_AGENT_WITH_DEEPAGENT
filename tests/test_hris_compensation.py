"""HRIS phase H5a: salary view and salary revisions (maker-checker through the approval engine), and the employee's payslip list."""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.core import clock
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.main import create_app
from test_api import USERS, login, sql


def write(q, **p):
    with get_engine().begin() as c:
        return c.execute(text(q), p).rowcount


def code_of(role):
    return sql("select e.code from hr.employees e join hr.users u on u.employee_id=e.id where lower(u.email)=lower(:e)", e=USERS[role])[0][0]


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as client:
        yield client


@pytest.fixture
def target():
    """An active employee with pay, who is none of the test sign-ins, restored afterwards."""
    staff = {code_of(r) for r in ("payroll_officer", "hr_manager", "hr_executive", "employee", "manager")}
    eid, code, gross, eff, lo, hi = next(r for r in sql(
        "select e.id, e.code, s.gross, s.effective_from, g.gross_min, g.gross_max from hr.employees e join hr.salary_structures s on s.employee_id=e.id "
        "join hr.designations g on g.id=e.designation_id where e.status='active' and g.gross_max > s.gross order by e.id") if r[1] not in staff)
    before = sql("select basic, house_rent, medical, conveyance, gross, effective_from from hr.salary_structures where employee_id=:i", i=eid)[0]
    hist = sql("select max(id) from hr.salary_history where employee_id=:i", i=eid)[0][0]
    yield {"id": eid, "code": code, "gross": gross, "band": (lo, hi)}
    write("update hr.salary_structures set basic=:b, house_rent=:h, medical=:m, conveyance=:c, gross=:g, effective_from=:d where employee_id=:i",
          b=before[0], h=before[1], m=before[2], c=before[3], g=before[4], d=before[5], i=eid)
    write("delete from hr.salary_history where employee_id=:i and id > :h", i=eid, h=hist or 0)
    write("delete from approval.requests where type='salary_revision' and payload->>'employee_code'=:c", c=code)


def next_open_month_start(employee_id: int | None = None) -> date:
    """The first 1st-of-month a revision may start on: after the latest validated payroll month, today and the employee's latest pay change."""
    floor = clock.today()
    r = sql("select year, month from hr.payroll_runs where status in ('validated','approved','handed_to_finance') order by year desc, month desc limit 1")
    if r:
        floor = max(floor, date(r[0][0] + (r[0][1] == 12), r[0][1] % 12 + 1, 1) - timedelta(days=1))
    if employee_id:
        floor = max(floor, sql("select coalesce(max(effective_date), date '2000-01-01') from hr.salary_history where employee_id=:i", i=employee_id)[0][0])
    return date(floor.year + (floor.month == 12), floor.month % 12 + 1, 1)


def test_pay_is_seen_by_payroll_and_the_hr_manager_only_and_each_view_is_audited(c, target):
    assert c.get(f"/api/v1/compensation/{target['code']}", headers=login(c, "hr_executive")).status_code == 403
    assert c.get(f"/api/v1/compensation/{target['code']}", headers=login(c, "employee")).status_code == 403
    before = sql("select count(*) from audit.events where action='compensation.read'")[0][0]
    view = c.get(f"/api/v1/compensation/{target['code']}", headers=login(c, "payroll_officer")).json()
    assert view["current"]["gross"] == target["gross"] and view["history"]
    assert sql("select count(*) from audit.events where action='compensation.read'")[0][0] == before + 1


def test_a_revision_changes_pay_only_after_the_hr_manager_approves(c, target):
    lo, hi = target["band"]
    new = min(hi, target["gross"] + 1000)
    eff = next_open_month_start(target["id"])
    body = {"new_gross": new, "effective_date": eff.isoformat(), "reason": "Annual increment"}
    assert c.post(f"/api/v1/compensation/{target['code']}/revisions", headers=login(c, "hr_executive"), json=body).status_code == 403
    assert c.post(f"/api/v1/compensation/{target['code']}/revisions", headers=login(c, "payroll_officer"), json={**body, "new_gross": hi + 1}).status_code == 422  # outside the band
    r = c.post(f"/api/v1/compensation/{target['code']}/revisions", headers=login(c, "payroll_officer"), json=body)
    assert r.status_code == 201, r.text
    assert c.post(f"/api/v1/compensation/{target['code']}/revisions", headers=login(c, "payroll_officer"), json=body).status_code == 409  # one at a time
    ap = r.json()["approval_id"]
    assert sql("select gross from hr.salary_structures where employee_id=:i", i=target["id"])[0][0] == target["gross"]  # nothing yet
    pending = {p["id"]: p for p in c.get("/api/v1/approvals/pending", headers=login(c, "hr_manager")).json()}
    assert pending[ap]["new_gross"] == new and pending[ap]["current_gross"] == target["gross"]
    assert c.post(f"/api/v1/approvals/{ap}/decide", headers=login(c, "hr_manager"), json={"decision": "approve"}).json()["status"] == "approved"
    assert sql("select gross from hr.salary_structures where employee_id=:i", i=target["id"])[0][0] == new
    assert sql("select new_gross, effective_date from hr.salary_history where employee_id=:i order by id desc limit 1", i=target["id"])[0] == (new, eff)
    view = c.get(f"/api/v1/compensation/{target['code']}", headers=login(c, "payroll_officer")).json()
    assert view["current"]["gross"] == target["gross"] and view["scheduled"][0]["new_gross"] == new  # in force from its date, not before
    earlier = {**body, "effective_date": eff.replace(day=2).isoformat()}
    assert c.post(f"/api/v1/compensation/{target['code']}/revisions", headers=login(c, "payroll_officer"), json=earlier).status_code == 422  # not the 1st
    assert c.post(f"/api/v1/compensation/{target['code']}/revisions", headers=login(c, "payroll_officer"), json={**body, "new_gross": lo}).status_code == 422  # not after the latest


def test_a_revision_cannot_reach_into_a_validated_payroll_month(c, target):
    r = sql("select year, month from hr.payroll_runs where status in ('validated','approved','handed_to_finance') order by year desc, month desc limit 1")
    if not r:
        pytest.skip("no locked payroll month in the seed data")
    y, m = r[0]
    body = {"new_gross": target["gross"] + 500, "effective_date": date(y, m, 1).isoformat(), "reason": "Back pay"}
    out = c.post(f"/api/v1/compensation/{target['code']}/revisions", headers=login(c, "payroll_officer"), json=body)
    assert out.status_code == 422 and "already validated or paid" in out.json()["detail"]


def test_nobody_proposes_their_own_pay_and_the_assistant_never_sees_the_figures(c, target):
    me = code_of("payroll_officer")
    body = {"new_gross": 99999, "effective_date": next_open_month_start(target["id"]).isoformat(), "reason": "A raise for myself"}
    assert c.post(f"/api/v1/compensation/{me}/revisions", headers=login(c, "payroll_officer"), json=body).status_code == 403
    from hr_agent.modules.approvals.service import AGENT_HIDDEN
    assert {"current_gross", "new_gross", "change_pct", "pay_band", "employee_name"} <= AGENT_HIDDEN


def test_an_employee_lists_only_their_own_released_payslips(c):
    rows = c.get("/api/v1/payslips/me", headers=login(c, "employee")).json()
    released = sql("select count(*) from hr.payroll_records p join hr.payroll_runs r on r.id=p.run_id join hr.users u on u.employee_id=p.employee_id "
                   "where lower(u.email)=lower(:e) and r.status='handed_to_finance'", e=USERS["employee"])[0][0]
    assert len(rows) == released and all(set(r) == {"period", "year", "month", "month_name", "net_pay"} for r in rows)


def test_an_hr_managers_own_pay_change_goes_to_their_reporting_manager(c):
    eid, code, mgr = sql("select e.id, e.code, e.manager_id from hr.employees e join hr.users u on u.employee_id=e.id where lower(u.email)=lower(:e)", e=USERS["hr_manager"])[0]
    lo, hi, gross = sql("select g.gross_min, g.gross_max, s.gross from hr.employees e join hr.designations g on g.id=e.designation_id "
                        "left join hr.salary_structures s on s.employee_id=e.id where e.id=:i", i=eid)[0]
    body = {"new_gross": hi if gross != hi else lo, "effective_date": next_open_month_start(eid).isoformat(), "reason": "Annual increment"}
    try:
        r = c.post(f"/api/v1/compensation/{code}/revisions", headers=login(c, "payroll_officer"), json=body)
        if r.status_code == 422:  # nobody above them can approve
            assert mgr is None or "reporting manager" in r.json()["detail"]
            return
        assert r.status_code == 201 and r.json()["approver"] == "their reporting manager"
        assert r.json()["approval_id"] not in {p["id"] for p in c.get("/api/v1/approvals/pending", headers=login(c, "hr_manager")).json()}
        assert sql("select approver_id from approval.requests where id=:i", i=r.json()["approval_id"])[0][0] == mgr
    finally:
        write("delete from approval.requests where type='salary_revision' and payload->>'employee_code'=:c", c=code)


def test_the_worker_knows_every_approval_handler():
    from hr_agent.modules.approvals import handlers  # noqa: F401  (what worker.py imports)
    from hr_agent.modules.approvals.service import HANDLERS
    kinds = {r[0] for r in sql("select distinct type from approval.requests")}
    assert {"salary_revision", "payroll_run", "leave_request", "promotion", "application_decision"} | kinds <= set(HANDLERS)


def test_payslip_and_salary_responses_are_not_cached(c, target):
    assert c.get("/api/v1/payslips/me", headers=login(c, "employee")).headers["cache-control"] == "no-store"
    assert c.get(f"/api/v1/compensation/{target['code']}", headers=login(c, "payroll_officer")).headers["cache-control"] == "no-store"
