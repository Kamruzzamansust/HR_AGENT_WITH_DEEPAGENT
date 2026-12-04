"""Phase D: cascading goals and check-ins, continuous and 360 feedback, course enrolment with budgets, and certificates."""
import base64
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.core import clock
from hr_agent.core.config import settings
from hr_agent.core.db import get_admin_engine as get_engine
from hr_agent.main import create_app
from test_api import USERS, login, sql

CODE = "2099-D1"
PDF = Path("data/documents/cvs/CAND-001_Zahir_Siddique.pdf").read_bytes()  # any real PDF will do
TABLES = ["hr.continuous_feedback", "approval.requests", "hr.training_records", "hr.training_budgets", "hr.notifications", "audit.events"]


def write(q, **p):
    with get_engine().begin() as c:
        c.execute(text("set local session_replication_role = replica"))
        return c.execute(text(q), p).rowcount


_TOKENS: dict = {}


def as_role(c, role):
    """Sign in once per role: signing in is rate-limited per address."""
    if role not in _TOKENS:
        _TOKENS[role] = login(c, role)
    return _TOKENS[role]


def as_employee(c, employee_id):
    email = sql("select email from hr.users where employee_id=:i", i=employee_id)[0][0]
    if email not in _TOKENS:
        r = c.post("/api/v1/auth/dev-token", json={"email": email})
        assert r.status_code == 200, r.text
        _TOKENS[email] = {"Authorization": f"Bearer {r.json()['access_token']}"}
    return _TOKENS[email]


def emp(role):
    return sql("select e.id, e.code, e.department_id from hr.employees e join hr.users u on u.employee_id=e.id where lower(u.email)=lower(:e)", e=USERS[role])[0]


def drop_cycle():
    cid = sql("select id from hr.review_cycles where code=:c", c=CODE)
    if cid:
        write("delete from hr.feedback_requests where cycle_id=:c", c=cid[0][0])
        write("delete from hr.goal_checkins where goal_id in (select id from hr.goals where cycle_id=:c)", c=cid[0][0])
        write("delete from hr.goals where cycle_id=:c", c=cid[0][0])
        write("delete from hr.review_forms where cycle_id=:c", c=cid[0][0])
        write("delete from hr.review_cycles where id=:c", c=cid[0][0])


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as client:
        yield client


@pytest.fixture(autouse=True)
def sandbox():
    mx = {t: sql(f"select coalesce(max(id),0) from {t}")[0][0] for t in TABLES}
    costs = sql("select id, cost from hr.training_programs")
    files = set(Path(settings.STORAGE_DIR).rglob("*"))
    yield
    for t in TABLES:
        write(f"delete from {t} where id > :i", i=mx[t])
    for i, cost in costs:
        write("update hr.training_programs set cost=:c where id=:i", c=cost, i=i)
    for f in set(Path(settings.STORAGE_DIR).rglob("*")) - files:
        if f.is_file():
            f.unlink()


@pytest.fixture
def cycle(c):
    """An open cycle where the test manager reviews the test employee."""
    drop_cycle()
    today = clock.today()
    body = {"code": CODE, "name": "Development test", "period_start": (today - timedelta(days=30)).isoformat(), "period_end": (today + timedelta(days=150)).isoformat(),
            "self_due": (today + timedelta(days=10)).isoformat(), "manager_due": (today + timedelta(days=20)).isoformat()}
    assert c.post("/api/v1/reviews/cycles", headers=as_role(c, "hr_executive"), json=body).status_code == 201
    assert c.post(f"/api/v1/reviews/cycles/{CODE}/open", headers=as_role(c, "hr_executive")).status_code == 200
    write("update hr.review_forms set manager_id=:m where employee_id=:e and cycle_id=(select id from hr.review_cycles where code=:c)",
          m=emp("manager")[0], e=emp("employee")[0], c=CODE)
    yield CODE
    drop_cycle()


GOAL = {"title": "Ship the leave module", "measure": "Released and used by 3 teams", "weight": 40}


# ---- cascading goals and check-ins ---------------------------------------------------------------
def test_a_goal_can_align_only_to_the_reviewers_goals(c, cycle):
    me, mgr = as_role(c, "employee"), as_role(c, "manager")
    parent = c.post(f"/api/v1/reviews/cycles/{cycle}/goals", headers=mgr, json={**GOAL, "title": "Team delivers the HR suite"}).json()["goal_id"]
    options = c.get(f"/api/v1/reviews/cycles/{cycle}/manager-goals", headers=me).json()
    assert [o["id"] for o in options] == [parent]
    mine = c.post(f"/api/v1/reviews/cycles/{cycle}/goals", headers=me, json={**GOAL, "parent_goal_id": parent})
    assert mine.status_code == 201
    own = c.post(f"/api/v1/reviews/cycles/{cycle}/goals", headers=me, json={**GOAL, "title": "Second goal", "weight": 20}).json()["goal_id"]
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/goals", headers=me, json={**GOAL, "title": "Third", "weight": 10, "parent_goal_id": own}).status_code == 422
    goals = c.get("/api/v1/reviews/me", headers=me).json()["goals"]
    assert goals[0]["parent_title"] == "Team delivers the HR suite"


def test_check_ins_by_the_owner_and_the_reviewer_set_progress_and_keep_history(c, cycle):
    me, mgr = as_role(c, "employee"), as_role(c, "manager")
    gid = c.post(f"/api/v1/reviews/cycles/{cycle}/goals", headers=me, json=GOAL).json()["goal_id"]
    assert c.post(f"/api/v1/goals/{gid}/checkins", headers=me, json={"progress": 30, "note": "Leave forms done."}).status_code == 201
    assert c.post(f"/api/v1/goals/{gid}/checkins", headers=mgr, json={"progress": 45, "note": "Reviewed with the team."}).status_code == 201
    assert c.post(f"/api/v1/goals/{gid}/checkins", headers=as_role(c, "payroll_officer"), json={"progress": 99, "note": "Not mine."}).status_code == 404
    hist = c.get(f"/api/v1/goals/{gid}/checkins", headers=me).json()
    assert [h["progress"] for h in hist] == [45, 30]
    assert c.get("/api/v1/reviews/me", headers=me).json()["goals"][0]["progress"] == 45
    assert c.get(f"/api/v1/goals/{gid}/checkins", headers=as_role(c, "hr_manager")).status_code == 200  # HR reads


# ---- continuous feedback -------------------------------------------------------------------------
def test_feedback_goes_to_a_colleague_and_their_manager_can_read_it(c):
    giver, mgr = as_role(c, "hr_executive"), as_role(c, "manager")
    me_code = emp("employee")[1]
    assert c.post("/api/v1/feedback-notes", headers=giver, json={"employee_code": me_code, "kind": "recognition", "text": "Great help with the leave rollout."}).status_code == 201
    assert c.post("/api/v1/feedback-notes", headers=giver, json={"employee_code": emp("hr_executive")[1], "kind": "recognition", "text": "Me again"}).status_code == 422
    got = c.get("/api/v1/feedback-notes/received", headers=as_role(c, "employee")).json()
    assert got[0]["text"].startswith("Great help") and got[0]["from"]
    reports = {r[0] for r in sql("select code from hr.employees where manager_id=:m", m=emp("manager")[0])}
    if me_code in reports:
        assert c.get(f"/api/v1/feedback-notes/received?employee_code={me_code}", headers=mgr).status_code == 200
    assert c.get(f"/api/v1/feedback-notes/received?employee_code={me_code}", headers=as_role(c, "payroll_officer")).status_code == 404
    assert c.get("/api/v1/feedback-notes/given", headers=giver).json()[0]["to"]


# ---- 360 feedback --------------------------------------------------------------------------------
def test_360_answers_reach_the_person_without_names_and_only_from_three(c, cycle):
    mgr, me = as_role(c, "manager"), as_role(c, "employee")
    subject = emp("employee")[1]
    asked = ["hr_executive", "payroll_officer", "hr_manager"]
    body = {"employee_code": subject, "respondent_codes": [emp(r)[1] for r in asked]}
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/360", headers=as_role(c, "hr_manager"), json=body).status_code == 404  # not the reviewer
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/360", headers=mgr, json={**body, "respondent_codes": [emp("sysadmin")[1]]}).status_code == 422  # cannot answer
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/360", headers=mgr, json={**body, "respondent_codes": [subject]}).status_code == 422
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/360", headers=mgr, json=body).json() == {"asked": 3, "total": 3}
    for i, role in enumerate(asked):
        h = as_role(c, role)
        got = c.get("/api/v1/360/requests", headers=h)
        assert got.status_code == 200, (role, got.status_code, got.text)
        rid = next(r["request_id"] for r in got.json() if r["cycle_code"] == cycle)
        mine = c.get(f"/api/v1/reviews/cycles/{cycle}/360", headers=me).json()
        assert mine["visible"] is False and mine["answers"] == []
        assert c.post(f"/api/v1/360/requests/{rid}", headers=h, json={"strengths": f"Clear writer {i}", "improve": "Plan earlier", "rating": 4}).status_code == 200
        assert c.post(f"/api/v1/360/requests/{rid}", headers=h, json={"strengths": "again", "improve": "again"}).status_code == 409  # once
    mine = c.get(f"/api/v1/reviews/cycles/{cycle}/360", headers=me).json()
    assert mine["visible"] is False and mine["answered"] == 3 and mine["cycle_open"]  # a later answer must not be traceable by comparing what appears
    named = c.get(f"/api/v1/reviews/cycles/{cycle}/360?employee_code={subject}", headers=mgr).json()
    assert all(a["from"] for a in named["answers"])
    more = [r[0] for r in sql("select e.code from hr.employees e join hr.users u on u.employee_id=e.id and u.is_active and u.role in ('employee','manager') "
                              "where e.status in ('active','probation') and e.id not in (:a,:b) order by e.id limit 3", a=emp("employee")[0], b=emp("manager")[0])]
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/360", headers=mgr, json={"employee_code": subject, "respondent_codes": more[:2]}).json()["total"] == 5
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/360", headers=mgr, json={"employee_code": subject, "respondent_codes": more[2:]}).status_code == 422  # 6 > 5
    write("update hr.review_cycles set status='calibration' where code=:c", c=cycle)  # the cycle closes to answers: now the person sees them, without names
    mine = c.get(f"/api/v1/reviews/cycles/{cycle}/360", headers=me).json()
    assert mine["visible"] and len(mine["answers"]) == 3 and all(a.get("from") is None for a in mine["answers"])


# ---- courses, budgets, certificates --------------------------------------------------------------
def test_a_course_request_goes_to_the_manager_shows_the_budget_and_counts_as_spend(c):
    me, hrm = as_role(c, "employee"), as_role(c, "hr_manager")
    year = clock.today().year
    dept = sql("select code from hr.departments where id=:d", d=emp("employee")[2])[0][0]
    prog = next(p for p in c.get("/api/v1/training/catalogue", headers=me).json() if p["my_status"] is None)
    write("update hr.training_programs set cost=15000 where id=:i", i=prog["program_id"])
    assert c.put("/api/v1/training/budgets", headers=as_role(c, "hr_executive"), json={"department_code": dept, "year": year, "amount": 100000}).status_code == 403
    assert c.put("/api/v1/training/budgets", headers=hrm, json={"department_code": dept, "year": year, "amount": 100000}).status_code == 200
    r = c.post("/api/v1/training/enrolments", headers=me, json={"program_id": prog["program_id"], "reason": "Needed for the new reporting work."})
    assert r.status_code == 201, r.text
    assert c.post("/api/v1/training/enrolments", headers=me, json={"program_id": prog["program_id"], "reason": "Again please."}).status_code == 409
    ap = r.json()["approval_id"]
    approver = sql("select approver_id from approval.requests where id=:i", i=ap)[0][0]
    assert approver == sql("select manager_id from hr.employees where id=:e", e=emp("employee")[0])[0][0]  # the employee's own manager
    who = as_employee(c, approver)
    pending = [x for x in c.get("/api/v1/approvals/pending", headers=who).json() if x["id"] == ap]
    assert pending and pending[0]["department_budget"]["remaining_after_this"] == 85000
    assert c.post(f"/api/v1/approvals/{ap}/decide", headers=who, json={"decision": "approve"}).json()["status"] == "approved"
    row = [b for b in c.get(f"/api/v1/training/budgets?year={year}", headers=hrm).json() if b["department_code"] == dept][0]
    assert row["committed"] == 15000 and row["remaining"] == 85000
    assert any(t["programme"] == prog["name"] for t in c.get("/api/v1/training/mine", headers=me).json())


def test_a_certificate_completes_the_course_and_only_the_right_people_can_read_it(c):
    me = as_role(c, "employee")
    prog = sql("select id from hr.training_programs where id not in (select program_id from hr.training_records where employee_id=:e) order by id limit 1", e=emp("employee")[0])[0][0]
    with get_engine().begin() as conn:  # a fresh record of the test's own (removed afterwards)
        rid = conn.execute(text("insert into hr.training_records (employee_id, program_id, status, due_date) values (:e,:p,'in_progress',:d) returning id"),
                           {"e": emp("employee")[0], "p": prog, "d": clock.today() + timedelta(days=30)}).scalar_one()
    bad = c.post(f"/api/v1/training/records/{rid}/certificate", headers=me, json={"file": base64.b64encode(b"not a pdf").decode()})
    assert bad.status_code == 422
    ok = c.post(f"/api/v1/training/records/{rid}/certificate", headers=me, json={"file": base64.b64encode(PDF).decode(), "expires": (clock.today() + timedelta(days=365)).isoformat()})
    assert ok.status_code == 200 and sql("select status from hr.training_records where id=:i", i=rid)[0][0] == "completed"
    assert c.get(f"/api/v1/training/records/{rid}/certificate", headers=me).content[:4] == b"%PDF"
    assert c.get(f"/api/v1/training/records/{rid}/certificate", headers=as_role(c, "hr_manager")).status_code == 200
    assert c.get(f"/api/v1/training/records/{rid}/certificate", headers=as_role(c, "payroll_officer")).status_code == 404
    assert c.post(f"/api/v1/training/records/{rid}/certificate", headers=as_role(c, "payroll_officer"), json={"file": base64.b64encode(PDF).decode()}).status_code == 404
