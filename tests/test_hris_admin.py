"""HRIS phase H7a: the audit log viewer and login administration (role elevation through the HR manager)."""
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.main import create_app
from hr_agent.modules.knowledge import library
from test_api import USERS, login, sql


def write(q, **p):
    with get_engine().begin() as c:
        return c.execute(text(q), p).rowcount


def user(role):
    return sql("select u.id, u.role, e.id, e.code from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=lower(:e)", e=USERS[role])[0]


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as client:
        yield client


@pytest.fixture
def restore():
    """Put every test login's role and switch back, and drop role requests, whatever the test did."""
    before = {r: user(r) for r in USERS}
    yield
    for uid, role, _, code in before.values():
        write("update hr.users set role=:r, is_active=true where id=:i", r=role, i=uid)
        write("delete from approval.requests where type='role_grant' and payload->>'employee_code'=:c", c=code)


def test_the_audit_log_is_for_the_hr_manager_and_the_sysadmin_and_reading_it_is_logged(c):
    assert c.get("/api/v1/admin/audit", headers=login(c, "employee")).status_code == 403
    assert c.get("/api/v1/admin/audit", headers=login(c, "hr_executive")).status_code == 403
    before = sql("select count(*) from audit.events where action='audit.read'")[0][0]
    page = c.get("/api/v1/admin/audit?action=auth&page_size=5", headers=login(c, "sysadmin"))
    assert page.status_code == 200 and page.headers["cache-control"] == "no-store"
    assert all(r["action"].startswith("auth") for r in page.json()["items"]) and page.json()["page_size"] == 5
    assert c.get("/api/v1/admin/audit", headers=login(c, "hr_manager")).status_code == 200
    assert sql("select count(*) from audit.events where action='audit.read'")[0][0] == before + 2


def test_a_switched_off_login_is_refused_and_nobody_changes_their_own(c, restore):
    sysadmin = login(c, "sysadmin")
    assert c.get("/api/v1/admin/users", headers=login(c, "hr_manager")).status_code == 403
    mgr = user("manager")
    h = login(c, "manager")
    assert c.patch(f"/api/v1/admin/users/{mgr[0]}", headers=sysadmin, json={"is_active": False, "reason": "Laptop lost"}).json()["status"] == "done"
    assert c.get("/api/v1/me", headers=h).status_code == 401  # the token is still valid; the login is not
    assert c.patch(f"/api/v1/admin/users/{user('sysadmin')[0]}", headers=sysadmin, json={"role": "employee"}).status_code == 403


def test_lowering_a_role_is_immediate_and_raising_one_waits_for_the_hr_manager(c, restore):
    sysadmin = login(c, "sysadmin")
    mgr, emp = user("manager"), user("employee")
    assert c.patch(f"/api/v1/admin/users/{mgr[0]}", headers=sysadmin, json={"role": "employee"}).json()["status"] == "done"
    assert user("manager")[1] == "employee"
    r = c.patch(f"/api/v1/admin/users/{emp[0]}", headers=sysadmin, json={"role": "hr_executive", "reason": "Joined the HR team"}).json()
    assert r["approval_id"] and user("employee")[1] == "employee"  # nothing changes yet
    assert c.patch(f"/api/v1/admin/users/{emp[0]}", headers=sysadmin, json={"role": "payroll_officer", "reason": "Moving to payroll"}).status_code == 409  # one at a time
    item = next(a for a in c.get("/api/v1/approvals/pending", headers=login(c, "hr_manager")).json() if a["id"] == r["approval_id"])
    assert item["from_role"] == "employee" and item["to_role"] == "hr_executive"
    assert c.post(f"/api/v1/approvals/{r['approval_id']}/decide", headers=login(c, "hr_manager"), json={"decision": "approve"}).json()["status"] == "approved"
    assert user("employee")[1] == "hr_executive"


def test_the_last_hr_manager_cannot_be_switched_off_or_moved_and_nobody_approves_their_own_access(c, restore):
    sysadmin, hrm = login(c, "sysadmin"), user("hr_manager")
    assert c.patch(f"/api/v1/admin/users/{hrm[0]}", headers=sysadmin, json={"is_active": False}).status_code == 409  # the only HR manager
    assert c.patch(f"/api/v1/admin/users/{hrm[0]}", headers=sysadmin, json={"role": "employee"}).status_code == 409
    assert c.patch(f"/api/v1/admin/users/{user('employee')[0]}", headers=sysadmin, json={"role": "hr_executive", "reason": ""}).status_code == 422  # a reason is required
    write("update hr.users set role='hr_manager' where id=:i", i=user("hr_executive")[0])  # a second HR manager exists now
    r = c.patch(f"/api/v1/admin/users/{hrm[0]}", headers=sysadmin, json={"role": "sysadmin", "reason": "Covering for IT"}).json()
    assert c.post(f"/api/v1/approvals/{r['approval_id']}/decide", headers=login(c, "hr_manager"), json={"decision": "approve"}).status_code == 403
    assert user("hr_manager")[1] == "hr_manager"


def test_a_new_login_with_a_privileged_role_starts_as_employee(c, restore):
    eid, code = sql("select e.id, e.code from hr.employees e where e.status='onboarding' and not exists (select 1 from hr.users u where u.employee_id=e.id) order by e.id limit 1")[0]  # new hires get their login before day one
    try:
        r = c.post("/api/v1/admin/users", headers=login(c, "sysadmin"), json={"employee_code": code, "email": "test.newlogin@company.example", "role": "payroll_officer", "reason": "New payroll hire"})
        assert r.status_code == 201 and r.json()["role"] == "employee" and r.json()["approval_id"]
        assert c.post("/api/v1/admin/users", headers=login(c, "sysadmin"), json={"employee_code": code, "email": "other@company.example"}).status_code == 409
    finally:
        write("delete from approval.requests where type='role_grant' and payload->>'employee_code'=:c", c=code)
        write("delete from hr.users where employee_id=:e", e=eid)


def test_an_upload_stuck_while_indexing_is_marked_failed():
    doc = sql("select id, index_status, indexing_started_at from rag.documents order by id limit 1")[0]
    write("update rag.documents set index_status='indexing', indexing_started_at=now() - interval '2 hours' where id=:i", i=doc[0])
    try:
        assert library.fail_stuck() >= 1
        assert sql("select index_status from rag.documents where id=:i", i=doc[0])[0][0] == "failed"
    finally:
        write("update rag.documents set index_status=:s, indexing_started_at=:t where id=:i", s=doc[1], t=doc[2], i=doc[0])


def test_my_recent_report_jobs(c):
    assert c.get("/api/v1/reports/jobs", headers=login(c, "employee")).status_code == 403
    assert isinstance(c.get("/api/v1/reports/jobs", headers=login(c, "hr_manager")).json(), list)
