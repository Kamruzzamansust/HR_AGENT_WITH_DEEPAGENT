"""HRIS phase H3a: the directory, the 360 view and its field groups, HR create and edit, the org chart and master data."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.core import clock, crypto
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


def test_directory_hides_hr_columns_and_former_staff_from_employees(c):
    page = c.get("/api/v1/employees?page_size=5", headers=login(c, "employee")).json()
    assert page["total"] > 5 and len(page["items"]) == 5 and all("status" not in r for r in page["items"])
    assert c.get("/api/v1/employees?status=resigned", headers=login(c, "employee")).json()["total"] == page["total"]  # filter ignored: current staff only
    hr = c.get("/api/v1/employees?page_size=5", headers=login(c, "hr_executive")).json()
    assert all("status" in r for r in hr["items"])


def test_directory_search_and_paging(c):
    h = login(c, "employee")
    me = code_of("employee")
    found = c.get(f"/api/v1/employees?q={me}", headers=h).json()
    assert [r["employee_code"] for r in found["items"]] == [me]
    p1 = c.get("/api/v1/employees?page=1&page_size=3", headers=h).json()["items"]
    p2 = c.get("/api/v1/employees?page=2&page_size=3", headers=h).json()["items"]
    assert not {r["employee_code"] for r in p1} & {r["employee_code"] for r in p2}
    assert c.get("/api/v1/employees?page_size=500", headers=h).status_code == 422


def test_360_view_shows_each_group_only_to_who_may_see_it(c):
    mgr = code_of("manager")
    report = sql("select code from hr.employees where manager_id=(select id from hr.employees where code=:m) and status in ('active','probation') limit 1", m=mgr)[0][0]
    stranger = sql("select code from hr.employees where code not in (:a,:b) and manager_id <> (select id from hr.employees where code=:m) "
                   "and status='active' limit 1", a=mgr, b=report, m=mgr)[0][0]
    as_manager = c.get(f"/api/v1/employees/{report}", headers=login(c, "manager")).json()
    assert as_manager["sections"] == ["basic", "employment"] and "personal" not in as_manager and "restricted" not in as_manager
    as_colleague = c.get(f"/api/v1/employees/{stranger}", headers=login(c, "manager")).json()
    assert as_colleague["sections"] == ["basic"]
    me = c.get(f"/api/v1/employees/{code_of('employee')}", headers=login(c, "employee")).json()
    assert {"employment", "personal"} <= set(me["sections"]) and "restricted" not in me
    hr_exec = c.get(f"/api/v1/employees/{stranger}", headers=login(c, "hr_executive")).json()
    assert "personal" in hr_exec and "restricted" not in hr_exec


def test_restricted_fields_are_masked_and_the_hr_read_is_audited(c):
    target = code_of("employee")
    before = sql("select count(*) from audit.events where action='employee.read'")[0][0]
    view = c.get(f"/api/v1/employees/{target}", headers=login(c, "hr_manager")).json()
    plain = crypto.decrypt(sql("select bank_account from hr.employees where code=:c", c=target)[0][0])
    assert view["restricted"]["bank_account"] == "••••" + plain[-4:] and plain not in str(view)
    assert sql("select count(*) from audit.events where action='employee.read'")[0][0] == before + 1


def test_hr_creates_a_new_hire_with_encrypted_ids_and_cannot_change_department_by_edit(c):
    h = login(c, "hr_executive")
    dept, desig = sql("select d.code, g.id from hr.designations g join hr.departments d on d.id=g.department_id order by g.id limit 1")[0]
    body = {"full_name": "Test Newhire", "email": "test.newhire@meghnadigital.example", "phone": "+88001000999999", "gender": "female",
            "date_of_birth": "1998-04-02", "department_code": dept, "designation_id": desig, "work_location": "Dhaka",
            "join_date": (clock.today() + timedelta(days=14)).isoformat(), "employment_type": "permanent",
            "nid_number": "[FAKE-NID-9999]", "tin_number": "[FAKE-TIN-9999]", "bank_account": "[FAKE-ACCT-9999]"}
    r = c.post("/api/v1/employees", headers=h, json=body)
    assert r.status_code == 201, r.text
    code = r.json()["employee_code"]
    try:
        assert r.json()["status"] == "onboarding" and r.json()["warnings"] == []
        nid, acct, idx = sql("select nid_number, bank_account, bank_account_index from hr.employees where code=:c", c=code)[0]
        assert nid.startswith(crypto.PREFIX) and crypto.decrypt(acct) == "[FAKE-ACCT-9999]" and idx == crypto.blind_index("[FAKE-ACCT-9999]")
        assert c.post("/api/v1/employees", headers=h, json=body).status_code == 409  # same work email
        assert c.patch(f"/api/v1/employees/{code}", headers=h, json={"department_code": "XX"}).status_code == 422  # not an edit: a workflow
        edited = c.patch(f"/api/v1/employees/{code}", headers=h, json={"work_location": "Chattogram"}).json()
        assert edited["work_location"] == "Chattogram"
        meta = sql("select meta from audit.events where action='employee.update' and target=(select 'employee:' || id from hr.employees where code=:c)", c=code)[0][0]
        assert meta == {"fields": ["work_location"]}  # names of fields, never values
    finally:
        write("delete from hr.employees where code=:c", c=code)


def test_only_hr_creates_and_designation_must_match_department(c):
    other_dept, desig = sql("select d.code, g.id from hr.designations g join hr.departments d on d.id<>g.department_id order by g.id limit 1")[0]
    body = {"full_name": "Test Mismatch", "email": "test.mismatch@meghnadigital.example", "phone": "+88001000999998", "gender": "male",
            "date_of_birth": "1995-01-01", "department_code": other_dept, "designation_id": desig, "work_location": "Dhaka",
            "join_date": clock.today().isoformat(), "employment_type": "permanent"}
    assert c.post("/api/v1/employees", headers=login(c, "employee"), json=body).status_code == 403
    assert c.post("/api/v1/employees", headers=login(c, "hr_executive"), json=body).status_code == 422
    contract = {**body, "employment_type": "contract"}
    assert c.post("/api/v1/employees", headers=login(c, "hr_executive"), json=contract).status_code == 422  # contract needs an end date


def test_org_chart_for_staff_not_for_the_sysadmin(c):
    nodes = c.get("/api/v1/org/chart", headers=login(c, "employee")).json()
    assert len(nodes) > 10 and sum(1 for n in nodes if n["manager_code"] is None) >= 1
    assert c.get("/api/v1/org/chart", headers=login(c, "sysadmin")).status_code == 403


def test_master_data_reads_for_all_changes_for_the_hr_manager_only(c):
    lists = c.get("/api/v1/masterdata", headers=login(c, "employee")).json()
    assert lists["departments"] and all("gross_min" not in d for d in lists["designations"])
    assert all("gross_min" in d for d in c.get("/api/v1/masterdata", headers=login(c, "hr_manager")).json()["designations"])
    assert c.post("/api/v1/masterdata/departments", headers=login(c, "hr_executive"), json={"code": "TST", "name": "Test"}).status_code == 403
    assert {"name", "category"} <= set(lists["skills"][0])
    assert c.post("/api/v1/masterdata/skills", headers=login(c, "hr_executive"), json={"name": "Test Skill", "category": "tech"}).status_code == 403
    assert c.post("/api/v1/masterdata/skills", headers=login(c, "hr_manager"), json={"name": lists["skills"][0]["name"].upper(), "category": "tech"}).status_code == 409
    h = login(c, "hr_manager")
    made = c.post("/api/v1/masterdata/departments", headers=h, json={"code": "TST", "name": "Test department"})
    try:
        assert made.status_code == 201
        assert c.post("/api/v1/masterdata/departments", headers=h, json={"code": "tst", "name": "Again"}).status_code == 409
    finally:
        write("delete from hr.departments where code='TST'")


def test_holidays_change_only_in_the_future(c):
    h = login(c, "hr_manager")
    assert c.post("/api/v1/masterdata/holidays", headers=h, json={"day": clock.today().isoformat(), "name": "Too late"}).status_code == 422
    day = clock.today() + timedelta(days=300)
    while sql("select 1 from hr.holidays where holiday_date=:d", d=day):
        day += timedelta(days=1)
    assert c.post("/api/v1/masterdata/holidays", headers=h, json={"day": day.isoformat(), "name": "Test holiday"}).status_code == 201
    assert c.delete(f"/api/v1/masterdata/holidays/{day.isoformat()}", headers=h).json() == {"removed": day.isoformat()}
