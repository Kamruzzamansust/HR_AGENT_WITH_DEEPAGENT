"""Phase 6 performance and development checks: scoped appraisal reads, skill gaps, mandatory training, PIP changes and promotions through approval.

Promotion tests use temporary employees (EMP-TST*); every row a test adds is removed and every row it changes is restored, so the database ends as it began.
"""
import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.employees import tasks as employee_tasks
from hr_agent.modules.performance import rules, service

TODAY = date(2026, 11, 27)
TRUTH = json.loads(Path("data/seed_truth.json").read_text())
USERS = TRUTH["test_users"]
PIP_CODES = TRUTH["pip_employees"]
HR_EXEC, HR_MANAGER, EMPLOYEE, MANAGER, PAYROLL, SYSADMIN = (USERS[k] for k in ("hr_executive", "hr_manager", "employee", "manager", "payroll_officer", "sysadmin"))
TABLES = ["hr.notifications", "approval.requests", "hr.training_records", "hr.employment_history", "hr.salary_history", "hr.pips"]


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


def code_of(email) -> str:
    return q("select e.code from hr.employees e join hr.users u on u.employee_id=e.id where lower(u.email)=:e", e=email.lower())[0][0]


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in TABLES}
    pips = q("select id, status, ends_on from hr.pips")
    train = q("select id, status, completed_on from hr.training_records")
    sal = q("select id, employee_id, gross, basic, house_rent, medical, conveyance, effective_from from hr.salary_structures")
    emps = q("select id, designation_id from hr.employees")
    yield
    with get_engine().begin() as c:
        tmp = "(select id from hr.employees where code like 'EMP-TST%')"
        for t in ("hr.salary_structures", "hr.performance_reviews", "hr.pips", "hr.employee_skills", "hr.training_records", "hr.salary_history", "hr.employment_history", "hr.notifications"):
            c.execute(text(f"delete from {t} where employee_id in {tmp}"))
        for t in TABLES:
            c.execute(text(f"delete from {t} where id > :i"), {"i": mx[t]})
        c.execute(text("delete from hr.employees where code like 'EMP-TST%'"))
        c.execute(text("update hr.pips set status=:s, ends_on=:e where id=:i"), [{"i": p[0], "s": p[1], "e": p[2]} for p in pips])
        c.execute(text("update hr.training_records set status=:s, completed_on=:c where id=:i"), [{"i": t[0], "s": t[1], "c": t[2]} for t in train])
        c.execute(text("update hr.salary_structures set gross=:g, basic=:b, house_rent=:h, medical=:m, conveyance=:c, effective_from=:f where id=:i"),
                  [{"i": s[0], "g": s[2], "b": s[3], "h": s[4], "m": s[5], "c": s[6], "f": s[7]} for s in sal if s[1] <= max(e[0] for e in emps)])
        c.execute(text("update hr.employees set designation_id=:d where id=:i"), [{"i": e[0], "d": e[1]} for e in emps])


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def hdr(c, email):
    return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}


def decide(c, ap, decision="approve", email=HR_MANAGER):
    return c.post(f"/api/v1/approvals/{ap}/decide", json={"decision": decision}, headers=hdr(c, email))


def make_candidate(code="EMP-TST1", *, gross=91000, join="2024-01-01", rating=4, status="active", title="Software Engineer", manager_code="EMP-004", pip=False, promoted_on=None) -> int:
    """A temporary employee who is eligible for promotion to Senior Software Engineer unless a parameter says otherwise."""
    with get_engine().begin() as conn:
        eid = conn.execute(text(
            "insert into hr.employees (code, full_name, email, phone, gender, date_of_birth, department_id, designation_id, manager_id, shift_id, work_location, join_date, employment_type, status, "
            "nid_number, tin_number, bank_account) select cast(:c as varchar), 'Test Person', lower(cast(:c as varchar)) || '@meghnadigital.example', '[FAKE-PHONE]', 'female', date '1995-05-05', "
            "(select id from hr.departments where code='ENG'), (select id from hr.designations where title=:t), (select id from hr.employees where code=:m), shift_id, work_location, cast(:j as date), "
            "'permanent', cast(:s as varchar), '[FAKE-NID-TST]', '[FAKE-TIN-TST]', '[FAKE-ACCT-TST]' from hr.employees where code='EMP-100' returning id"), {"c": code, "t": title, "m": manager_code, "j": join, "s": status}).scalar_one()
        b, h, m, cv = rules_split(gross)
        conn.execute(text("insert into hr.salary_structures (employee_id, basic, house_rent, medical, conveyance, gross, effective_from) values (:e,:b,:h,:m,:c,:g,date '2024-01-01')"), {"e": eid, "b": b, "h": h, "m": m, "c": cv, "g": gross})
        conn.execute(text("insert into hr.salary_history (employee_id, effective_date, old_gross, new_gross, reason) values (:e, date '2024-01-01', null, :g, 'Joining salary')"), {"e": eid, "g": gross})
        if rating:
            conn.execute(text("insert into hr.performance_reviews (employee_id, cycle, kpi_achievement_pct, rating, manager_comment, status) values (:e,'2026-H1',100,:r,'ok','finalized')"), {"e": eid, "r": rating})
        if pip:
            conn.execute(text("insert into hr.pips (employee_id, started_on, ends_on, status, reason) values (:e, date '2026-10-01', date '2026-12-30', 'active', 'test')"), {"e": eid})
        if promoted_on:
            conn.execute(text("insert into hr.employment_history (employee_id, event_type, effective_date, note) values (:e,'promotion',:d,'earlier')"), {"e": eid, "d": promoted_on})
    return eid


def rules_split(g):
    from hr_agent.modules.payroll.rules import split_gross
    return split_gross(g)


def promote(c, who, code="EMP-TST1", designation="Senior Software Engineer", pct=10, eff=TODAY + timedelta(days=7)):
    return call(c, service.propose_promotion, ctx_of(who), code, designation, pct, eff)


# ---- appraisals -----------------------------------------------------------------------------------------------------------------------------------------
def test_employee_reads_their_own_appraisals_newest_first_with_trend(c):
    h = call(c, service.appraisal_history, ctx_of(EMPLOYEE))
    rows = q("select cycle, kpi_achievement_pct, rating from hr.performance_reviews r join hr.employees e on e.id=r.employee_id where e.code=:c and r.status='finalized'", c=code_of(EMPLOYEE))
    assert {r["cycle"] for r in h["reviews"]} == {r[0] for r in rows} and h["employee_code"] == code_of(EMPLOYEE)
    cycles = [r["cycle"] for r in h["reviews"]]
    assert cycles == sorted(cycles, reverse=True)
    half = {r[0]: r[1] for r in rows if r[0] != "PROBATION"}
    if len(half) == 2:
        assert h["kpi_change_since_previous_cycle"] == half["2026-H1"] - half["2025-H2"]
    assert all(r["rating_label"] for r in h["reviews"])


def small_manager() -> HRRequestContext:
    """A manager with the fewest (but at least one) people in their reporting line, so that outsiders exist."""
    row = q("with recursive rep(root, id) as (select manager_id, id from hr.employees where manager_id is not null union select rep.root, e.id from hr.employees e join rep on e.manager_id=rep.id) "
            "select u.email from hr.users u join rep on rep.root=u.employee_id where u.role='manager' group by u.email order by count(*), u.email limit 1")
    return ctx_of(row[0][0])


def test_appraisal_reads_are_scoped_to_self_reports_or_hr(c):
    mgr = small_manager()
    report = q("select code from hr.employees where manager_id=:m and status='active' limit 1", m=mgr.employee_id)[0][0]
    assert call(c, service.appraisal_history, mgr, report)["employee_code"] == report
    outsider = q("with recursive rep as (select id from hr.employees where manager_id=:m union select x.id from hr.employees x join rep on x.manager_id=rep.id) "
                 "select e.code from hr.employees e where e.id not in (select id from rep) and e.id <> :m and e.status='active' order by e.id limit 1", m=mgr.employee_id)[0][0]
    with pytest.raises(NotFound):
        call(c, service.appraisal_history, mgr, outsider)
    with pytest.raises(Forbidden):
        call(c, service.appraisal_history, ctx_of(EMPLOYEE), outsider)
    for who in (HR_EXEC, HR_MANAGER):
        assert call(c, service.appraisal_history, ctx_of(who), outsider)["employee_code"] == outsider
    for who in (SYSADMIN,):
        with pytest.raises(Forbidden):
            call(c, service.appraisal_history, ctx_of(who))
    # reading someone else's record leaves an audit row; reading your own does not
    n = q("select count(*) from audit.events where action='performance.read' and target=:c", c=outsider)[0][0]
    assert n >= 2


def test_manager_sees_reports_and_hr_sees_distribution_without_small_groups(c):
    t = call(c, service.team_performance, ctx_of(MANAGER))
    mgr_id = ctx_of(MANAGER).employee_id
    want = {r[0] for r in q("with recursive rep as (select id from hr.employees where manager_id=:m union select e.id from hr.employees e join rep on e.manager_id=rep.id) select code from hr.employees where id in (select id from rep) and status in ('active','probation')", m=mgr_id)}
    assert {m["employee_code"] for m in t["members"]} == want
    d = call(c, service.team_performance, ctx_of(HR_MANAGER))
    assert d["cycle"] == "2026-H1" and all(x["reviewed"] >= rules.MIN_GROUP for x in d["departments"]) and len(d["departments"]) >= 5
    assert set(PIP_CODES) <= set(d["rating_1_or_2"])  # the four seeded PIP cases are the low performers
    with pytest.raises(Forbidden):
        call(c, service.team_performance, ctx_of(EMPLOYEE))


def test_appraisal_summary_is_a_factual_draft(c):
    s = call(c, service.appraisal_summary, ctx_of(HR_EXEC), PIP_CODES[0])
    assert s["status"].startswith("DRAFT") and "performance improvement plan" in s["draft_text"] and s["facts"]["active_pip"] is True
    assert "rating of 1" in s["draft_text"] or "rating of 2" in s["draft_text"]
    assert not any(w in s["draft_text"].lower() for w in ("promote", "terminate", "increase salary", "recommend"))
    assert "does not suggest" in s["note"]


# ---- skills ---------------------------------------------------------------------------------------------------------------------------------------------------
def test_own_skill_gaps_match_the_requirements(c):
    me = ctx_of(EMPLOYEE)
    g = call(c, service.skill_gaps, me)
    req = q("select k.name, ds.required_level, coalesce(es.level,0) from hr.employees e join hr.designation_skills ds on ds.designation_id=e.designation_id join hr.skills k on k.id=ds.skill_id "
            "left join hr.employee_skills es on es.employee_id=e.id and es.skill_id=ds.skill_id where e.id=:e", e=me.employee_id)
    assert {x["skill"] for x in g["gaps"]} == {r[0] for r in req if r[2] < r[1]} and g["required_skills"] == len(req)
    assert all(x["gap"] == x["required"] - x["current"] > 0 for x in g["gaps"])


def test_department_gaps_need_five_people_and_a_managers_scope_is_their_reporting_line(c):
    d = call(c, service.skill_gaps, ctx_of(HR_EXEC), None, "ENG")
    assert d["people"] >= 40 and all(s["below_requirement"] <= s["assessed"] for s in d["skills"])
    with pytest.raises(Invalid, match="Unknown"):
        call(c, service.skill_gaps, ctx_of(HR_EXEC), None, "XXX")
    with pytest.raises(Forbidden):
        call(c, service.skill_gaps, ctx_of(EMPLOYEE), None, "ENG")
    count_sql = ("with recursive rep as (select id from hr.employees where manager_id=:m union select x.id from hr.employees x join rep on x.manager_id=rep.id) "
                 "select count(*) from hr.employees x where x.id in (select id from rep) and x.department_id=(select department_id from hr.employees where id=:m) and x.status in ('active','probation')")
    for row in q("select e.id, u.email, d.code from hr.employees e join hr.users u on u.employee_id=e.id join hr.departments d on d.id=e.department_id where u.role='manager' and e.status='active'"):
        n = q(count_sql, m=row[0])[0][0]
        if 0 < n < rules.MIN_GROUP:
            with pytest.raises(Invalid, match="under 5"):
                call(c, service.skill_gaps, ctx_of(row[1]), None, row[2])
            return
    pytest.skip("no manager with a small reporting line in this seed")


def test_recommendations_map_gaps_to_programmes_and_assign_nothing(c):
    before = q("select count(*) from hr.training_records")[0][0]
    for email in (HR_EXEC,):
        for code in ("EMP-010", "EMP-019", "EMP-030", "EMP-100"):
            r = call(c, service.recommend_training, ctx_of(email), code)
            g = call(c, service.skill_gaps, ctx_of(email), code)
            wants = {p for x in g["gaps"] for p in rules.SKILL_TO_PROGRAMS.get(x["skill"], [])}
            assert {x["programme"] for x in r["recommendations"]} <= wants
            assert set(r["skills_with_no_programme"]) <= {x["skill"] for x in g["gaps"]}
    assert q("select count(*) from hr.training_records")[0][0] == before


# ---- training -------------------------------------------------------------------------------------------------------------------------------------------------
def test_hr_sees_every_overdue_mandatory_item_and_the_total_matches_the_seed(c):
    r = call(c, service.incomplete_training, ctx_of(HR_MANAGER))
    sql = q("select count(*) from hr.training_records t join hr.training_programs g on g.id=t.program_id join hr.employees e on e.id=t.employee_id where g.mandatory and t.status<>'completed' and t.due_date < :t and e.status in ('active','probation')", t=TODAY)[0][0]
    assert r["count"] == sql == r["overdue"] and not r["truncated"]
    assert sql == TRUTH["overdue_mandatory_training_records"]
    assert all(i["days_overdue"] > 0 for i in r["items"])


def test_training_reads_are_scoped(c):
    mine = call(c, service.incomplete_training, ctx_of(EMPLOYEE), overdue_only=False)
    assert {i["employee_code"] for i in mine["items"]} <= {code_of(EMPLOYEE)}
    mgr = call(c, service.incomplete_training, ctx_of(MANAGER), overdue_only=False)
    reports = {r[0] for r in q("with recursive rep as (select id from hr.employees where manager_id=:m union select e.id from hr.employees e join rep on e.manager_id=rep.id) select code from hr.employees where id in (select id from rep) or id=:m", m=ctx_of(MANAGER).employee_id)}
    assert {i["employee_code"] for i in mgr["items"]} <= reports
    eng = call(c, service.incomplete_training, ctx_of(HR_EXEC), department_code="ENG", overdue_only=False)
    assert {i["employee_code"] for i in eng["items"]} <= {r[0] for r in q("select e.code from hr.employees e join hr.departments d on d.id=e.department_id where d.code='ENG'")}
    # an employee cannot ask about a colleague
    with pytest.raises(Forbidden):
        call(c, service.incomplete_training, ctx_of(EMPLOYEE), employee_code="EMP-001")


def test_training_report_is_for_hr_and_hides_small_departments(c):
    r = call(c, service.training_report, ctx_of(HR_EXEC))
    assert len(r["programmes"]) == 4 and all(p["completed"] + p["overdue"] <= p["assigned"] for p in r["programmes"])
    assert r["departments"] and all(d["employees"] >= rules.MIN_GROUP for d in r["departments"])
    for who in (EMPLOYEE, MANAGER, PAYROLL, SYSADMIN):
        with pytest.raises(Forbidden):
            call(c, service.training_report, ctx_of(who))


def test_assign_training_rules_and_effects(c):
    make_candidate()
    hr = ctx_of(HR_EXEC)
    r = call(c, service.assign_training, hr, "EMP-TST1", "python for professionals", TODAY + timedelta(days=30))
    assert r["assigned"] and q("select status, assigned_by_id from hr.training_records where id=:i", i=r["record_id"])[0] == ("not_started", hr.employee_id)
    assert q("select count(*) from hr.notifications where kind='training' and ref=:r", r=f"training:{r['record_id']}")[0][0] == 1
    with pytest.raises(Conflict, match="already has"):
        call(c, service.assign_training, hr, "EMP-TST1", "Python for Professionals", TODAY + timedelta(days=30))
    with pytest.raises(NotFound, match="Available"):
        call(c, service.assign_training, hr, "EMP-TST1", "Basket Weaving", TODAY + timedelta(days=30))
    for bad in (TODAY - timedelta(days=1), TODAY + timedelta(days=400)):
        with pytest.raises(Invalid, match="due date"):
            call(c, service.assign_training, hr, "EMP-TST1", "Leadership Essentials", bad)
    for who in (EMPLOYEE, MANAGER, PAYROLL, SYSADMIN):
        with pytest.raises(Forbidden):
            call(c, service.assign_training, ctx_of(who), "EMP-TST1", "Leadership Essentials", TODAY + timedelta(days=30))
    assert call(c, service.assign_training, ctx_of(HR_MANAGER), "EMP-TST1", "Leadership Essentials", TODAY + timedelta(days=30))["assigned"]
    make_candidate("EMP-TST2", status="resigned")
    with pytest.raises(Invalid, match="not a current employee"):
        call(c, service.assign_training, hr, "EMP-TST2", "Leadership Essentials", TODAY + timedelta(days=30))


def test_training_progress_is_recorded_by_hr_only(c):
    make_candidate()
    rid = call(c, service.assign_training, ctx_of(HR_EXEC), "EMP-TST1", "Customer Communication", TODAY + timedelta(days=30))["record_id"]
    with pytest.raises(Invalid, match="future"):
        call(c, service.update_training_record, ctx_of(HR_EXEC), rid, "completed", TODAY + timedelta(days=1))
    with pytest.raises(Forbidden):
        call(c, service.update_training_record, ctx_of(EMPLOYEE), rid, "completed")
    assert call(c, service.update_training_record, ctx_of(HR_EXEC), rid, "completed")["completed_on"] == TODAY
    with pytest.raises(Conflict, match="already completed"):
        call(c, service.update_training_record, ctx_of(HR_EXEC), rid, "in_progress")
    assert c.patch(f"/api/v1/training/records/{rid}", json={"status": "completed"}, headers=hdr(c, EMPLOYEE)).status_code == 403


# ---- PIPs -------------------------------------------------------------------------------------------------------------------------------------------------------
def test_pip_status_and_active_list(c):
    r = call(c, service.pips, ctx_of(HR_EXEC), PIP_CODES[0])
    assert len(r["active"]) == 1 and r["active"][0]["review_due"] is True  # the seeded plans ended before today and still need a decision
    assert {p["employee_code"] for p in call(c, service.list_active_pips, ctx_of(HR_MANAGER))} == set(PIP_CODES)
    with pytest.raises(Forbidden):
        call(c, service.pips, ctx_of(EMPLOYEE), PIP_CODES[0])
    mine = call(c, service.pips, ctx_of(EMPLOYEE))
    assert mine["employee_code"] == code_of(EMPLOYEE) and not mine["active"]


def test_pip_completion_goes_through_the_hr_manager(c):
    code = PIP_CODES[0]
    r = call(c, service.propose_pip_update, ctx_of(HR_EXEC), code, "complete")
    assert r["approver"] == "HR manager" and q("select status from hr.pips where employee_id=(select id from hr.employees where code=:c)", c=code)[0][0] == "active"
    with pytest.raises(Conflict, match="waiting for approval"):
        call(c, service.propose_pip_update, ctx_of(HR_EXEC), code, "complete")
    assert decide(c, r["approval_id"], email=HR_EXEC).status_code == 403
    assert decide(c, r["approval_id"]).status_code == 200
    assert q("select status from hr.pips where employee_id=(select id from hr.employees where code=:c)", c=code)[0][0] == "completed"
    assert q("select count(*) from hr.notifications where kind='performance' and title='Performance plan updated'")[0][0] == 3  # employee, their manager, the proposer


def test_pip_extension_limits(c):
    code = PIP_CODES[1]
    end = q("select ends_on from hr.pips where employee_id=(select id from hr.employees where code=:c)", c=code)[0][0]
    hr = ctx_of(HR_EXEC)
    for bad in (None, end, end - timedelta(days=1), end + timedelta(days=rules.PIP_MAX_EXTENSION_DAYS + 1)):
        with pytest.raises(Invalid, match="extension"):
            call(c, service.propose_pip_update, hr, code, "extend", bad)
    with pytest.raises(Invalid, match="complete"):
        call(c, service.propose_pip_update, hr, code, "terminate")
    r = call(c, service.propose_pip_update, hr, code, "extend", end + timedelta(days=30))
    assert decide(c, r["approval_id"]).status_code == 200
    assert q("select ends_on from hr.pips where employee_id=(select id from hr.employees where code=:c)", c=code)[0][0] == end + timedelta(days=30)


def test_pip_proposal_rules(c):
    with pytest.raises(Conflict, match="no active"):
        call(c, service.propose_pip_update, ctx_of(HR_EXEC), code_of(EMPLOYEE), "complete")
    for who in (EMPLOYEE, MANAGER, HR_MANAGER, PAYROLL, SYSADMIN):
        with pytest.raises(Forbidden):
            call(c, service.propose_pip_update, ctx_of(who), PIP_CODES[0], "complete")
    # an executive who is themselves on a plan cannot propose changes to it
    with get_engine().begin() as conn:
        conn.execute(text("insert into hr.pips (employee_id, started_on, ends_on, status, reason) values (:e, date '2026-10-01', date '2026-12-30', 'active', 'test')"), {"e": ctx_of(HR_EXEC).employee_id})
    with pytest.raises(NotAllowed, match="own"):
        call(c, service.propose_pip_update, ctx_of(HR_EXEC), code_of(HR_EXEC), "complete")


def test_a_pip_that_changed_after_proposal_is_not_changed_again(c):
    code = PIP_CODES[2]
    r = call(c, service.propose_pip_update, ctx_of(HR_EXEC), code, "complete")
    with get_engine().begin() as conn:
        conn.execute(text("update hr.pips set ends_on = ends_on + 5 where employee_id=(select id from hr.employees where code=:c)"), {"c": code})
    assert decide(c, r["approval_id"]).status_code == 409
    assert q("select status from hr.pips where employee_id=(select id from hr.employees where code=:c)", c=code)[0][0] == "active"


# ---- promotions -----------------------------------------------------------------------------------------------------------------------------------------------
def test_an_eligible_promotion_goes_through_approval_and_changes_designation_and_pay(c):
    eid = make_candidate()
    r = promote(c, HR_EXEC)
    assert r["status"] == "pending" and r["approver"] == "HR manager" and "gross" not in json.dumps(r)  # the proposer never sees pay
    assert q("select title from hr.designations d join hr.employees e on e.designation_id=d.id where e.id=:i", i=eid)[0][0] == "Software Engineer"
    view = call(c, approvals.get, ctx_of(HR_MANAGER), r["approval_id"])
    assert view["current_gross"] == 91000 and view["new_gross"] == 100000 and view["pay_band"] == {"min": 100000, "max": 160000} and view["employee_name"] == "Test Person"
    agent_view = next(p for p in call(c, approvals.list_pending, ctx_of(HR_MANAGER), for_agent=True) if p["id"] == r["approval_id"])
    assert not {"current_gross", "new_gross", "pay_band", "employee_name"} & set(agent_view)
    assert decide(c, r["approval_id"]).status_code == 200
    # effective in a week: the job record changes on that day (the daily job applies it)
    assert q("select d.title from hr.designations d join hr.employees e on e.designation_id=d.id where e.id=:i", i=eid)[0][0] == "Software Engineer"
    employee_tasks.run(today=TODAY + timedelta(days=7))
    assert q("select d.title from hr.designations d join hr.employees e on e.designation_id=d.id where e.id=:i", i=eid)[0][0] == "Senior Software Engineer"
    st = q("select gross, basic, house_rent, medical, conveyance, effective_from from hr.salary_structures where employee_id=:i", i=eid)[0]
    assert st[0] == 100000 and st[1:5] == (60000, 30000, 5000, 5000) and st[5] == TODAY + timedelta(days=7)
    assert q("select old_gross, new_gross, reason from hr.salary_history where employee_id=:i order by id desc limit 1", i=eid)[0] == (91000, 100000, "Promotion")
    assert q("select event_type, note from hr.employment_history where employee_id=:i", i=eid)[0] == ("promotion", "Promoted to Senior Software Engineer")
    assert q("select count(*) from hr.notifications where kind='performance' and title='Promotion approved'")[0][0] == 3


def test_ineligible_promotions_say_why(c):
    cases = [
        (dict(rating=3), "rating must be at least 4"), (dict(join="2026-06-01"), "days since joining"), (dict(pip=True), "performance improvement plan"),
        (dict(status="probation"), "only confirmed"), (dict(promoted_on="2026-03-01"), "last promotion"), (dict(gross=150000), "pay band"), (dict(rating=None), "rating must be at least 4"),
    ]
    for i, (kw, why) in enumerate(cases):
        code = f"EMP-TST{i + 1}"
        make_candidate(code, **kw)
        with pytest.raises(Invalid, match=why):
            promote(c, HR_EXEC, code)
    make_candidate("EMP-TST9")
    with pytest.raises(Invalid, match="exactly one level"):
        promote(c, HR_EXEC, "EMP-TST9", "Software Engineer")
    with pytest.raises(Invalid, match="another department"):
        promote(c, HR_EXEC, "EMP-TST9", "Sales Executive")
    with pytest.raises(Invalid, match="Unknown designation"):
        promote(c, HR_EXEC, "EMP-TST9", "Chief Wizard")
    for pct in (4, 26):
        with pytest.raises(Invalid, match="between 5% and 25%"):
            promote(c, HR_EXEC, "EMP-TST9", pct=pct)
    for eff in (TODAY - timedelta(days=1), TODAY + timedelta(days=31)):
        with pytest.raises(Invalid, match="effective date"):
            promote(c, HR_EXEC, "EMP-TST9", eff=eff)
    assert q("select count(*) from approval.requests where type='promotion' and status='pending'")[0][0] == 0


def test_management_level_promotion_is_not_available_through_a_proposal(c):
    make_candidate("EMP-TST1", title="Senior Software Engineer", gross=120000)
    with pytest.raises(Invalid, match="management level"):
        promote(c, HR_EXEC, "EMP-TST1", "Engineering Manager", pct=10)


def test_who_may_propose_a_promotion(c):
    make_candidate("EMP-TST1", manager_code=code_of(MANAGER))
    for who in (EMPLOYEE, PAYROLL, SYSADMIN, HR_MANAGER):
        with pytest.raises(Forbidden):
            promote(c, who)
    stranger = q("select code from hr.employees where manager_id is distinct from :m and status='active' and id <> :m limit 1", m=ctx_of(MANAGER).employee_id)[0][0]
    with pytest.raises(NotFound):
        promote(c, MANAGER, stranger)
    r = promote(c, MANAGER)  # a manager proposes for their own direct report
    assert r["submitted"]
    with pytest.raises(Conflict, match="already has a promotion"):
        promote(c, HR_EXEC)
    ctx = ctx_of(HR_EXEC)
    with pytest.raises(NotAllowed, match="own promotion"):
        call(c, service.propose_promotion, ctx, code_of(HR_EXEC), "Senior HR Executive", 10, TODAY + timedelta(days=5))


def test_eligibility_is_checked_again_at_approval(c):
    eid = make_candidate()
    r = promote(c, HR_EXEC)
    with get_engine().begin() as conn:  # a performance plan starts after the proposal
        conn.execute(text("insert into hr.pips (employee_id, started_on, ends_on, status, reason) values (:e, date '2026-11-20', date '2027-02-20', 'active', 'test')"), {"e": eid})
    assert decide(c, r["approval_id"]).status_code == 409
    assert q("select d.title from hr.designations d join hr.employees e on e.designation_id=d.id where e.id=:i", i=eid)[0][0] == "Software Engineer"
    assert q("select gross from hr.salary_structures where employee_id=:i", i=eid)[0][0] == 91000
    assert q("select count(*) from hr.salary_history where employee_id=:i", i=eid)[0][0] == 1


def test_a_promotion_is_refused_if_the_designation_changed_after_the_proposal(c):
    eid = make_candidate()
    r = promote(c, HR_EXEC)
    with get_engine().begin() as conn:  # a colleague with the same level and department, e.g. moved to QA before the approval
        conn.execute(text("update hr.employees set designation_id=(select id from hr.designations where title='QA Engineer') where id=:i"), {"i": eid})
    assert decide(c, r["approval_id"]).status_code == 409
    assert q("select d.title from hr.designations d join hr.employees e on e.designation_id=d.id where e.id=:i", i=eid)[0][0] == "QA Engineer"
    assert q("select gross from hr.salary_structures where employee_id=:i", i=eid)[0][0] == 91000


def test_rejected_promotion_changes_nothing_and_tells_the_proposer(c):
    eid = make_candidate()
    r = promote(c, HR_EXEC)
    assert decide(c, r["approval_id"], "reject").status_code == 200
    assert q("select gross from hr.salary_structures where employee_id=:i", i=eid)[0][0] == 91000
    assert q("select count(*) from hr.notifications where employee_id=:e and title='Proposal rejected'", e=ctx_of(HR_EXEC).employee_id)[0][0] == 1


def test_a_promotion_is_picked_up_by_payroll_from_its_effective_date(c):
    from hr_agent.core import db
    from hr_agent.modules.payroll import service as pay
    eid = make_candidate(join="2024-01-01")
    decide(c, promote(c, HR_EXEC, eff=TODAY)["approval_id"])  # effective today, in November

    async def gross_in(m):
        async with db.session() as s:
            exp, _ = await pay.calculate(s, 2026, m, "EMP-TST1")
            return exp[eid]["gross"]
    assert call(c, gross_in, 10) == 91000 and call(c, gross_in, 11) == 100000


def test_performance_endpoints_enforce_scope(c):
    assert c.get("/api/v1/performance/reviews", headers=hdr(c, EMPLOYEE)).status_code == 200
    assert c.get("/api/v1/performance/reviews?employee_code=EMP-001", headers=hdr(c, EMPLOYEE)).status_code == 403
    assert c.get("/api/v1/performance/reviews?employee_code=EMP-001", headers=hdr(c, HR_EXEC)).status_code == 200
    assert c.get("/api/v1/training/report", headers=hdr(c, EMPLOYEE)).status_code == 403
    assert c.get("/api/v1/training/report", headers=hdr(c, HR_MANAGER)).status_code == 200
    assert c.get("/api/v1/pips/active", headers=hdr(c, HR_MANAGER)).status_code == 200
    assert c.post("/api/v1/promotions/propose", json={"employee_code": "EMP-001", "new_designation": "Senior Software Engineer", "increment_pct": 10, "effective_date": "2026-12-01"}, headers=hdr(c, EMPLOYEE)).status_code == 403
    assert c.post("/api/v1/pips/propose", json={"employee_code": "bad", "action": "complete"}, headers=hdr(c, HR_EXEC)).status_code == 422
    assert c.get("/api/v1/performance/reviews").status_code == 401


# ---- the agent path ---------------------------------------------------------------------------------------------------------------------------------------------
from langchain_core.messages import ToolMessage  # noqa: E402

from fakes import tool_call  # noqa: E402
from hr_agent.agents.subagents import build_for_role, employee_development  # noqa: E402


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


def test_development_tools_by_role_and_nothing_that_decides():
    names = lambda role: {t.name for t in employee_development.tools_for(role)}  # noqa: E731
    own = {"get_appraisal_history", "generate_appraisal_summary", "analyze_skill_gaps", "list_incomplete_mandatory_training", "recommend_training", "get_pip_status"}
    assert names("employee") >= own and names("payroll_officer") >= own and names("sysadmin") == set()
    assert not names("employee") & {"get_team_performance", "list_active_pips", "training_report", "assign_training", "update_pip_status", "propose_promotion"}
    assert {"get_team_performance", "list_active_pips", "propose_promotion"} <= names("manager") and not names("manager") & {"training_report", "assign_training", "update_pip_status"}
    assert {"training_report", "assign_training", "update_pip_status", "propose_promotion"} <= names("hr_executive")
    assert {"training_report", "get_team_performance"} <= names("hr_manager") and not names("hr_manager") & {"assign_training", "update_pip_status", "propose_promotion"}  # the approver does not propose
    forbidden = ("set_rating", "rate_employee", "set_", "start_pip", "terminate", "dismiss", "warn", "set_salary", "give_increment", "approve_", "execute")
    for role in ("employee", "manager", "hr_executive", "hr_manager", "payroll_officer"):
        bad = [t.name for spec in build_for_role(role)[0] if spec["name"] == "employee-development" for t in spec["tools"] if any(f in t.name for f in forbidden)]
        assert not bad, (role, bad)
    from hr_agent.modules.performance.tools import propose_promotion, update_pip_status
    assert set(propose_promotion.args) == {"employee_code", "new_designation", "increment_pct", "effective_date"}  # no salary field
    assert set(update_pip_status.args) == {"employee_code", "action", "new_end_date"}  # no 'start' action or outcome field


def test_hr_executive_promotion_through_the_assistant_needs_a_confirmation_and_then_the_hr_manager():
    make_candidate()
    model = scripted(tool_call("task", {"description": "promote", "subagent_type": "employee-development"}, "t1"),
                     tool_call("propose_promotion", {"employee_code": "EMP-TST1", "new_designation": "Senior Software Engineer", "increment_pct": 10, "effective_date": "2026-12-01"}, "p1"),
                     AIMessage("Proposed."), AIMessage("I asked the HR manager to approve."))
    with TestClient(create_app(model=model)) as cl:
        h = hdr(cl, HR_EXEC)
        tid = cl.post("/api/v1/threads", headers=h).json()["thread_id"]
        ev = stream(cl, f"/api/v1/threads/{tid}/messages", h, {"text": "promote EMP-TST1 to Senior Software Engineer with 10 percent"})
        assert "confirm_required" in [e[0] for e in ev]
        assert q("select count(*) from approval.requests where type='promotion' and status='pending'")[0][0] == 0
        assert stream(cl, f"/api/v1/threads/{tid}/resume", h, {"decisions": [{"type": "approve"}]})[-1][0] == "done"
    assert q("select count(*) from approval.requests where type='promotion' and status='pending'")[0][0] == 1
    assert q("select d.title from hr.designations d join hr.employees e on e.designation_id=d.id where e.code='EMP-TST1'")[0][0] == "Software Engineer"  # nothing changed until the HR manager decides


def test_declining_the_confirmation_assigns_nothing():
    make_candidate()
    model = scripted(tool_call("task", {"description": "x", "subagent_type": "employee-development"}, "t1"),
                     tool_call("assign_training", {"employee_code": "EMP-TST1", "programme": "Leadership Essentials", "due_date": "2026-12-20"}, "a1"), AIMessage("no"), AIMessage("Nothing was assigned."))
    with TestClient(create_app(model=model)) as cl:
        h = hdr(cl, HR_EXEC)
        tid = cl.post("/api/v1/threads", headers=h).json()["thread_id"]
        stream(cl, f"/api/v1/threads/{tid}/messages", h, {"text": "assign leadership training to EMP-TST1"})
        stream(cl, f"/api/v1/threads/{tid}/resume", h, {"decisions": [{"type": "reject", "message": "no"}]})
    assert q("select count(*) from hr.training_records where employee_id=(select id from hr.employees where code='EMP-TST1')")[0][0] == 0


from pydantic import Field  # noqa: E402

from fakes import ScriptedModel  # noqa: E402


class Recording(ScriptedModel):
    calls: list = Field(default_factory=list)

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls.append(list(messages))
        yield from super()._stream(messages, stop=stop, run_manager=run_manager, **kwargs)


def ask(email, *script):
    """Run a scripted conversation as `email`; return the content of every ToolMessage the model saw, by tool-call id."""
    model = Recording(messages=iter([*script]))
    with TestClient(create_app(model=model)) as cl:
        h = hdr(cl, email)
        tid = cl.post("/api/v1/threads", headers=h).json()["thread_id"]
        with cl.stream("POST", f"/api/v1/threads/{tid}/messages", json={"text": "hello"}, headers=h) as r:
            assert r.status_code == 200
            for _ in r.iter_lines():
                pass
    return {m.tool_call_id: str(m.content) for call_ in model.calls for m in call_ if isinstance(m, ToolMessage)}


def test_the_model_sees_codes_not_names_and_an_employee_cannot_read_a_colleagues_appraisal():
    task = tool_call("task", {"description": "x", "subagent_type": "employee-development"}, "t1")
    seen = ask(EMPLOYEE, task, tool_call("get_appraisal_history", {"employee_code": PIP_CODES[0]}, "a1"), tool_call("get_appraisal_history", {}, "a2"), AIMessage("n"), AIMessage("ok"))
    assert "may not perform" in seen["a1"] and "manager_comment" not in seen["a1"]
    assert code_of(EMPLOYEE) in seen["a2"] and "reviews" in seen["a2"]
    name = q("select full_name from hr.employees where code=:c", c=PIP_CODES[0])[0][0]
    hr_seen = ask(HR_EXEC, task, tool_call("get_appraisal_history", {"employee_code": PIP_CODES[0]}, "a1"), tool_call("get_pip_status", {"employee_code": PIP_CODES[0]}, "a2"),
                  tool_call("generate_appraisal_summary", {"employee_code": PIP_CODES[0]}, "a3"), AIMessage("n"), AIMessage("ok"))
    assert PIP_CODES[0] in hr_seen["a1"] and all(name not in v for v in hr_seen.values())
    assert "DRAFT" in hr_seen["a3"] and "does not suggest" in hr_seen["a3"]


def test_the_assistants_pending_approvals_view_hides_names_and_pay_for_a_promotion():
    make_candidate()
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as cl:
        r = call(cl, service.propose_promotion, ctx_of(HR_EXEC), "EMP-TST1", "Senior Software Engineer", 10, TODAY + timedelta(days=7))
    seen = ask(HR_MANAGER, tool_call("task", {"description": "x", "subagent_type": "employee-operations"}, "t1"), tool_call("list_pending_approvals", {}, "l1"), AIMessage("n"), AIMessage("ok"))
    body = seen["l1"]
    assert f'"id": {r["approval_id"]}' in body or f"'id': {r['approval_id']}" in body or str(r["approval_id"]) in body
    assert "Test Person" not in body and "new_gross" not in body and "current_gross" not in body and "pay_band" not in body
