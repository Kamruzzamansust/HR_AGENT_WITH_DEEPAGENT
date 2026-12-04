"""HRIS phase H6b: the grievance console (case file with encrypted notes, reassignment) and the read-only HR dashboards' access rules."""
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.main import create_app
from test_api import USERS, login, sql


def write(q, **p):
    with get_engine().begin() as c:
        return c.execute(text(q), p).rowcount


def emp(role):
    return sql("select e.id, e.code from hr.employees e join hr.users u on u.employee_id=e.id where lower(u.email)=lower(:e)", e=USERS[role])[0]


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as client:
        yield client


@pytest.fixture
def case():
    """A case raised by someone other than the test HR staff, with its officer restored afterwards."""
    staff = [emp(r)[0] for r in ("hr_manager", "hr_executive")]
    code, gid, officer = sql("select case_code, id, assigned_officer_id from hr.grievances where employee_id <> all(:s) order by id limit 1", s=staff)[0]
    yield code, gid
    write("delete from hr.grievance_notes where grievance_id=:g", g=gid)
    write("update hr.grievances set assigned_officer_id=:o where id=:g", o=officer, g=gid)
    write("delete from hr.notifications where ref=:r and title='Grievance assigned to you'", r=code)


def test_the_case_file_is_for_its_officer_and_the_hr_manager_and_notes_are_encrypted(c, case):
    code, gid = case
    hrm = login(c, "hr_manager")
    assert c.get(f"/api/v1/grievances/{code}", headers=login(c, "employee")).status_code == 403
    write("update hr.grievances set assigned_officer_id=:o where id=:g", o=emp("hr_manager")[0], g=gid)  # not the HR executive's case
    assert c.get(f"/api/v1/grievances/{code}", headers=login(c, "hr_executive")).status_code == 404
    story = "Met the employee in private; they described repeated remarks in team meetings."
    assert c.post(f"/api/v1/grievances/{code}/notes", headers=hrm, json={"body": story}).status_code == 201
    stored = sql("select body from hr.grievance_notes where grievance_id=:g", g=gid)[0][0]
    assert stored.startswith("v1:") and "remarks" not in stored  # encrypted at rest
    view = c.get(f"/api/v1/grievances/{code}", headers=hrm)
    assert view.status_code == 200 and view.headers["cache-control"] == "no-store" and view.json()["notes"][0]["body"] == story
    assert sql("select count(*) from audit.events where action='grievance.note' and target=:t and coalesce(meta::text, 'null') = 'null'", t=code)[0][0] >= 1  # the audit holds no content


def test_only_the_hr_manager_reassigns_and_the_new_officer_can_work_it(c, case):
    code, gid = case
    hrx = emp("hr_executive")
    assert c.post(f"/api/v1/grievances/{code}/assign", headers=login(c, "hr_executive"), json={"officer_code": hrx[1]}).status_code == 403
    assert c.post(f"/api/v1/grievances/{code}/assign", headers=login(c, "hr_manager"), json={"officer_code": emp("employee")[1]}).status_code == 422
    assert c.post(f"/api/v1/grievances/{code}/assign", headers=login(c, "hr_manager"), json={"officer_code": hrx[1]}).status_code == 200
    assert sql("select assigned_officer_id from hr.grievances where id=:g", g=gid)[0][0] == hrx[0]
    assert c.get(f"/api/v1/grievances/{code}", headers=login(c, "hr_executive")).status_code == 200
    assert hrx[1] in {o["employee_code"] for o in c.get("/api/v1/grievances/officers", headers=login(c, "hr_manager")).json()}


def test_the_hr_dashboards_are_closed_to_other_roles(c):
    for path in ("/api/v1/monitoring/overview", "/api/v1/insights/forecast/headcount", "/api/v1/insights/policy-conflicts", "/api/v1/feedback/summary", "/api/v1/analytics/views"):
        assert c.get(path, headers=login(c, "employee")).status_code == 403, path


def test_the_analytics_page_default_query_runs(c):
    r = c.post("/api/v1/analytics/query", headers=login(c, "hr_manager"), json={"sql": "select * from analytics.v_headcount"})
    assert r.status_code == 200, r.text  # the query the Analytics page starts with


def test_reassignment_refuses_the_complainant_the_same_officer_and_resolved_cases(c, case):
    code, gid = case
    hrm = login(c, "hr_manager")
    complainant = sql("select e.code from hr.grievances g join hr.employees e on e.id=g.employee_id where g.id=:g", g=gid)[0][0]
    assert c.post(f"/api/v1/grievances/{code}/assign", headers=hrm, json={"officer_code": complainant}).status_code == 422
    write("update hr.grievances set assigned_officer_id=:o where id=:g", o=emp("hr_executive")[0], g=gid)
    assert c.post(f"/api/v1/grievances/{code}/assign", headers=hrm, json={"officer_code": emp("hr_executive")[1]}).status_code == 409  # no change
    status = sql("select status, resolved_at from hr.grievances where id=:g", g=gid)[0]
    write("update hr.grievances set status='resolved' where id=:g", g=gid)
    try:
        assert c.post(f"/api/v1/grievances/{code}/assign", headers=hrm, json={"officer_code": emp("hr_manager")[1]}).status_code == 409
    finally:
        write("update hr.grievances set status=:s, resolved_at=:r where id=:g", s=status[0], r=status[1], g=gid)


def test_an_hr_managers_own_grievance_is_not_in_their_queue_and_they_cannot_open_it(c):
    r = c.post("/api/v1/grievances", headers=login(c, "hr_manager"), json={"category": "Other"})
    code = r.json()["case_code"]
    try:
        assert code not in {x["case_code"] for x in c.get("/api/v1/grievances", headers=login(c, "hr_manager")).json()}
        assert code in {x["case_code"] for x in c.get("/api/v1/grievances/mine", headers=login(c, "hr_manager")).json()}
        assert c.get(f"/api/v1/grievances/{code}", headers=login(c, "hr_manager")).status_code == 403
    finally:
        write("delete from hr.notifications where ref=:r", r=code)
        write("delete from hr.grievances where case_code=:c", c=code)


def test_the_database_hides_case_notes_from_everyone_but_the_officer_and_hr_manager(case):
    code, gid = case
    officer, complainant = sql("select assigned_officer_id, employee_id from hr.grievances where id=:g", g=gid)[0]
    write("insert into hr.grievance_notes (grievance_id, author_id, body, created_at) values (:g,:a,'v1:x',now())", g=gid, a=officer)

    def visible(role, emp_id):
        with get_engine().begin() as conn:
            conn.execute(text("select set_config('app.role', :r, true), set_config('app.employee_id', :e, true)"), {"r": role, "e": str(emp_id)})
            conn.execute(text("SET LOCAL ROLE hr_grievance_reader"))
            return conn.execute(text("select count(*) from hr.grievance_notes where grievance_id=:g"), {"g": gid}).scalar()
    assert visible("employee", complainant) == 0  # the person who raised it does not read the officer's notes
    assert visible("hr_executive", officer) == 1
    assert visible("hr_manager", emp("hr_manager")[0]) == 1
