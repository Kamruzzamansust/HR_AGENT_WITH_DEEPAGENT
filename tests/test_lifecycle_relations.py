"""Phase 5 exit checks: a full onboarding is tracked to completion, offboarding and transfers go through approval, grievances are intake-only and leak-proof.

Temporary employees (EMP-TST*) are created per test and removed afterwards, and every row a test adds is deleted, so the database ends as it began.
"""
import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted, tool_call
from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.subagents import employee_lifecycle, employee_relations
from hr_agent.core import clock, db
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.announcements import service as announcements
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.employees import tasks as employee_tasks
from hr_agent.modules.grievances import service as grievances
from hr_agent.modules.lifecycle import service as lifecycle
from hr_agent.modules.lifecycle import terminations
from hr_agent.modules.lifecycle.templates import TEMPLATES
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import settlement

TODAY = date(2026, 11, 27)
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
HR_EXEC, HR_MANAGER, EMPLOYEE, MANAGER, PAYROLL, SYSADMIN = (USERS[k] for k in ("hr_executive", "hr_manager", "employee", "manager", "payroll_officer", "sysadmin"))
TABLES = ["hr.terminations", "hr.workflows", "hr.hr_tasks", "hr.notifications", "hr.grievances", "hr.announcements", "approval.requests", "hr.employment_history", "hr.users"]


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


def ctx_in(dept: str, role: str | None = None, skip: int = 0) -> HRRequestContext:
    r = q("select u.email from hr.users u join hr.employees e on e.id=u.employee_id join hr.departments d on d.id=e.department_id where d.code=:d and e.status='active' "
          "and (cast(:r as text) is null or u.role=:r) order by e.id offset :o limit 1", d=dept, r=role, o=skip)[0][0]
    return ctx_of(r)


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in TABLES}
    emps = q("select id, status, probation_end, exit_date, department_id, manager_id from hr.employees")
    tasks = q("select id, status, completed_at, completed_by_id from hr.hr_tasks")
    wfs = q("select id, status, completed_at from hr.workflows")
    gr = q("select id, status, acknowledged_at, resolved_at, acknowledge_by from hr.grievances")
    yield
    with get_engine().begin() as c:
        for t in ("hr.terminations", "hr.hr_tasks", "hr.workflows", "hr.notifications", "hr.grievances", "hr.announcements", "approval.requests", "hr.employment_history", "hr.users"):
            c.execute(text(f"delete from {t} where id > :i"), {"i": mx[t]})
        c.execute(text("delete from hr.hr_tickets where employee_id in (select id from hr.employees where code like 'EMP-TST%')"))
        c.execute(text("delete from hr.employees where code like 'EMP-TST%'"))
        c.execute(text("update hr.employees set status=:s, probation_end=:p, exit_date=:x, department_id=:d, manager_id=:m where id=:i"),
                  [{"i": e[0], "s": e[1], "p": e[2], "x": e[3], "d": e[4], "m": e[5]} for e in emps if e[0] <= max(x[0] for x in emps)])
        c.execute(text("update hr.hr_tasks set status=:s, completed_at=:a, completed_by_id=:b where id=:i"), [{"i": t[0], "s": t[1], "a": t[2], "b": t[3]} for t in tasks])
        c.execute(text("update hr.workflows set status=:s, completed_at=:a where id=:i"), [{"i": w[0], "s": w[1], "a": w[2]} for w in wfs])
        c.execute(text("update hr.grievances set status=:s, acknowledged_at=:a, resolved_at=:r, acknowledge_by=:b where id=:i"), [{"i": g[0], "s": g[1], "a": g[2], "r": g[3], "b": g[4]} for g in gr])


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def hdr(c, email):
    return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}


def make_employee(code, *, status="active", etype="permanent", join="2025-01-01", dept="ENG", manager_code="EMP-004", user=False) -> int:
    with get_engine().begin() as conn:
        eid = conn.execute(text(
            "insert into hr.employees (code, full_name, email, phone, gender, date_of_birth, department_id, designation_id, manager_id, shift_id, work_location, join_date, employment_type, status, "
            "nid_number, tin_number, bank_account) select cast(:c as varchar), 'Test Person', lower(cast(:c as varchar)) || '@meghnadigital.example', '[FAKE-PHONE]', 'female', date '1995-05-05', (select id from hr.departments where code=:d), "
            "designation_id, (select id from hr.employees where code=:m), shift_id, work_location, cast(:j as date), cast(:t as varchar), cast(:s as varchar), '[FAKE-NID-TST]', '[FAKE-TIN-TST]', '[FAKE-ACCT-TST]' "
            "from hr.employees where code='EMP-100' returning id"), {"c": code, "d": dept, "m": manager_code, "j": join, "t": etype, "s": status}).scalar_one()
        if user:
            conn.execute(text("insert into hr.users (employee_id, email, role) values (:e, lower(cast(:c as varchar)) || '@meghnadigital.example', 'employee')"), {"e": eid, "c": code})
    return eid


def decide(c, ap, decision="approve", email=HR_MANAGER):
    return c.post(f"/api/v1/approvals/{ap}/decide", json={"decision": decision}, headers=hdr(c, email))


def finish_all_tasks(c, code, kind, who_for=None):
    """Complete every open task of a workflow as a person from the owning department. Returns the last result."""
    owners = {"HR": ctx_in("HR", "hr_executive"), "IT": ctx_in("ITA", "employee"), "ADMIN": ctx_in("ITA", "employee", 1), "FIN": ctx_in("FIN", "employee")}
    wf = call(c, lifecycle.get_workflow, ctx_of(HR_EXEC), employee_code=code, kind=kind)
    res = None
    for t in wf["tasks"]:
        if t["status"] == "open":
            res = call(c, lifecycle.complete_task, owners[t["owner_department"]], t["id"])
    return res


# ---- workflows: reading and starting ---------------------------------------------------------------------------------------
def test_seeded_runs_are_tracked_as_workflows(c):
    wfs = {(w["kind"], w["employee_code"]): w for w in call(c, lifecycle.list_workflows, ctx_of(HR_EXEC))}
    assert wfs[("onboarding", "EMP-059")]["tasks_done"] == 3 and wfs[("onboarding", "EMP-059")]["tasks_total"] == 8
    assert wfs[("offboarding", "EMP-057")]["tasks_total"] == 6 and wfs[("onboarding", "EMP-108")]["tasks_done"] == 0
    assert wfs[("offboarding", "EMP-057")]["overdue_tasks"] >= 1  # due dates in November are past on the 27th


def test_start_onboarding_creates_the_checklist_anchored_on_the_join_date(c):
    make_employee("EMP-TST1", status="onboarding", join="2026-12-15")
    r = call(c, lifecycle.start_onboarding, ctx_of(HR_EXEC), "EMP-TST1")
    assert r["tasks"] == len(TEMPLATES["onboarding"][1]) == 9
    wf = call(c, lifecycle.get_workflow, ctx_of(HR_EXEC), employee_code="EMP-TST1")
    dues = {t["title"]: t["due_date"].isoformat() for t in wf["tasks"]}
    assert dues["Collect NID and certificates"] == "2026-12-09" and dues["Schedule orientation"] == "2026-12-15" and dues["Assign onboarding training"] == "2026-12-16"
    assert {t["owner_department"] for t in wf["tasks"]} == {"HR", "IT", "ADMIN"}
    mgr = q("select manager_id from hr.employees where code='EMP-TST1'")[0][0]
    assert q("select count(*) from hr.notifications where employee_id=:m and ref=:r", m=mgr, r=f"workflow:{r['workflow_id']}")[0][0] == 1


def test_onboarding_start_rules(c):
    make_employee("EMP-TST1", status="active")
    hr = ctx_of(HR_EXEC)
    with pytest.raises(Invalid, match="not 'onboarding'"):
        call(c, lifecycle.start_onboarding, hr, "EMP-TST1")
    with pytest.raises(Conflict, match="already has an open"):
        call(c, lifecycle.start_onboarding, hr, "EMP-059")  # seeded run in progress
    with pytest.raises(NotFound):
        call(c, lifecycle.start_onboarding, hr, "EMP-999")
    for who in (EMPLOYEE, MANAGER, HR_MANAGER, PAYROLL):
        with pytest.raises(Forbidden):
            call(c, lifecycle.start_onboarding, ctx_of(who), "EMP-TST1")


def test_onboarding_is_tracked_to_completion_and_only_then_changes_the_employee(c):
    eid = make_employee("EMP-TST1", status="onboarding", join="2026-12-15")
    call(c, lifecycle.start_onboarding, ctx_of(HR_EXEC), "EMP-TST1")
    st = lambda: q("select status, probation_end from hr.employees where id=:i", i=eid)[0]  # noqa: E731
    owners = {"HR": ctx_in("HR", "hr_executive"), "IT": ctx_in("ITA", "employee"), "ADMIN": ctx_in("ITA", "employee", 1)}
    wf = call(c, lifecycle.get_workflow, ctx_of(HR_EXEC), employee_code="EMP-TST1")
    last = None
    for i, t in enumerate(wf["tasks"]):
        last = call(c, lifecycle.complete_task, owners[t["owner_department"]], t["id"])
        assert last["tasks_done"] == i + 1
        if i < len(wf["tasks"]) - 1:
            assert st()[0] == "onboarding" and not q("select 1 from hr.users where employee_id=:i", i=eid)  # nothing changes until the last task
    assert last["workflow_completed"] and st() == ("probation", date(2027, 6, 13))  # 15 Dec 2026 plus 180 days
    assert q("select role from hr.users where employee_id=:i", i=eid) == [("employee",)] and q("select count(*) from hr.employment_history where employee_id=:i and event_type='join'", i=eid)[0][0] == 1
    assert q("select status from hr.workflows where employee_id=:i", i=eid) == [("completed",)]
    assert c.get("/api/v1/me", headers=hdr(c, "emp-tst1@meghnadigital.example")).json()["role"] == "employee"  # they can now sign in
    assert q("select count(*) from hr.notifications where kind='workflow' and body like '%EMP-TST1%complete%'")[0][0] >= 1


def test_contract_staff_become_active_not_probation(c):
    eid = make_employee("EMP-TST1", status="onboarding", etype="contract", join="2026-12-15")
    call(c, lifecycle.start_onboarding, ctx_of(HR_EXEC), "EMP-TST1")
    finish_all_tasks(c, "EMP-TST1", "onboarding")
    assert q("select status, probation_end from hr.employees where id=:i", i=eid) == [("active", None)]


# ---- who may complete a task ---------------------------------------------------------------------------------------------------
def test_a_task_can_only_be_completed_from_its_owning_department(c):
    make_employee("EMP-TST1", status="onboarding", join="2026-12-15")
    call(c, lifecycle.start_onboarding, ctx_of(HR_EXEC), "EMP-TST1")
    wf = call(c, lifecycle.get_workflow, ctx_of(HR_EXEC), employee_code="EMP-TST1")
    tid = {t["title"]: t["id"] for t in wf["tasks"]}
    it_task, hr_task = tid["Allocate laptop"], tid["Prepare appointment letter"]
    sales = ctx_in("SAL", "employee")
    for who in (sales, ctx_of(PAYROLL), ctx_of(EMPLOYEE), ctx_of(MANAGER)):  # not IT, not HR
        with pytest.raises(NotFound):
            call(c, lifecycle.complete_task, who, it_task)
    with pytest.raises(NotFound):
        call(c, lifecycle.complete_task, ctx_in("ITA", "employee"), hr_task)  # IT staff cannot do HR's task
    assert call(c, lifecycle.complete_task, ctx_of(SYSADMIN), it_task)["tasks_done"] == 1  # sysadmin sits in IT & Admin
    with pytest.raises(Conflict, match="already done"):
        call(c, lifecycle.complete_task, ctx_in("ITA", "employee"), it_task)
    assert call(c, lifecycle.complete_task, ctx_of(HR_MANAGER), tid["Allocate workstation"])["tasks_done"] == 2  # the HR manager may complete any task
    assert call(c, lifecycle.complete_task, ctx_in("HR", "employee") if q("select 1 from hr.users u join hr.employees e on e.id=u.employee_id join hr.departments d on d.id=e.department_id where d.code='HR' and u.role='employee'") else ctx_of(HR_EXEC), hr_task)["tasks_done"] == 3
    with pytest.raises(NotFound):
        call(c, lifecycle.complete_task, ctx_of(HR_EXEC), 99999999)


def test_my_tasks_shows_only_the_departments_open_tasks(c):
    make_employee("EMP-TST1", status="onboarding", join="2026-12-15")
    call(c, lifecycle.start_onboarding, ctx_of(HR_EXEC), "EMP-TST1")
    it = call(c, lifecycle.my_tasks, ctx_in("ITA", "employee"))
    assert it and {t["owner_department"] for t in it} <= {"IT", "ADMIN"}
    assert {t["owner_department"] for t in call(c, lifecycle.my_tasks, ctx_in("FIN", "employee"))} <= {"FIN"}
    assert call(c, lifecycle.my_tasks, ctx_in("SAL", "employee")) == []
    with pytest.raises(Forbidden):
        call(c, lifecycle.my_tasks, ctx_in("ITA", "employee"), scope="all")
    assert {t["owner_department"] for t in call(c, lifecycle.my_tasks, ctx_of(HR_EXEC), scope="all")} >= {"HR", "IT", "ADMIN", "FIN"}


def test_task_api_completes_and_refuses_over_http(c):
    make_employee("EMP-TST1", status="onboarding", join="2026-12-15")
    call(c, lifecycle.start_onboarding, ctx_of(HR_EXEC), "EMP-TST1")
    it = ctx_in("ITA", "employee")
    tasks = c.get("/api/v1/tasks", headers=hdr(c, it.email)).json()
    t = next(x for x in tasks if x["title"] == "Allocate laptop" and x["employee_code"] == "EMP-TST1")
    assert c.post(f"/api/v1/tasks/{t['id']}/complete", json={}, headers=hdr(c, ctx_in("SAL", "employee").email)).status_code == 404
    ok = c.post(f"/api/v1/tasks/{t['id']}/complete", json={"note": "Laptop L-2201 issued"}, headers=hdr(c, it.email))
    assert ok.status_code == 200 and ok.json()["tasks_done"] == 1
    assert c.post(f"/api/v1/tasks/{t['id']}/complete", json={}, headers=hdr(c, it.email)).status_code == 409


# ---- offboarding (proposal -> approval -> tasks -> completion) -------------------------------------------------------------------------
def test_offboarding_preview_uses_the_notice_rules_and_shows_no_money(c):
    make_employee("EMP-TST1", status="probation")
    make_employee("EMP-TST2", etype="permanent")
    make_employee("EMP-TST3", etype="contract")
    hr = ctx_of(HR_EXEC)
    p1 = call(c, lifecycle.preview_offboarding, hr, "EMP-TST1", date(2026, 11, 20))
    p2 = call(c, lifecycle.preview_offboarding, hr, "EMP-TST2", date(2026, 11, 20))
    p3 = call(c, lifecycle.preview_offboarding, hr, "EMP-TST3", date(2026, 11, 20))
    assert (p1["notice_days"], p1["tentative_last_working_day"]) == (14, date(2026, 12, 4)) and (p2["notice_days"], p2["tentative_last_working_day"]) == (60, date(2027, 1, 19))
    assert p3["notice_days"] is None and p3["tentative_last_working_day"] is None and "contract" in p3["note"].lower()
    assert not any(k for k in p2 if any(w in k for w in ("salary", "gross", "settlement", "pay", "bdt")))
    with pytest.raises(Invalid, match="not an active"):
        call(c, lifecycle.preview_offboarding, hr, "EMP-057", date(2026, 11, 20))


def test_propose_offboarding_validation(c):
    make_employee("EMP-TST1")
    make_employee("EMP-TST3", etype="contract")
    hr = ctx_of(HR_EXEC)
    prop = lambda code="EMP-TST1", rd=date(2026, 11, 20), lwd=None, who=hr: call(c, lifecycle.propose_offboarding, who, code, rd, lwd)  # noqa: E731
    with pytest.raises(Invalid, match="future"):
        prop(rd=date(2026, 12, 1))
    with pytest.raises(Invalid, match="days ago"):
        prop(rd=date(2026, 6, 1))
    with pytest.raises(Invalid, match="before the resignation"):
        prop(lwd=date(2026, 11, 1))
    with pytest.raises(Invalid, match="Contract staff"):
        prop(code="EMP-TST3")
    with pytest.raises(Invalid, match="not an active"):
        prop(code="EMP-057")
    with pytest.raises(NotAllowed, match="own offboarding"):
        prop(code=hr and q("select code from hr.employees where id=:i", i=hr.employee_id)[0][0])
    for who in (HR_MANAGER, MANAGER, EMPLOYEE, PAYROLL):  # only HR executives propose; the HR manager decides
        with pytest.raises(Forbidden):
            prop(who=ctx_of(who))
    r = prop(lwd=date(2026, 12, 10))  # notice would end 20 Jan: a shortfall the approver must see
    assert r["status"] == "pending" and r["notice_shortfall_days"] == 40
    with pytest.raises(Conflict, match="already"):
        prop()


def test_offboarding_changes_nothing_until_approved_then_tracks_to_resigned(c):
    eid = make_employee("EMP-TST1", user=True)
    r = call(c, lifecycle.propose_offboarding, ctx_of(HR_EXEC), "EMP-TST1", date(2026, 11, 20), date(2026, 12, 4))
    ap = r["approval_id"]
    assert q("select status, exit_date from hr.employees where id=:i", i=eid) == [("active", None)] and not q("select 1 from hr.workflows where employee_id=:i", i=eid)
    assert decide(c, ap, email=HR_EXEC).status_code == 403  # HR executives cannot decide
    view = c.get(f"/api/v1/approvals/{ap}", headers=hdr(c, HR_MANAGER)).json()
    assert view["employee_name"] == "Test Person" and view["last_working_day"] == "2026-12-04" and "Return laptop and assets" in view["tasks_created"] and "settlement" in view["note"].lower()
    assert decide(c, ap).json()["status"] == "approved"
    assert q("select exit_date from hr.employees where id=:i", i=eid) == [(date(2026, 12, 4),)] and q("select count(*) from hr.employment_history where employee_id=:i and event_type='resignation'", i=eid)[0][0] == 1
    wf = call(c, lifecycle.get_workflow, ctx_of(HR_EXEC), employee_code="EMP-TST1", kind="offboarding")
    assert wf["tasks_total"] == 6 and {t["due_date"].isoformat() for t in wf["tasks"]} == {"2026-12-02", "2026-12-04", "2026-12-05", "2026-12-07", "2026-12-09", "2026-12-11"}
    assert q("select status from hr.employees where id=:i", i=eid) == [("active",)]  # still working until the checklist is done
    assert c.get("/api/v1/me", headers=hdr(c, "emp-tst1@meghnadigital.example")).status_code == 200
    finish_all_tasks(c, "EMP-TST1", "offboarding")
    assert q("select status from hr.employees where id=:i", i=eid) == [("resigned",)]
    assert c.get("/api/v1/me", headers=hdr(c, "emp-tst1@meghnadigital.example")).status_code == 401  # access to this system has ended


def test_rejected_or_stale_offboarding_does_nothing(c):
    eid = make_employee("EMP-TST1")
    ap = call(c, lifecycle.propose_offboarding, ctx_of(HR_EXEC), "EMP-TST1", date(2026, 11, 20), date(2026, 12, 4))["approval_id"]
    assert decide(c, ap, "reject").json()["status"] == "rejected" and not q("select 1 from hr.workflows where employee_id=:i", i=eid)
    ap2 = call(c, lifecycle.propose_offboarding, ctx_of(HR_EXEC), "EMP-TST1", date(2026, 11, 20), date(2026, 12, 4))["approval_id"]
    with get_engine().begin() as conn:  # the employee resigned through another route meanwhile
        conn.execute(text("update hr.employees set status='resigned' where id=:i"), {"i": eid})
    assert decide(c, ap2).status_code == 409 and not q("select 1 from hr.workflows where employee_id=:i", i=eid)


# ---- transfers ----------------------------------------------------------------------------------------------------------------------------
def test_transfer_validation_and_end_to_end(c):
    eid = make_employee("EMP-TST1", dept="ENG")
    hr = ctx_of(HR_EXEC)
    new_mgr = q("select e.code from hr.employees e join hr.departments d on d.id=e.department_id where d.code='SAL' and e.status='active' and e.manager_id is not null order by e.id limit 1")[0][0]
    prop = lambda **k: call(c, lifecycle.propose_transfer, hr, **{"employee_code": "EMP-TST1", "to_department_code": "SAL", "effective_date": date(2026, 12, 15), **k})  # noqa: E731
    with pytest.raises(Invalid, match="Unknown department"):
        prop(to_department_code="XXX")
    with pytest.raises(Invalid, match="not a change"):
        prop(to_department_code="ENG")
    with pytest.raises(Invalid, match="effective date"):
        prop(effective_date=date(2026, 11, 1))
    with pytest.raises(Invalid, match="effective date"):
        prop(effective_date=date(2027, 6, 1))
    with pytest.raises(Invalid, match="different, active"):
        prop(to_manager_code="EMP-TST1")
    ap = prop(to_manager_code=new_mgr)["approval_id"]
    with pytest.raises(Conflict, match="already"):
        prop()
    assert q("select d.code from hr.employees e join hr.departments d on d.id=e.department_id where e.id=:i", i=eid) == [("ENG",)]
    assert decide(c, ap).json()["status"] == "approved"
    assert q("select d.code from hr.employees e join hr.departments d on d.id=e.department_id where e.id=:i", i=eid) == [("ENG",)]  # unchanged until the last task
    finish_all_tasks(c, "EMP-TST1", "transfer")
    # dated 2026-12-15: the job record changes then (the daily job applies it); the history answers for both days
    assert q("select d.code from hr.employees e join hr.departments d on d.id=e.department_id where e.id=:i", i=eid) == [("ENG",)]
    employee_tasks.run(today=date(2026, 12, 15))
    row = q("select d.code, m.code from hr.employees e join hr.departments d on d.id=e.department_id join hr.employees m on m.id=e.manager_id where e.id=:i", i=eid)[0]
    assert row == ("SAL", new_mgr)
    assert q("select count(*) from hr.employment_history where employee_id=:i and event_type='transfer'", i=eid)[0][0] == 1
    assert q("select status from hr.workflows where employee_id=:i and kind='transfer'", i=eid) == [("completed",)]


def test_stale_transfer_is_refused_at_approval(c):
    eid = make_employee("EMP-TST1", dept="ENG")
    ap = call(c, lifecycle.propose_transfer, ctx_of(HR_EXEC), "EMP-TST1", "SAL", date(2026, 12, 15))["approval_id"]
    with get_engine().begin() as conn:
        conn.execute(text("update hr.employees set department_id=(select id from hr.departments where code='OPS') where id=:i"), {"i": eid})
    assert decide(c, ap).status_code == 409 and not q("select 1 from hr.workflows where employee_id=:i", i=eid)


# ---- reading scope and what the assistant sees ----------------------------------------------------------------------------------------------
def test_manager_sees_only_workflows_of_direct_reports_and_others_are_refused(c):
    mgr_of_059 = q("select u.email from hr.users u where u.employee_id=(select manager_id from hr.employees where code='EMP-059')")[0][0]
    mine = call(c, lifecycle.list_workflows, ctx_of(mgr_of_059))
    assert {w["employee_code"] for w in mine} == {"EMP-059"}
    assert call(c, lifecycle.list_workflows, ctx_of(MANAGER)) == [] or all(w["employee_code"] != "EMP-059" for w in call(c, lifecycle.list_workflows, ctx_of(MANAGER)))
    with pytest.raises(NotFound):
        call(c, lifecycle.get_workflow, ctx_of(MANAGER), employee_code="EMP-059")
    for who in (EMPLOYEE, PAYROLL, SYSADMIN):
        assert c.get("/api/v1/workflows", headers=hdr(c, who)).status_code == 403
    assert c.get("/api/v1/workflows", headers=hdr(c, HR_EXEC)).status_code == 200


def test_assistant_side_lifecycle_output_has_no_names_or_pay(c):
    from hr_agent.modules.lifecycle import tools as lt
    make_employee("EMP-TST1")
    ap = call(c, lifecycle.propose_offboarding, ctx_of(HR_EXEC), "EMP-TST1", date(2026, 11, 20), date(2026, 12, 4))["approval_id"]
    blob = json.dumps([lt._j(w) for w in call(c, lifecycle.list_workflows, ctx_of(HR_EXEC))], default=str)
    for code in ("EMP-057", "EMP-059", "EMP-108"):
        wf = call(c, lifecycle.get_workflow, ctx_of(HR_EXEC), employee_code=code)
        blob += json.dumps(lt._j({k: v for k, v in wf.items() if k not in ("tasks", "params")}), default=str)
    for (name,) in q("select full_name from hr.employees where code in ('EMP-057','EMP-059','EMP-108','EMP-TST1')"):
        assert name not in blob
    pending = call(c, approvals.list_pending, ctx_of(HR_MANAGER), for_agent=True)
    mine = [x for x in pending if x["id"] == ap][0]
    assert "employee_name" not in mine and mine["employee_code"] == "EMP-TST1"
    assert "employee_name" in [x for x in call(c, approvals.list_pending, ctx_of(HR_MANAGER)) if x["id"] == ap][0]  # the human approver does see it


# ---- grievances ---------------------------------------------------------------------------------------------------------------------------------
def test_registering_records_only_a_category_and_routes_by_the_rules(c):
    emp = ctx_of(EMPLOYEE)
    r = call(c, grievances.register, emp, "Workplace harassment")
    row = q("select severity, assigned_officer_id, summary, status, acknowledge_by from hr.grievances where case_code=:c", c=r["case_code"])[0]
    mgr_id = q("select u.employee_id from hr.users u where u.role='hr_manager'")[0][0]
    assert r["severity"] == "high" and row[1] == mgr_id and row[3] == "open"  # harassment goes straight to the HR manager
    assert row[2] == "Employee raised a concern in category 'Workplace harassment'. Details are taken by the assigned HR officer in confidence."  # generic text, never a story
    assert row[4] == date(2026, 11, 30)  # two working days after Friday 27 Nov (Sunday and Monday)
    low = call(c, grievances.register, emp, "Salary dispute")
    assert low["severity"] == "low" and q("select u.role from hr.users u where u.employee_id=(select assigned_officer_id from hr.grievances where case_code=:c)", c=low["case_code"]) == [("hr_executive",)]
    assert q("select count(*) from hr.notifications where employee_id=:e and ref=:r", e=emp.employee_id, r=r["case_code"])[0][0] == 1  # the employee is told it was recorded
    assert q("select count(*) from hr.notifications where employee_id=:o and ref=:r", o=mgr_id, r=r["case_code"])[0][0] == 1  # and the officer is told it is theirs
    with pytest.raises(Invalid, match="Category"):
        call(c, grievances.register, emp, "My manager shouted at me on Tuesday")  # free text is not a category
    assert q("select count(*) from hr.grievances where summary like '%shouted%'")[0][0] == 0


def test_officer_is_never_the_complainant_and_load_is_balanced(c):
    execs = {r[0] for r in q("select u.employee_id from hr.users u where u.role='hr_executive'")}
    load = lambda: {r[0]: r[1] for r in q("select u.employee_id, count(g.id) from hr.users u left join hr.grievances g on g.assigned_officer_id=u.employee_id and g.status<>'resolved' where u.role='hr_executive' group by 1")}  # noqa: E731
    for _ in range(6):
        before = load()
        case = call(c, grievances.register, ctx_of(EMPLOYEE), "Workplace conflict")["case_code"]
        officer = q("select assigned_officer_id from hr.grievances where case_code=:c", c=case)[0][0]
        assert officer in execs and before[officer] == min(before.values())  # always the least-loaded executive
    ex = ctx_of(HR_EXEC)
    others = [e for e in execs if e != ex.employee_id]
    with get_engine().begin() as conn:  # make the complaining executive the LEAST loaded, so only the conflict-of-interest rule keeps the case away from them
        for o in others:
            for _ in range(3):
                conn.execute(text("insert into hr.grievances (case_code, employee_id, category, severity, status, assigned_officer_id, summary, created_at) values (:c,10,'Other','low','open',:o,'x',now())"),
                             {"c": f"GRV-T{o}{_}", "o": o})
    own = call(c, grievances.register, ex, "Unfair treatment")["case_code"]
    assert q("select assigned_officer_id from hr.grievances where case_code=:c", c=own)[0][0] in others
    hm = ctx_of(HR_MANAGER)
    h = call(c, grievances.register, hm, "Discrimination")["case_code"]  # the HR manager raising a harassment-type concern cannot be routed to themselves
    assert q("select u.role from hr.users u where u.employee_id=(select assigned_officer_id from hr.grievances where case_code=:c)", c=h) == [("hr_executive",)]


def test_who_can_see_which_case(c):
    a = ctx_of(EMPLOYEE)
    other = ctx_in("SAL", "employee")
    case = call(c, grievances.register, a, "Manager-related issues")["case_code"]
    officer_id = q("select assigned_officer_id from hr.grievances where case_code=:c", c=case)[0][0]
    officer = ctx_of(q("select email from hr.users where employee_id=:i", i=officer_id)[0][0])
    other_exec = next(ctx_of(e[0]) for e in q("select u.email from hr.users u where u.role='hr_executive' and u.employee_id<>:o order by u.employee_id", o=officer_id))
    mine = lambda ctx: {x["case_code"] for x in call(c, grievances.my_cases, ctx)}  # noqa: E731
    listed = lambda ctx: {x["case_code"] for x in call(c, grievances.list_cases, ctx)}  # noqa: E731
    assert case in mine(a) and case not in mine(other)  # employees see only their own
    assert case in listed(officer) and case not in listed(other_exec)  # an executive sees only what is assigned to them
    assert case in listed(ctx_of(HR_MANAGER))  # the HR manager sees all
    for who in (MANAGER, PAYROLL, SYSADMIN, EMPLOYEE):
        with pytest.raises(Forbidden):
            call(c, grievances.list_cases, ctx_of(who))
    assert c.get("/api/v1/grievances", headers=hdr(c, EMPLOYEE)).status_code == 403 and c.get("/api/v1/grievances", headers=hdr(c, SYSADMIN)).status_code == 403
    assert c.get("/api/v1/grievances/mine", headers=hdr(c, EMPLOYEE)).status_code == 200
    human = [x for x in call(c, grievances.list_cases, officer) if x["case_code"] == case][0]
    agent = [x for x in call(c, grievances.list_cases, officer, for_agent=True) if x["case_code"] == case][0]
    assert human["employee_code"] == q("select code from hr.employees where id=:i", i=a.employee_id)[0][0] and "employee_code" not in agent


def test_database_row_level_security_enforces_the_same_rule_even_without_the_service(c):
    a = ctx_of(EMPLOYEE)
    case = call(c, grievances.register, a, "Workplace harassment")["case_code"]
    other = ctx_in("SAL", "employee")

    async def raw(ctx, role=None, emp=None):
        async with db.session() as s, s.begin():
            if role is not None:
                await s.execute(text("select set_config('app.role', :r, true)"), {"r": role})
            if emp is not None:
                await s.execute(text("select set_config('app.employee_id', :e, true)"), {"e": str(emp)})
            await s.execute(text("SET LOCAL ROLE hr_grievance_reader"))
            return {r[0] for r in (await s.execute(text("select case_code from hr.grievances"))).all()}
    assert case in call(c, raw, a, a.role, a.employee_id) and case not in call(c, raw, other, other.role, other.employee_id)
    assert call(c, raw, a) == set()  # nothing set: fails closed
    hm = ctx_of(HR_MANAGER)
    assert len(call(c, raw, hm, hm.role, hm.employee_id)) == q("select count(*) from hr.grievances")[0][0]
    ex = ctx_of(HR_EXEC)
    assert case not in call(c, raw, ex, ex.role, ex.employee_id)  # an executive who is neither the complainant nor the officer sees nothing of it


def test_acknowledging_and_resolving_is_a_human_officer_action(c):
    a = ctx_of(EMPLOYEE)
    case = call(c, grievances.register, a, "Workplace conflict")["case_code"]
    officer_id = q("select assigned_officer_id from hr.grievances where case_code=:c", c=case)[0][0]
    officer = ctx_of(q("select email from hr.users where employee_id=:i", i=officer_id)[0][0])
    other_exec = next(ctx_of(e[0]) for e in q("select u.email from hr.users u where u.role='hr_executive' and u.employee_id<>:o order by u.employee_id", o=officer_id))
    with pytest.raises(NotFound):
        call(c, grievances.acknowledge, other_exec, case)  # not theirs
    with pytest.raises(Forbidden):
        call(c, grievances.acknowledge, a, case)  # the complainant cannot handle it
    with get_engine().begin() as conn:
        conn.execute(text("update hr.grievances set acknowledge_by = date '2026-11-26' where case_code=:c"), {"c": case})
    assert [x for x in call(c, grievances.list_cases, officer) if x["case_code"] == case][0]["acknowledge_overdue"] is True
    assert call(c, grievances.acknowledge, officer, case)["status"] == "in_review"
    with pytest.raises(Conflict, match="Already"):
        call(c, grievances.acknowledge, officer, case)
    assert call(c, grievances.set_status, officer, case, "resolved")["status"] == "resolved" and q("select resolved_at is not null from hr.grievances where case_code=:c", c=case) == [(True,)]
    with pytest.raises(Conflict, match="already resolved"):
        call(c, grievances.set_status, officer, case, "in_review")
    n = [x["title"] for x in call(c, notifications.list_mine, a)]
    assert any("acknowledged" in t for t in n) and any("resolved" in t.lower() for t in n)
    assert c.post(f"/api/v1/grievances/{case}/acknowledge", headers=hdr(c, EMPLOYEE)).status_code == 403


def test_a_manager_who_raises_a_case_is_not_the_officer_and_the_hr_manager_cannot_handle_their_own(c):
    hm = ctx_of(HR_MANAGER)
    case = call(c, grievances.register, hm, "Salary dispute")["case_code"]  # routed to an executive, not to themselves
    with pytest.raises(NotAllowed, match="yourself"):
        call(c, grievances.acknowledge, hm, case)


def test_every_read_is_audited(c):
    before = q("select count(*) from audit.events where action in ('grievance.read','grievance.read_own')")[0][0]
    call(c, grievances.my_cases, ctx_of(EMPLOYEE))
    call(c, grievances.list_cases, ctx_of(HR_MANAGER))
    assert q("select count(*) from audit.events where action in ('grievance.read','grievance.read_own')")[0][0] == before + 2


# ---- announcements ----------------------------------------------------------------------------------------------------------------------------------
def test_announcement_is_published_only_after_the_hr_manager_approves(c):
    r = call(c, announcements.draft, ctx_of(HR_EXEC), "Office closed Thursday", "The Dhaka office is closed on Thursday for maintenance. Please work from home.", "all")
    assert not call(c, announcements.list_published, ctx_of(EMPLOYEE)) or all(a["title"] != "Office closed Thursday" for a in call(c, announcements.list_published, ctx_of(EMPLOYEE)))
    view = c.get(f"/api/v1/approvals/{r['approval_id']}", headers=hdr(c, HR_MANAGER)).json()
    assert view["audience_size"] == q("select count(*) from hr.employees where status in ('active','probation')")[0][0] and "maintenance" in view["body"]
    assert decide(c, r["approval_id"], email=HR_EXEC).status_code == 403
    assert decide(c, r["approval_id"]).json()["status"] == "approved"
    assert any(a["title"] == "Office closed Thursday" for a in call(c, announcements.list_published, ctx_of(EMPLOYEE)))
    n = q("select count(*) from hr.notifications where kind='announcement' and title='Office closed Thursday'")[0][0]
    assert n == q("select count(*) from hr.employees where status in ('active','probation')")[0][0]


def test_department_announcements_reach_only_that_department(c):
    r = call(c, announcements.draft, ctx_of(HR_EXEC), "Finance close", "Month-end close starts Monday; submit invoices by Sunday.", "fin")
    decide(c, r["approval_id"])
    assert q("select count(*) from hr.notifications where title='Finance close'")[0][0] == q("select count(*) from hr.employees e join hr.departments d on d.id=e.department_id where d.code='FIN' and e.status in ('active','probation')")[0][0]
    assert any(a["title"] == "Finance close" for a in call(c, announcements.list_published, ctx_in("FIN", "employee")))
    assert all(a["title"] != "Finance close" for a in call(c, announcements.list_published, ctx_in("SAL", "employee")))


def test_announcement_guards(c):
    hr = ctx_of(HR_EXEC)
    for body in ("Call 01712345678 for the keys", "Card 4111 1111 1111 1111 reimbursed", "Account [FAKE-ACCT-0001] updated"):
        with pytest.raises(Invalid, match="looks like"):
            call(c, announcements.draft, hr, "Notice here", body, "all")
    with pytest.raises(Invalid, match="Audience"):
        call(c, announcements.draft, hr, "Notice here", "A plain notice", "XYZ")
    with pytest.raises(Invalid):
        call(c, announcements.draft, hr, "x", "y", "all")
    for who in (EMPLOYEE, MANAGER, HR_MANAGER, PAYROLL):  # drafting is the HR executive's job; the HR manager publishes
        with pytest.raises(Forbidden):
            call(c, announcements.draft, ctx_of(who), "Notice here", "A plain notice", "all")
    with pytest.raises(Forbidden):
        call(c, announcements.publish_direct, hr, "Notice here", "A plain notice", "all")


def test_rejected_or_edited_announcement_is_not_published(c):
    r = call(c, announcements.draft, ctx_of(HR_EXEC), "Rejected one", "This will be rejected by HR.", "all")
    assert decide(c, r["approval_id"], "reject").json()["status"] == "rejected"
    assert q("select status from hr.announcements where title='Rejected one'") == [("rejected",)] and all(a["title"] != "Rejected one" for a in call(c, announcements.list_published, ctx_of(EMPLOYEE)))
    r2 = call(c, announcements.draft, ctx_of(HR_EXEC), "Edited one", "Original approved text for everyone.", "all")
    with get_engine().begin() as conn:
        conn.execute(text("update hr.announcements set body='Something else entirely' where title='Edited one'"))
    assert decide(c, r2["approval_id"]).status_code == 409 and q("select status from hr.announcements where title='Edited one'") == [("pending",)]


def test_hr_manager_can_publish_directly_over_the_api(c):
    ok = c.post("/api/v1/announcements", json={"title": "Eid holiday notice", "body": "Offices are closed for Eid-ul-Adha as per the calendar.", "audience": "all"}, headers=hdr(c, HR_MANAGER))
    assert ok.status_code == 201 and ok.json()["title"] == "Eid holiday notice"
    assert c.post("/api/v1/announcements", json={"title": "Nope nope", "body": "Not allowed here.", "audience": "all"}, headers=hdr(c, HR_EXEC)).status_code == 403
    assert any(a["title"] == "Eid holiday notice" for a in c.get("/api/v1/announcements", headers=hdr(c, EMPLOYEE)).json())


# ---- notifications -----------------------------------------------------------------------------------------------------------------------------------
def test_notifications_are_private_and_can_be_marked_read(c):
    a, b = ctx_of(EMPLOYEE), ctx_in("SAL", "employee")
    call(c, grievances.register, a, "Other")
    mine = c.get("/api/v1/notifications?unread_only=true", headers=hdr(c, EMPLOYEE)).json()
    assert mine and all(not n["read"] for n in mine)
    theirs = c.get("/api/v1/notifications", headers=hdr(c, b.email)).json()
    assert not ({n["id"] for n in mine} & {n["id"] for n in theirs})
    assert c.post("/api/v1/notifications/read", json={"ids": [mine[0]["id"]]}, headers=hdr(c, b.email)).json()["marked"] == 0  # someone else's id is ignored
    assert c.post("/api/v1/notifications/read", json={"ids": [mine[0]["id"]]}, headers=hdr(c, EMPLOYEE)).json()["marked"] == 1
    assert c.post("/api/v1/notifications/read", json={}, headers=hdr(c, EMPLOYEE)).status_code == 200
    assert c.get("/api/v1/notifications?unread_only=true", headers=hdr(c, EMPLOYEE)).json() == []


def test_leave_decisions_notify_the_employee_without_the_reason(c):
    from hr_agent.modules.leave import service as leave
    emp = ctx_of(EMPLOYEE)
    mgr_email = q("select u.email from hr.users u where u.employee_id=(select manager_id from hr.employees where code='EMP-010')")[0][0]
    mx = q("select coalesce(max(id),0) from hr.leave_requests")[0][0]
    max_bal = q("select id, used, pending from hr.leave_balances")
    try:
        r = call(c, leave.submit, emp, "sick", date(2026, 11, 29), date(2026, 11, 29), "Chemotherapy appointment")
        assert decide(c, r["approval_id"], email=mgr_email).json()["status"] == "approved"
        note = [n for n in call(c, notifications.list_mine, emp) if n["kind"] == "leave_decision"][0]
        assert "approved" in note["title"].lower() and "2026-11-29" in note["body"] and "Chemo" not in note["body"] + note["title"]
    finally:
        with get_engine().begin() as conn:
            conn.execute(text("delete from hr.attendance_records where status='leave' and work_date > :t"), {"t": TODAY})
            conn.execute(text("delete from hr.leave_requests where id > :i"), {"i": mx})
            conn.execute(text("update hr.leave_balances set used=:u, pending=:p where id=:i"), [{"i": b[0], "u": b[1], "p": b[2]} for b in max_bal])


# ---- the agent path ----------------------------------------------------------------------------------------------------------------------------------
def stream(c, url, headers, body):
    events, name = [], None
    with c.stream("POST", url, json=body, headers=headers) as r:
        assert r.status_code == 200, r.read()
        for line in r.iter_lines():
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                events.append((name, json.loads(line[6:])))
    return events


# ---- termination: the line manager requests, HR reviews, the HR manager decides ---------------------------------------------------
def test_termination_goes_manager_then_hr_then_hr_manager_and_ends_as_terminated(c):
    mgr = ctx_of(MANAGER)
    mgr_code = q("select code from hr.employees where id=:i", i=mgr.employee_id)[0][0]
    eid = make_employee("EMP-TST7", manager_code=mgr_code, join="2020-03-01")
    other = make_employee("EMP-TST8")  # not the manager's report
    facts = "Three written warnings for unexplained absence (May, July, October 2026)."
    with pytest.raises(NotFound):
        call(c, terminations.request, mgr, "EMP-TST8", "misconduct", facts, date(2026, 12, 31), "worked")
    with pytest.raises(Forbidden):
        call(c, terminations.request, ctx_of(EMPLOYEE), "EMP-TST7", "misconduct", facts, date(2026, 12, 31), "worked")
    with pytest.raises(Invalid, match="20 characters"):
        call(c, terminations.request, mgr, "EMP-TST7", "misconduct", "late", date(2026, 12, 31), "worked")
    r = c.post("/api/v1/terminations", json={"employee_code": "EMP-TST7", "reason": "misconduct", "details": facts, "last_working_day": "2026-12-31", "notice": "paid"},
               headers=hdr(c, MANAGER))
    assert r.status_code == 201, r.text
    tid = r.json()["id"]
    with pytest.raises(Conflict, match="open termination"):
        call(c, terminations.request, mgr, "EMP-TST7", "performance", facts, date(2026, 12, 31), "worked")
    # nothing has changed yet; the manager cannot review their own request, HR forwards it with a note
    assert q("select status, exit_date from hr.employees where id=:i", i=eid)[0] == ("active", None)
    with pytest.raises(Forbidden):
        call(c, terminations.review, mgr, tid, "forward", "checked")
    fw = call(c, terminations.review, ctx_of(HR_EXEC), tid, "forward", "Warnings are on file; checked with the manager.")
    assert fw["status"] == "forwarded" and fw["approval_id"]
    # the assistant never sees the facts or the HR note
    agent = next(x for x in call(c, approvals.list_pending, ctx_of(HR_MANAGER), for_agent=True) if x["id"] == fw["approval_id"])
    assert "details" not in agent and "hr_note" not in agent and "employee_name" not in agent
    assert decide(c, fw["approval_id"]).status_code == 200
    assert q("select status, exit_date from hr.employees where id=:i", i=eid)[0] == ("active", date(2026, 12, 31))
    assert q("select status from hr.terminations where id=:i", i=tid) == [("approved",)]
    assert q("select event_type from hr.employment_history where employee_id=:i", i=eid) == [("termination",)]
    wf = call(c, lifecycle.get_workflow, ctx_of(HR_EXEC), employee_code="EMP-TST7", kind="offboarding")
    assert wf["status"] == "open"
    assert c.portal.call(lambda: _default_type(eid)) == "dismissal"  # misconduct: the settlement defaults to a dismissal
    assert finish_all_tasks(c, "EMP-TST7", "offboarding")["workflow_completed"]
    assert q("select status from hr.employees where id=:i", i=eid) == [("terminated",)]
    assert other


async def _default_type(eid):
    async with db.session() as s:
        return await settlement.default_separation(s, eid)


def test_a_termination_request_can_be_declined_or_withdrawn(c):
    mgr = ctx_of(MANAGER)
    mgr_code = q("select code from hr.employees where id=:i", i=mgr.employee_id)[0][0]
    make_employee("EMP-TST9", manager_code=mgr_code)
    facts = "Role made redundant after the Chattogram office closed in November."
    a = call(c, terminations.request, mgr, "EMP-TST9", "redundancy", facts, date(2027, 1, 31), "worked")
    assert call(c, terminations.review, ctx_of(HR_EXEC), a["id"], "decline", "Offer a transfer to Dhaka first.")["status"] == "declined"
    with pytest.raises(Conflict):
        call(c, terminations.withdraw, mgr, a["id"])
    b = call(c, terminations.request, mgr, "EMP-TST9", "redundancy", facts, date(2027, 1, 31), "worked")
    fw = call(c, terminations.review, ctx_of(HR_EXEC), b["id"], "forward", "Transfer refused in writing.")
    with pytest.raises(NotFound):
        call(c, terminations.withdraw, ctx_of(HR_EXEC), b["id"])  # only the requester withdraws
    assert call(c, terminations.withdraw, mgr, b["id"])["status"] == "withdrawn"
    assert q("select status from approval.requests where id=:i", i=fw["approval_id"]) == [("cancelled",)]
    assert q("select status from hr.terminations where id=:i", i=b["id"]) == [("withdrawn",)]
    rows = c.get("/api/v1/terminations", headers=hdr(c, MANAGER)).json()
    assert {x["status"] for x in rows if x["employee_code"] == "EMP-TST9"} == {"declined", "withdrawn"}
    assert c.get("/api/v1/terminations", headers=hdr(c, EMPLOYEE)).status_code == 403


def test_an_hr_managers_termination_is_decided_by_another_hr_manager_and_hidden_from_them(c):
    mgr = ctx_of(MANAGER)
    mgr_code = q("select code from hr.employees where id=:i", i=mgr.employee_id)[0][0]
    eid = make_employee("EMP-TST6", manager_code=mgr_code, user=True)
    with get_engine().begin() as conn:
        conn.execute(text("update hr.users set role='hr_manager' where employee_id=:e"), {"e": eid})
    uid = q("select id from hr.users where employee_id=:e", e=eid)[0][0]
    subject = HRRequestContext(tenant_id="meghna", user_id=str(uid), employee_id=eid, role="hr_manager", department_id=None, email="emp-tst6@meghnadigital.example")
    t = call(c, terminations.request, mgr, "EMP-TST6", "performance", "Targets missed for three review cycles in a row, documented.", date(2026, 12, 31), "worked")
    assert all(x["id"] != t["id"] for x in call(c, terminations.listing, subject))  # never sees a request about themselves
    with pytest.raises((Forbidden, NotFound)):  # HR managers do not review; an HR executive about themselves gets NotFound
        call(c, terminations.review, subject, t["id"], "forward", "my own")
    others = q("select u.employee_id from hr.users u join hr.employees e on e.id=u.employee_id where u.role='hr_manager' and u.is_active "
               "and e.status in ('active','probation') and u.employee_id <> all(:x)", x=[eid, mgr.employee_id, ctx_of(HR_EXEC).employee_id])
    if not others:
        with pytest.raises(Invalid, match="escalate"):
            call(c, terminations.review, ctx_of(HR_EXEC), t["id"], "forward", "checked the file")
        return
    fw = call(c, terminations.review, ctx_of(HR_EXEC), t["id"], "forward", "checked the file")
    approver = q("select approver_id from approval.requests where id=:i", i=fw["approval_id"])[0][0]
    assert approver not in (eid, mgr.employee_id) and approver in {o[0] for o in others}
    assert all(x["id"] != fw["approval_id"] for x in call(c, approvals.list_pending, subject))


def test_people_can_be_filtered_by_terminated(c):
    assert c.get("/api/v1/employees", params={"status": "terminated"}, headers=hdr(c, HR_EXEC)).status_code == 200


def test_tool_sets_by_role_and_no_tool_completes_resolves_or_publishes():
    names = lambda mod, role: {t.name for t in mod.tools_for(role)}  # noqa: E731
    assert names(employee_lifecycle, "employee") == set() == names(employee_lifecycle, "payroll_officer")
    assert names(employee_lifecycle, "manager") == {"list_workflows", "get_workflow_status"}
    assert {"start_onboarding", "propose_offboarding", "propose_transfer"} <= names(employee_lifecycle, "hr_executive")
    assert not {"start_onboarding", "propose_offboarding", "propose_transfer"} & names(employee_lifecycle, "hr_manager")  # the approver does not propose
    assert "register_grievance" in names(employee_relations, "employee") and "list_open_grievances" not in names(employee_relations, "employee")
    assert {"list_open_grievances", "draft_announcement"} <= names(employee_relations, "hr_executive") and "draft_announcement" not in names(employee_relations, "hr_manager")
    forbidden = ("complete_task", "mark_done", "resolve", "acknowledge", "publish", "approve", "terminate", "investigate", "deactivate")
    for mod in (employee_lifecycle, employee_relations):
        for role in ("employee", "manager", "hr_executive", "hr_manager", "payroll_officer"):
            assert not [n for n in names(mod, role) if any(f in n for f in forbidden)]
    from hr_agent.modules.grievances.tools import register_grievance
    assert set(register_grievance.args) == {"category"}  # there is no field for a story


def test_employee_raises_a_concern_through_the_assistant_only_after_confirming():
    model = scripted(tool_call("task", {"description": "raise a concern", "subagent_type": "employee-relations"}, "t1"), tool_call("register_grievance", {"category": "Manager-related issues"}, "g1"),
                     AIMessage("Recorded."), AIMessage("I have recorded your concern and passed it to HR."))
    with TestClient(create_app(model=model)) as cl:
        h = hdr(cl, EMPLOYEE)
        tid = cl.post("/api/v1/threads", headers=h).json()["thread_id"]
        ev = stream(cl, f"/api/v1/threads/{tid}/messages", h, {"text": "I want to report a workplace issue with my manager"})
        assert "confirm_required" in [e[0] for e in ev] and ev[-1][0] != "error"
        assert q("select count(*) from hr.grievances where status='open' and category='Manager-related issues' and employee_id=10 and id > (select coalesce(max(id),0)-5 from hr.grievances)")[0][0] == 0
        assert stream(cl, f"/api/v1/threads/{tid}/resume", h, {"decisions": [{"type": "approve"}]})[-1][0] == "done"
    assert q("select summary from hr.grievances order by id desc limit 1")[0][0].startswith("Employee raised a concern in category 'Manager-related issues'")


def test_declining_the_confirmation_records_nothing():
    n = q("select count(*) from hr.grievances")[0][0]
    model = scripted(tool_call("task", {"description": "x", "subagent_type": "employee-relations"}, "t1"), tool_call("register_grievance", {"category": "Other"}, "g1"), AIMessage("Not recorded."), AIMessage("OK, nothing was recorded."))
    with TestClient(create_app(model=model)) as cl:
        h = hdr(cl, EMPLOYEE)
        tid = cl.post("/api/v1/threads", headers=h).json()["thread_id"]
        stream(cl, f"/api/v1/threads/{tid}/messages", h, {"text": "report something"})
        stream(cl, f"/api/v1/threads/{tid}/resume", h, {"decisions": [{"type": "reject", "message": "no"}]})
    assert q("select count(*) from hr.grievances")[0][0] == n


def test_offboarding_proposal_through_the_assistant_waits_for_the_hr_manager():
    eid = make_employee("EMP-TST1")
    model = scripted(tool_call("task", {"description": "resignation", "subagent_type": "employee-lifecycle"}, "t1"), tool_call("preview_offboarding", {"employee_code": "EMP-TST1", "resignation_date": "2026-11-20"}, "p1"),
                     tool_call("propose_offboarding", {"employee_code": "EMP-TST1", "resignation_date": "2026-11-20", "last_working_day": "2026-12-04"}, "p2"), AIMessage("Proposed."), AIMessage("I asked the HR manager to approve."))
    with TestClient(create_app(model=model)) as cl:
        h = hdr(cl, HR_EXEC)
        tid = cl.post("/api/v1/threads", headers=h).json()["thread_id"]
        ev = stream(cl, f"/api/v1/threads/{tid}/messages", h, {"text": "EMP-TST1 resigned on 20 Nov, start offboarding"})
        assert "confirm_required" in [e[0] for e in ev]
        assert q("select count(*) from approval.requests where type='offboarding_start' and status='pending'")[0][0] == 0
        assert stream(cl, f"/api/v1/threads/{tid}/resume", h, {"decisions": [{"type": "approve"}]})[-1][0] == "done"
    assert q("select count(*) from approval.requests where type='offboarding_start' and status='pending'")[0][0] == 1
    assert q("select status, exit_date from hr.employees where id=:i", i=eid) == [("active", None)]  # a human must still approve

