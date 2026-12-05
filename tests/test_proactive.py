"""Phase 7 checks (proactive monitors, compliance, anomaly flags, forecast, policy conflicts, anonymous feedback).

Most tests are evals against the planted facts in data/seed_truth.json: a monitor must find exactly what was planted, say it once, and clear it when the condition ends.
Every row a test adds is removed and every row it changes is restored, so the database ends as it began.
"""
import asyncio
import inspect
import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, ToolMessage
from pydantic import Field
from sqlalchemy import text

from fakes import ScriptedModel, scripted, tool_call
from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.subagents import build_for_role
from hr_agent.core import clock
from hr_agent.core.celery_app import celery_app
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.feedback import sentiment
from hr_agent.modules.feedback import service as feedback
from hr_agent.modules.insights import anomalies, conflicts, forecast
from hr_agent.modules.monitoring import compliance, detectors, digest, rules, schedule, service, tasks

TODAY = date(2026, 11, 27)
TRUTH = json.loads(Path("data/seed_truth.json").read_text())
USERS = TRUTH["test_users"]
HR_EXEC, HR_MANAGER, EMPLOYEE, MANAGER, PAYROLL, SYSADMIN = (USERS[k] for k in ("hr_executive", "hr_manager", "employee", "manager", "payroll_officer", "sysadmin"))
CREATED = ["hr.monitor_findings", "hr.monitor_runs", "hr.notifications", "hr.hr_tasks", "hr.feedback", "audit.events", "hr.performance_reviews"]  # receipts have no id: snapshot by key
UNDO: list = []


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def x(sql, **p):
    with get_engine().begin() as c:
        return c.execute(text(sql), p)


def undo(sql, **p):
    """Register the statement that puts back what a test is about to change."""
    UNDO.append((sql, p))


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in CREATED}
    receipts = set(q("select employee_id, month from hr.feedback_receipts"))
    UNDO.clear()
    yield
    with get_engine().begin() as conn:
        conn.execute(text("set local session_replication_role = replica"))  # LOCAL: ends with this transaction, so the pooled connection keeps its triggers  # cleanup may remove audit rows and undo changes that guards would stop
        for sql, p in reversed(UNDO):
            conn.execute(text(sql), p)
        for t in CREATED:
            conn.execute(text(f"delete from {t} where id > :i"), {"i": mx[t]})
        for e, m in set(conn.execute(text("select employee_id, month from hr.feedback_receipts")).all()) - receipts:
            conn.execute(text("delete from hr.feedback_receipts where employee_id=:e and month=:m"), {"e": e, "m": m})
        conn.execute(text("update hr.hr_tasks set status = status where false"))


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def hdr(c, email):
    return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}


def run(c, name, today=TODAY):
    return call(c, service.run_monitor, name, today)


def codes(name, status="open"):
    return {r[0] for r in q("select e.code from hr.monitor_findings f join hr.employees e on e.id=f.employee_id where f.monitor=:m and f.status=:s", m=name, s=status)}


def keys(name, status="open"):
    return {r[0] for r in q("select dedupe_key from hr.monitor_findings where monitor=:m and status=:s", m=name, s=status)}


# ================================================================ monitors against the planted data ==================================================
def test_probation_monitor_finds_exactly_the_planted_cases_and_tells_manager_and_hr(c):
    r = run(c, "probation_ending")
    assert codes("probation_ending") == set(TRUTH["probation_ending_within_7_days_no_evaluation"]) and r["new"] == 3
    emp = TRUTH["probation_ending_within_7_days_no_evaluation"][0]
    recipients = {x_[0] for x_ in q("select e.code from hr.notifications n join hr.employees e on e.id=n.employee_id where n.ref=:c and n.kind='monitor'", c=emp)}
    mgr = q("select m.code from hr.employees e join hr.employees m on m.id=e.manager_id where e.code=:c", c=emp)[0][0]
    hr = {r_[0] for r_ in q("select e.code from hr.users u join hr.employees e on e.id=u.employee_id where u.role in ('hr_manager','hr_executive')")}
    assert recipients == {mgr} | hr
    assert q("select count(*) from hr.hr_tasks where workflow='monitor:probation_ending' and status='open'")[0][0] == 3


def test_a_second_run_tells_nobody_again(c):
    first = {n: run(c, n)["new"] for n in service.REGISTRY}
    notes = q("select count(*) from hr.notifications")[0][0]
    tasks_ = q("select count(*) from hr.hr_tasks")[0][0]
    second = {n: run(c, n)["new"] for n in service.REGISTRY}
    assert sum(first.values()) > 100 and not any(second.values())
    assert q("select count(*) from hr.notifications")[0][0] == notes and q("select count(*) from hr.hr_tasks")[0][0] == tasks_


def test_finding_clears_when_the_condition_ends_and_comes_back_if_it_returns(c):
    run(c, "probation_ending")
    code = TRUTH["probation_ending_within_7_days_no_evaluation"][0]
    eid = q("select id from hr.employees where code=:c", c=code)[0][0]
    x("insert into hr.performance_reviews (employee_id, cycle, kpi_achievement_pct, rating, manager_comment, status) values (:e,'PROBATION',90,4,'ok','finalized')", e=eid)
    assert run(c, "probation_ending")["resolved"] == 1 and code not in codes("probation_ending") and code in codes("probation_ending", "resolved")
    x("delete from hr.performance_reviews where employee_id=:e and cycle='PROBATION' and manager_comment='ok'", e=eid)
    again = run(c, "probation_ending")
    assert again["new"] == 1 and code in codes("probation_ending")  # a resolved finding that returns is raised and announced again


def test_contract_monitor_flags_expiring_and_expired_contracts(c):
    run(c, "contract_expiring")
    contract = {k.split(":")[1] for k in keys("contract_expiring") if k.startswith("contract:")}
    assert contract == set(TRUTH["contracts_expiring_30d"]) | set(TRUTH["contracts_expired_still_active"])
    sev = dict(q("select e.code, f.severity from hr.monitor_findings f join hr.employees e on e.id=f.employee_id where f.monitor='contract_expiring' and f.dedupe_key like 'contract:%'"))
    assert all(sev[k] == "critical" for k in TRUTH["contracts_expired_still_active"]) and all(sev[k] == "warning" for k in TRUTH["contracts_expiring_30d"])
    docs = {k.split(":")[1] for k in keys("contract_expiring") if k.startswith("document:")}
    assert set(TRUTH["certifications_expiring_or_expired"]) <= docs


def test_attendance_monitor_matches_the_planted_late_and_missing_checkout_staff(c):
    run(c, "attendance")
    late = {k.split(":")[1] for k in keys("attendance") if k.startswith("late:")}
    missing = {k.split(":")[1] for k in keys("attendance") if k.startswith("missing_checkout:")}
    assert late == set(TRUTH["late_more_than_3_nov"])
    left = {r[0] for r in q("select code from hr.employees where status='resigned'")}  # nobody who has left is reminded (EMP-057 resigned on the 15th)
    assert left & set(TRUTH["missing_checkout_nov"]) and missing == set(TRUTH["missing_checkout_nov"]) - left
    # policy 2.2: the employee and the manager are told about repeated lateness
    code = TRUTH["late_more_than_3_nov"][0]
    got = {r[0] for r in q("select e.code from hr.notifications n join hr.employees e on e.id=n.employee_id where n.ref=:c and n.title='Repeated late arrivals'", c=code)}
    mgr = q("select m.code from hr.employees e join hr.employees m on m.id=e.manager_id where e.code=:c", c=code)[0][0]
    assert got == {code, mgr}


def test_approval_monitor_reminds_after_48_hours_and_escalates_after_96(c):
    run(c, "approvals_pending")
    now = clock.now()  # DB timestamps are aware (company time)
    rows = q("select id, created_at from approval.requests where status='pending'")
    expect_remind = {f"approval:{i}:reminder" for i, t in rows if timedelta(hours=48) <= now - t < timedelta(hours=96)}
    expect_escalate = {f"approval:{i}:escalated" for i, t in rows if now - t >= timedelta(hours=96)}
    assert keys("approvals_pending") == expect_remind | expect_escalate
    if expect_escalate:  # an escalated approval also reaches the HR manager
        ref = sorted(expect_escalate)[0].rsplit(":", 1)[0]
        got = {r[0] for r in q("select u.role from hr.notifications n join hr.users u on u.employee_id=n.employee_id where n.ref=:r", r=ref)}
        assert "hr_manager" in got


def test_overdue_tasks_and_training_match_the_database(c):
    run(c, "tasks_overdue")
    run(c, "training_overdue")
    due = {r[0] for r in q("select id from hr.hr_tasks where status='open' and due_date < :d and workflow not like 'monitor:%'", d=TODAY)}
    assert {int(k.split(":")[1]) for k in keys("tasks_overdue")} >= due
    people = {r[0] for r in q("select e.code from hr.training_records t join hr.training_programs p on p.id=t.program_id join hr.employees e on e.id=t.employee_id "
                              "where p.mandatory and t.status<>'completed' and t.due_date < :d and e.status in ('active','probation')", d=TODAY)}
    assert {k.split(":")[0] for k in keys("training_overdue")} == people


def test_grievance_monitor_says_case_code_only_and_escalates_late_cases(c):
    run(c, "grievances_unacknowledged")
    expect = {r[0] for r in q("select case_code from hr.grievances where status='open' and acknowledged_at is null and acknowledge_by < :d", d=TODAY)}
    assert {k.split(":")[0] for k in keys("grievances_unacknowledged")} == expect and expect
    cats = {r[0].lower() for r in q("select distinct category from hr.grievances")}
    text_ = " ".join(r[0] + " " + r[1] for r in q("select title, body from hr.notifications where kind='monitor' and title='Grievance case not acknowledged'")).lower()
    assert text_ and not any(cat in text_ for cat in cats) and "harass" not in text_  # case code only, never the category
    hol = {r[0] for r in q("select holiday_date from hr.holidays")}
    late_days = {}
    for case, due in q("select case_code, acknowledge_by from hr.grievances where status='open' and acknowledged_at is null and acknowledge_by < :d", d=TODAY):
        n, d = 0, due
        while d < TODAY:
            d += timedelta(days=1)
            n += clock.is_work_day(d, hol)
        late_days[case] = n
    assert {k.split(":")[0] for k in keys("grievances_unacknowledged") if k.endswith(":escalated")} == {c_ for c_, n in late_days.items() if n >= rules.GRIEVANCE_ESCALATE_WORKING_DAYS}
    assert {k.split(":")[0] for k in keys("grievances_unacknowledged") if k.endswith(":reminder")} == {c_ for c_, n in late_days.items() if n < rules.GRIEVANCE_ESCALATE_WORKING_DAYS}
    hr_mgr = q("select employee_id from hr.users where role='hr_manager'")[0][0]
    escalated = [k for k in keys("grievances_unacknowledged") if k.endswith(":escalated")]
    for k in escalated:
        assert q("select count(*) from hr.notifications where employee_id=:e and ref=:r", e=hr_mgr, r=k.split(":")[0])[0][0] >= 1


def test_a_case_one_working_day_late_is_only_a_reminder(c):
    undo("delete from hr.grievances where case_code='GRV-T01'")
    x("insert into hr.grievances (case_code, employee_id, category, severity, status, assigned_officer_id, summary, created_at, acknowledge_by) "
      "select 'GRV-T01', employee_id, category, severity, 'open', assigned_officer_id, summary, now(), date '2026-11-25' from hr.grievances where case_code='GRV-005'")
    run(c, "grievances_unacknowledged")
    assert keys("grievances_unacknowledged") >= {"GRV-T01:reminder"} and "GRV-T01:escalated" not in keys("grievances_unacknowledged")
    officer = q("select assigned_officer_id from hr.grievances where case_code='GRV-T01'")[0][0]
    hr_mgr = q("select employee_id from hr.users where role='hr_manager'")[0][0]
    to = {r[0] for r in q("select employee_id from hr.notifications where ref='GRV-T01'")}
    assert to == {officer} - {hr_mgr} or to == {officer}  # the officer only; the HR manager hears at 2 working days


def test_acknowledging_a_case_clears_its_finding(c):
    run(c, "grievances_unacknowledged")
    case = sorted(k.split(":")[0] for k in keys("grievances_unacknowledged"))[0]
    prev = q("select acknowledged_at from hr.grievances where case_code=:c", c=case)[0][0]
    undo("update hr.grievances set acknowledged_at=:a where case_code=:c", a=prev, c=case)
    x("update hr.grievances set acknowledged_at=now() where case_code=:c", c=case)
    run(c, "grievances_unacknowledged")
    assert not any(k.startswith(case + ":") for k in keys("grievances_unacknowledged"))


def test_a_failing_monitor_is_logged_without_data_and_raises_nothing_new(c, monkeypatch):
    async def boom(s, today):
        raise RuntimeError("secret EMP-001 detail")
    monkeypatch.setitem(service.REGISTRY, "probation_ending", boom)
    with pytest.raises(RuntimeError):
        run(c, "probation_ending")
    row = q("select status, error, found from hr.monitor_runs where monitor='probation_ending' order by id desc limit 1")[0]
    assert row == ("failed", "RuntimeError", 0)  # the class name only, never the message
    assert not keys("probation_ending")


def test_unknown_monitor_is_refused(c):
    with pytest.raises(Invalid):
        run(c, "no_such_monitor")


# ================================================================ schedule and tasks ================================================================
def test_every_monitor_has_a_schedule_and_every_scheduled_task_exists():
    from hr_agent.modules.attendance import tasks as _attendance  # noqa: F401  (registers hr.mark_absences)
    from hr_agent.modules.employees import tasks as _employees  # noqa: F401  (registers hr.apply_job_changes)
    from hr_agent.modules.knowledge import tasks as _knowledge  # noqa: F401  (registers hr.index_document and hr.fail_stuck_indexing, as worker.py does)
    from hr_agent.modules.leave import tasks as _leave  # noqa: F401  (registers hr.remind_comp_leave)
    from hr_agent.modules.retention import tasks as _retention  # noqa: F401  (registers hr.retention)
    scheduled_tasks = {v["task"] for v in schedule.BEAT_SCHEDULE.values()}
    assert scheduled_tasks <= set(celery_app.tasks), scheduled_tasks - set(celery_app.tasks)
    scheduled_monitors = {v["args"][0] for v in schedule.BEAT_SCHEDULE.values() if v["task"] == "hr.monitor"}
    assert scheduled_monitors == set(detectors.DETECTORS)  # a detector nobody schedules would never run
    assert {"hr.compliance", "hr.anomalies", "hr.expire_approvals", "hr.monthly_digest", "hr.purge_feedback"} <= scheduled_tasks
    assert all(v["schedule"] is not None for v in schedule.BEAT_SCHEDULE.values())
    assert celery_app.conf.timezone == "Asia/Dhaka"


def test_worker_wires_the_beat_schedule():
    import hr_agent.worker as worker
    assert worker.app.conf.beat_schedule == schedule.BEAT_SCHEDULE


def test_celery_task_runs_a_monitor_end_to_end():
    """The task opens its own database engine, runs the monitor and records the run. Runs in-process (no broker needed)."""
    out = tasks.run_monitor.run("probation_ending")
    assert out["monitor"] == "probation_ending" and out["found"] >= 0
    assert q("select status from hr.monitor_runs where monitor='probation_ending' order by id desc limit 1")[0][0] == "ok"


def test_a_failed_celery_monitor_is_swallowed_and_recorded(monkeypatch):
    async def boom(s, today):
        raise ValueError("x")
    monkeypatch.setitem(service.REGISTRY, "probation_ending", boom)
    assert tasks.run_monitor.run("probation_ending") is None  # the schedule keeps going
    assert q("select status, error from hr.monitor_runs where monitor='probation_ending' order by id desc limit 1")[0] == ("failed", "ValueError")


def test_expiry_job_closes_old_pending_approvals_through_the_engine(c):
    rid, expires = q("select id, expires_at from approval.requests where status='pending' order by id limit 1")[0]
    for i, u, p in q("select id, used, pending from hr.leave_balances"):  # closing a leave request gives its days back
        undo("update hr.leave_balances set used=:u, pending=:p where id=:i", u=u, p=p, i=i)
    for i, st in q("select id, status from hr.leave_requests"):
        undo("update hr.leave_requests set status=:s where id=:i", s=st, i=i)
    undo("update approval.requests set status='pending', decided_at=null, reason=null, expires_at=:e where id=:i", e=expires, i=rid)
    x("update approval.requests set expires_at=:t where id=:i", t=datetime.now() - timedelta(hours=1), i=rid)
    assert asyncio.run(_expire()) >= 1
    assert q("select status from approval.requests where id=:i", i=rid)[0][0] == "expired"


async def _expire():
    from sqlalchemy.ext.asyncio import create_async_engine

    from hr_agent.core import db
    from hr_agent.core.config import settings
    engine = create_async_engine(settings.DATABASE_URL)
    previous = db._maker
    db.configure(engine)
    try:
        return await service.expire_approvals()
    finally:
        db._maker = previous
        await engine.dispose()


def test_monthly_digest_writes_last_months_report_and_tells_the_hr_manager(c, tmp_path, monkeypatch):
    from hr_agent.core.config import settings
    monkeypatch.setattr(settings, "REPORTS_DIR", str(tmp_path))
    out = call(c, digest.send_monthly_digest)
    assert out["month"] == "2026-10" and (tmp_path / out["files"]["pdf"]).stat().st_size > 1000
    assert q("select count(*) from hr.notifications n join hr.users u on u.employee_id=n.employee_id where u.role='hr_manager' and n.ref='report:2026-10'")[0][0] == 1


# ================================================================ compliance ================================================================
def test_statutory_rules_are_versioned_and_marked_as_placeholders():
    assert rules.STATUTORY_VERSION.startswith("FICTIONAL")
    for r in rules.RULES.values():
        assert r.limit > 0 and r.source and r.effective_from
        if r.kind == "statute":
            assert "FICTIONAL" in r.source  # nobody can mistake a placeholder for the law
    assert set(rules.LEAVE_MINIMUM_RULES.values()) <= set(rules.RULES)


def test_compliance_findings_carry_the_rule_version_and_tell_the_hr_manager_once_per_run(c):
    for name in compliance.CHECKS:
        run(c, f"compliance:{name}")
    versions = {r[0] for r in q("select distinct rules_version from hr.monitor_findings where monitor like 'compliance:%'")}
    assert versions == {rules.STATUTORY_VERSION}
    assert codes("compliance:contract_expired_active") == set(TRUTH["contracts_expired_still_active"])
    hr_mgr = q("select employee_id from hr.users where role='hr_manager'")[0][0]
    per_check = q("select count(*) from hr.notifications where employee_id=:e and kind='monitor' and ref like 'compliance:%'", e=hr_mgr)[0][0]
    assert per_check == len([n for n in compliance.CHECKS if keys(f"compliance:{n}")])  # one summary per check, not one per person
    assert q("select count(*) from hr.notifications where kind='monitor' and ref like 'compliance:%' and employee_id<>:e", e=hr_mgr)[0][0] == 0


def test_clean_rules_raise_nothing_and_a_planted_breach_is_found_then_cleared(c):
    for name in ("leave_entitlement", "minimum_wage", "probation_length", "weekly_hours"):
        assert run(c, f"compliance:{name}")["found"] == 0, name
    # leave policy below the statutory minimum is a finding about the policy
    undo("update hr.leave_policies set annual_quota=18 where leave_type='annual'")
    x("update hr.leave_policies set annual_quota=10 where leave_type='annual'")
    assert run(c, "compliance:leave_entitlement")["new"] == 1
    assert q("select severity from hr.monitor_findings where monitor='compliance:leave_entitlement' and status='open'")[0][0] == "critical"
    x("update hr.leave_policies set annual_quota=18 where leave_type='annual'")
    assert run(c, "compliance:leave_entitlement")["resolved"] == 1
    # pay below the minimum wage
    code = "EMP-100"
    sid, gross = q("select s.id, s.gross from hr.salary_structures s join hr.employees e on e.id=s.employee_id where e.code=:c order by s.effective_from desc limit 1", c=code)[0]
    undo("update hr.salary_structures set gross=:g where id=:i", g=gross, i=sid)
    x("update hr.salary_structures set gross=12000 where id=:i", i=sid)
    run(c, "compliance:minimum_wage")
    assert code in {k.split(":")[0] for k in keys("compliance:minimum_wage")}
    # probation longer than the maximum
    pe, jd = q("select probation_end, join_date from hr.employees where code=:c", c=code)[0]
    undo("update hr.employees set probation_end=:p where code=:c", p=pe, c=code)
    x("update hr.employees set probation_end = join_date + 200 where code=:c", c=code)
    run(c, "compliance:probation_length")
    assert code in {k for k in keys("compliance:probation_length")}


def test_weekly_hours_check_catches_a_planted_overlong_week(c):
    rows = q("select a.id, a.worked_minutes, a.overtime_minutes from hr.attendance_records a join hr.employees e on e.id=a.employee_id where e.code='EMP-100' and a.work_date between date '2026-11-15' and date '2026-11-19' order by a.work_date")
    assert len(rows) == 5
    for i, w, o in rows:
        undo("update hr.attendance_records set worked_minutes=:w, overtime_minutes=:o where id=:i", w=w, o=o, i=i)
    x("update hr.attendance_records set worked_minutes=780, overtime_minutes=300 where id = any(:ids)", ids=[r[0] for r in rows])
    run(c, "compliance:weekly_hours")
    assert [k for k in keys("compliance:weekly_hours") if k.startswith("EMP-100:")] == ["EMP-100:2026-11-15"]  # a 65-hour week with 25 hours of overtime
    row = q("select detail, data from hr.monitor_findings where monitor='compliance:weekly_hours' and dedupe_key='EMP-100:2026-11-15'")[0]
    assert "above the maximum" in row[0] and row[1]["worked_hours"] == 65.0
    run(c, "compliance:daily_overtime")
    assert "EMP-100:2026-11-15" in keys("compliance:daily_overtime")  # 5 h of overtime on one day is above the 3 h limit


def test_weekly_overtime_alone_above_the_company_limit_is_found(c):
    rows = q("select a.id, a.worked_minutes, a.overtime_minutes from hr.attendance_records a join hr.employees e on e.id=a.employee_id where e.code='EMP-101' and a.work_date between date '2026-11-08' and date '2026-11-12' order by a.work_date")
    assert len(rows) == 5
    for i, w, o in rows:
        undo("update hr.attendance_records set worked_minutes=:w, overtime_minutes=:o where id=:i", w=w, o=o, i=i)
    x("update hr.attendance_records set worked_minutes=660, overtime_minutes=160 where id = any(:ids)", ids=[r[0] for r in rows])  # 55 h in the week (under 60) but 13 h 20 min of overtime (over 12)
    run(c, "compliance:weekly_hours")
    assert "EMP-101:2026-11-08" in keys("compliance:weekly_hours")
    assert "overtime above the company limit" in q("select detail from hr.monitor_findings where monitor='compliance:weekly_hours' and dedupe_key='EMP-101:2026-11-08'")[0][0]


# ================================================================ anomaly flags ================================================================
def test_robust_score_does_not_flag_small_numbers_or_uniform_groups():
    assert anomalies.robust_z(1, [0] * 20) < anomalies.Z_FLAG  # one late day in a group of zeros is nothing
    assert anomalies.robust_z(10, [0, 1, 0, 2, 1, 0, 1, 0, 1, 2]) > anomalies.Z_FLAG
    rows = [(i, f"EMP-{i}", 1, 0.0) for i in range(8)] + [(9, "EMP-9", 1, 4.0)]
    assert anomalies._outliers(rows, minimum=5) == []  # high score but below the minimum amount
    assert [r[1] for r in anomalies._outliers(rows[:-1] + [(9, "EMP-9", 1, 9.0)], minimum=5)] == ["EMP-9"]


def test_a_tiny_department_is_compared_with_the_company_not_with_itself():
    assert anomalies.baseline([1.0, 9.0], [1.0] * 50) == [1.0] * 50 and anomalies.baseline([1.0] * 6, [0.0] * 50) == [1.0] * 6


def test_payroll_anomalies_find_the_planted_ghost_and_nothing_false_about_bank_accounts(c):
    run(c, "anomaly:payroll_after_exit")
    assert codes("anomaly:payroll_after_exit") == {TRUTH["ghost_payroll_employee"]}
    assert run(c, "anomaly:duplicate_bank_account")["found"] == 0  # the seed has no shared account


def test_shared_bank_account_is_critical_and_never_shows_the_number(c):
    a, b = "EMP-100", "EMP-101"
    acct_b, idx_b = q("select bank_account, bank_account_index from hr.employees where code=:c", c=b)[0]
    undo("update hr.employees set bank_account=:a, bank_account_index=:i where code=:c", a=acct_b, i=idx_b, c=b)
    x("update hr.employees set (bank_account, bank_account_index)=(select bank_account, bank_account_index from hr.employees where code=:a) where code=:b", a=a, b=b)
    from hr_agent.core import crypto
    secret = crypto.decrypt(q("select bank_account from hr.employees where code=:a", a=a)[0][0])  # the readable number must not appear either
    run(c, "anomaly:duplicate_bank_account")
    row = q("select severity, detail, data from hr.monitor_findings where monitor='anomaly:duplicate_bank_account' and status='open'")[0]
    assert row[0] == "critical" and set(row[2]["employees"]) == {a, b} and secret not in json.dumps(row[1:], default=str)


def test_absence_pattern_never_reads_leave():
    src = inspect.getsource(anomalies.weekend_absence_pattern)
    assert "status='absent'" in src and "leave" not in src.lower().replace("weekly holiday", "").replace("leave of any kind is not read", "")  # no leave or sick-leave table or status is used


def test_anomaly_findings_are_flags_and_hold_no_free_text(c):
    for n in anomalies.DETECTORS:
        run(c, f"anomaly:{n}")
    rows = q("select detail, data from hr.monitor_findings where monitor like 'anomaly:%'")
    assert rows
    for detail, data in rows:
        assert len(detail) <= 200 and all(isinstance(v, (int, float, str, list, bool)) for v in (data or {}).values())
        assert not any(w in detail.lower() for w in ("fraud", "guilty", "steal", "lying", "suspicious"))  # flags never accuse


# ================================================================ who may read findings ================================================================
def test_hr_roles_read_findings_and_others_cannot(c):
    run(c, "probation_ending")
    run(c, "anomaly:late_pattern")
    run(c, "anomaly:payroll_after_exit")
    hrx = call(c, service.list_findings, ctx_of(HR_EXEC), monitor="probation_ending")
    assert {r["employee_code"] for r in hrx} == set(TRUTH["probation_ending_within_7_days_no_evaluation"])
    for email in (EMPLOYEE, MANAGER, SYSADMIN):
        with pytest.raises(Forbidden):
            call(c, service.list_findings, ctx_of(email))
    # attendance anomalies need the HR permission, pay anomalies need the payroll one
    with pytest.raises(Forbidden):
        call(c, service.list_findings, ctx_of(HR_EXEC), monitor="anomaly:payroll_after_exit")
    assert call(c, service.list_findings, ctx_of(HR_MANAGER), monitor="anomaly:payroll_after_exit")
    pay = call(c, service.list_findings, ctx_of(PAYROLL), monitor="anomaly:payroll_after_exit")
    assert {r["employee_code"] for r in pay} == {TRUTH["ghost_payroll_employee"]}
    with pytest.raises(Forbidden):
        call(c, service.list_findings, ctx_of(PAYROLL), monitor="anomaly:late_pattern")
    with pytest.raises(Forbidden):
        call(c, service.list_findings, ctx_of(PAYROLL), monitor="probation_ending")
    assert {m["monitor"] for m in call(c, service.overview, ctx_of(PAYROLL))} == {f"anomaly:{n}" for n in anomalies.PAYROLL_DETECTORS}


def test_reading_findings_is_audited(c):
    run(c, "probation_ending")
    before = q("select count(*) from audit.events where action='monitor.read'")[0][0]
    call(c, service.list_findings, ctx_of(HR_EXEC), monitor="probation_ending")
    assert q("select count(*) from audit.events where action='monitor.read'")[0][0] == before + 1
    assert q("select role from audit.events where action='monitor.run' order by id desc limit 1")[0][0] == "system"


def test_acknowledging_keeps_the_finding_open_until_the_condition_clears(c):
    run(c, "probation_ending")
    fid = call(c, service.list_findings, ctx_of(HR_EXEC), monitor="probation_ending")[0]["id"]
    assert call(c, service.acknowledge, ctx_of(HR_EXEC), fid, "looking at it")["status"] == "acknowledged"
    assert run(c, "probation_ending")["new"] == 0  # not raised or announced again
    assert q("select status, note from hr.monitor_findings where id=:i", i=fid)[0] == ("acknowledged", "looking at it")
    assert call(c, service.list_findings, ctx_of(HR_EXEC), monitor="probation_ending", status="acknowledged")[0]["acknowledged"] is True
    with pytest.raises(NotFound):  # a role that may not see it gets the same answer as for a missing id
        call(c, service.acknowledge, ctx_of(EMPLOYEE), fid)
    run(c, "anomaly:payroll_after_exit")
    pid = call(c, service.list_findings, ctx_of(HR_MANAGER), monitor="anomaly:payroll_after_exit")[0]["id"]
    with pytest.raises(NotFound):
        call(c, service.acknowledge, ctx_of(HR_EXEC), pid)


def test_only_the_hr_manager_can_run_a_check_on_demand(c):
    assert call(c, service.run_now, ctx_of(HR_MANAGER), "probation_ending")["monitor"] == "probation_ending"
    for email in (HR_EXEC, PAYROLL, EMPLOYEE):
        with pytest.raises((Forbidden, NotFound)):
            call(c, service.run_now, ctx_of(email), "probation_ending")


def test_findings_endpoints(c):
    run(c, "probation_ending")
    r = c.get("/api/v1/monitoring/findings?monitor=probation_ending", headers=hdr(c, HR_EXEC))
    assert r.status_code == 200 and len(r.json()) == 3
    assert c.get("/api/v1/monitoring/findings", headers=hdr(c, EMPLOYEE)).status_code == 403
    assert c.get("/api/v1/monitoring/overview", headers=hdr(c, HR_EXEC)).status_code == 200
    fid = r.json()[0]["id"]
    assert c.post(f"/api/v1/monitoring/findings/{fid}/acknowledge", json={"note": "ok"}, headers=hdr(c, HR_EXEC)).json()["status"] == "acknowledged"
    assert c.post("/api/v1/monitoring/run/probation_ending", headers=hdr(c, HR_EXEC)).status_code == 403
    assert c.post("/api/v1/monitoring/run/compliance:minimum_wage", headers=hdr(c, HR_MANAGER)).status_code == 200  # names with a colon route correctly


# ================================================================ forecast ================================================================
def test_projection_is_exact_for_steady_numbers_and_the_range_widens():
    path = forecast.project(100, [4] * 12, [1] * 12, 3)
    assert [p["headcount"] for p in path] == [103, 106, 109] and all(p["low"] == p["high"] == p["headcount"] for p in path)  # no variation, no range
    wobbly = forecast.project(100, [6, 2, 5, 1] * 3, [0, 3, 1, 2] * 3, 6)
    widths = [p["high"] - p["low"] for p in wobbly]
    assert widths == sorted(widths) and widths[-1] > widths[0] > 0
    assert all(p["low"] <= p["headcount"] <= p["high"] for p in wobbly)


def test_backtest_compares_with_what_really_happened():
    series = [(date(2025, m, 1), 100 + 3 * (m - 1), 4, 1) for m in range(1, 13)]  # a perfectly steady +3 a month
    bt = forecast.backtest(series)
    assert bt["mean_abs_error_headcount"] == 0 and bt["actual_inside_range"] == "3 of 3"
    assert forecast.backtest(series[:5]) is None  # not enough history is said, not guessed


def test_forecast_for_hr_uses_complete_months_only_and_carries_its_backtest(c):
    out = call(c, forecast.forecast_headcount, ctx_of(HR_MANAGER), 6)
    assert out["as_of"].startswith("2026-10") and [p["month"] for p in out["forecast"]] == ["2026-11", "2026-12", "2027-01", "2027-02", "2027-03", "2027-04"]
    assert out["backtest"] and out["backtest"]["months_held_out"] == 3 and "caveat" in out and out["based_on_months"] == 12
    assert out["replacement_hires_to_hold_headcount"] >= out["expected_leavers_in_period"] - 1e-9
    assert all(p["low"] <= p["headcount"] <= p["high"] for p in out["forecast"])
    assert out["headcount_now"] == q("select headcount_start + joiners - leavers from analytics.v_attrition_monthly where month=date '2026-10-01'")[0][0]


def test_forecast_validates_and_is_for_hr_only(c):
    for bad in (0, 13):
        with pytest.raises(Invalid):
            call(c, forecast.forecast_headcount, ctx_of(HR_EXEC), bad)
    for email in (EMPLOYEE, MANAGER, PAYROLL, SYSADMIN):  # the payroll officer may run analytics but not forecasts
        with pytest.raises(Forbidden):
            call(c, forecast.forecast_headcount, ctx_of(email), 6)
    assert c.get("/api/v1/insights/forecast/headcount?months=3", headers=hdr(c, HR_EXEC)).status_code == 200
    assert c.get("/api/v1/insights/forecast/headcount", headers=hdr(c, EMPLOYEE)).status_code == 403


# ================================================================ policy conflicts ================================================================
def test_conflict_detector_finds_exactly_the_planted_conflicts(c):
    out = call(c, conflicts.find_conflicts, ctx_of(HR_MANAGER))
    found = {k["topic"]: {s["value"] for s in k["statements"]} for k in out["conflicts"]}
    assert found == {"annual leave days": {15, 18}, "late grace period": {10, 15}}
    planted = {p["topic"] for p in TRUTH["policy_conflicts"]}
    assert planted == set(found)
    assert out["superseded_documents_ignored"] == len(TRUTH["superseded_documents"])
    leave = next(k for k in out["conflicts"] if k["topic"] == "annual leave days")
    assert "Leave Policy" in leave["suggested_source"] and "HR Manager decides" in leave["decision"]
    docs = {s["file"] for s in leave["statements"]}
    assert not any("leave_v1" in d for d in docs)  # the superseded version is not a party to a conflict


def test_conflict_detector_reads_numbers_the_way_people_write_them():
    annual = conflicts.TOPICS[0]
    probation = next(t for t in conflicts.TOPICS if t.name == "probation period")
    assert conflicts.value_in("Permanent employees receive 15 days of annual leave", annual) == 15
    assert conflicts.value_in("Annual (earned) leave: 18 working days per calendar year", annual) == 18
    assert conflicts.value_in("Annual leave needs at least 7 days notice", annual) is None  # notice is not the entitlement
    assert conflicts.value_in("Up to 10 unused days may be carried forward", annual) is None
    assert conflicts.value_in("New permanent employees serve a probation period of six months", probation) == 180
    assert conflicts.value_in("The probation period for new permanent employees is 180 days from the joining date", probation) == 180  # six months and 180 days agree


def test_policy_conflicts_are_for_hr_only(c):
    for email in (EMPLOYEE, MANAGER, PAYROLL, SYSADMIN):
        with pytest.raises(Forbidden):
            call(c, conflicts.find_conflicts, ctx_of(email))
    assert c.get("/api/v1/insights/policy-conflicts", headers=hdr(c, HR_EXEC)).status_code == 200


# ================================================================ anonymous feedback ================================================================
def test_feedback_tables_have_no_way_to_name_the_sender():
    cols = {r[0] for r in q("select column_name from information_schema.columns where table_schema='hr' and table_name='feedback'")}
    assert cols == {"id", "month", "department_id", "topic", "rating", "sentiment", "comment"}
    assert not {r[0] for r in q("select column_name from information_schema.columns where table_schema='hr' and table_name='feedback_receipts'")} & {"feedback_id", "topic", "rating", "comment"}


def test_submit_stores_without_identity_and_only_once_a_month(c):
    r = call(c, feedback.submit, ctx_of(EMPLOYEE), "workload", 2, "Deadlines are tight and the team is stressed")
    assert r["anonymous"] is True
    row = q("select month, topic, rating, sentiment, comment from hr.feedback order by id desc limit 1")[0]
    assert row[0] == date(2026, 11, 1) and row[1:4] == ("workload", 2, -1)  # the month only, never a date or time
    assert q("select count(*) from hr.feedback_receipts where employee_id=:e", e=ctx_of(EMPLOYEE).employee_id)[0][0] == 1
    with pytest.raises(Conflict):
        call(c, feedback.submit, ctx_of(EMPLOYEE), "pay", 3)


def test_the_sender_is_not_in_the_audit_trail(c):
    before = q("select coalesce(max(id),0) from audit.events")[0][0]
    call(c, feedback.submit, ctx_of(EMPLOYEE), "culture", 4, "Friendly team")
    assert q("select count(*) from audit.events where id > :i and action like 'feedback%'", i=before)[0][0] == 0


@pytest.mark.parametrize("comment", ["Mail me at someone@example.com", "Call 01712345678 about it", "EMP-014 is the problem", "See https://x.example/y", ])
def test_comments_with_contact_details_or_codes_are_refused(c, comment):
    with pytest.raises(Invalid):
        call(c, feedback.submit, ctx_of(EMPLOYEE), "other", 2, comment)
    assert q("select count(*) from hr.feedback_receipts where employee_id=:e", e=ctx_of(EMPLOYEE).employee_id)[0][0] == 0  # a refused comment does not use up the month


def test_comments_naming_a_colleague_are_refused(c):
    name = q("select full_name from hr.employees where code='EMP-014'")[0][0]
    with pytest.raises(Invalid):
        call(c, feedback.submit, ctx_of(EMPLOYEE), "management", 1, f"{name} shouts at us")


def test_feedback_validates_topic_and_rating_and_is_not_for_the_sysadmin(c):
    for topic, rating in (("nope", 3), ("pay", 0), ("pay", 6)):
        with pytest.raises(Invalid):
            call(c, feedback.submit, ctx_of(EMPLOYEE), topic, rating)
    with pytest.raises(Forbidden):
        call(c, feedback.submit, ctx_of(SYSADMIN), "pay", 3)


def test_a_small_department_is_not_recorded(c, monkeypatch):
    monkeypatch.setattr(feedback, "MIN_GROUP", 10**6)
    call(c, feedback.submit, ctx_of(EMPLOYEE), "tools", 3)
    assert q("select department_id from hr.feedback order by id desc limit 1")[0][0] is None


def seed_feedback(n, topic="workload", month=date(2026, 11, 1), dept=1, rating=2, sentiment_=-1, comment="The deadlines create pressure"):
    for _ in range(n):
        x("insert into hr.feedback (month, department_id, topic, rating, sentiment, comment) values (:m,:d,:t,:r,:s,:c)", m=month, d=dept, t=topic, r=rating, s=sentiment_, c=comment)


def test_a_group_under_five_responses_is_not_shown(c):
    seed_feedback(4)
    out = call(c, feedback.summary, ctx_of(HR_MANAGER), months=1)
    assert out["shown"] is False and out["responses"] is None and out["topics"] == []


def test_summary_shows_aggregates_never_a_single_comment(c):
    seed_feedback(6, "workload", rating=2, comment="The deadlines create pressure")
    seed_feedback(3, "pay", rating=5, sentiment_=2, comment="Salary secret phrase zebra")
    seed_feedback(1, "workload", rating=2, comment="Kubernetes migration weekends")  # one person's own wording
    out = call(c, feedback.summary, ctx_of(HR_MANAGER), months=1)
    assert out["shown"] and out["responses"] == 10
    t = {x_["topic"]: x_ for x_ in out["topics"]}
    assert set(t) == {"workload"} and out["topics_hidden_small_group"] == 1  # pay has 3 responses, so it is hidden
    assert "kubernetes" not in json.dumps(out).lower()
    assert t["workload"]["average_rating"] == 2.0 and t["workload"]["low_ratings_pct"] == 100 and t["workload"]["average_sentiment"] == -1.0
    words = {w for w, _ in t["workload"]["common_words"]}
    assert {"deadlines", "create", "pressure"} <= words
    blob = json.dumps(out)
    assert "zebra" not in blob and "secret" not in blob  # words from fewer than 5 comments never appear
    assert "The deadlines create pressure" not in blob  # no comment is returned as written


def test_a_word_used_by_fewer_than_five_people_is_not_exposed():
    comments = ["our manager listens carefully"] * 4 + ["unique-ish phrase kubernetes migration"] + ["our manager helps"] * 2
    got = dict(sentiment.common_words(comments, 5))
    assert "manager" in got and "kubernetes" not in got and "listens" not in got


def test_summary_is_for_hr_and_audited(c):
    for email in (EMPLOYEE, MANAGER, PAYROLL, SYSADMIN):
        with pytest.raises(Forbidden):
            call(c, feedback.summary, ctx_of(email))
    before = q("select count(*) from audit.events where action='feedback.read'")[0][0]
    call(c, feedback.summary, ctx_of(HR_EXEC), months=1)
    assert q("select count(*) from audit.events where action='feedback.read'")[0][0] == before + 1
    with pytest.raises(Invalid):
        call(c, feedback.summary, ctx_of(HR_EXEC), months=1, department_code="ZZZ")


def test_old_comments_are_cleared_and_ratings_kept(c):
    seed_feedback(1, month=date(2026, 5, 1), comment="old comment")
    seed_feedback(1, month=date(2026, 11, 1), comment="new comment")
    assert call(c, feedback.purge_comments, TODAY) == 1
    rows = dict(q("select month::text, comment from hr.feedback where id > (select max(id)-2 from hr.feedback)"))
    assert rows["2026-05-01"] is None and rows["2026-11-01"] == "new comment"
    assert q("select rating from hr.feedback where month=date '2026-05-01' order by id desc limit 1")[0][0] == 2


GOLDEN = [("The manager is supportive and the team is friendly", 1), ("Workload is terrible and I am exhausted", -1), ("I am not happy with the pressure", -1), ("Not bad, the schedule is flexible", 1),
          ("Great learning opportunity and clear goals", 1), ("Slow approvals and confusing process", -1), ("We use laptops", 0), ("Unfair pay and poor recognition", -1),
          ("Trust and respectful communication, improved a lot", 1), ("The delay is frustrating", -1)]


def test_sentiment_scores_a_small_golden_set_correctly_and_never_leaves_its_range():
    hits = sum(1 for text_, sign in GOLDEN if (sentiment.score(text_) > 0) - (sentiment.score(text_) < 0) == sign)
    assert hits >= 9, hits  # a word list is rough: at least 9 of 10 right on a hand-made set
    assert sentiment.score("not happy") < 0 < sentiment.score("happy") and sentiment.score("not bad") > 0
    assert -3 <= sentiment.score("bad " * 20) <= 3 and sentiment.score("good " * 20) == 3


def test_feedback_endpoints(c):
    h = hdr(c, MANAGER)
    r = c.post("/api/v1/feedback", json={"topic": "growth", "rating": 4, "comment": "Good learning"}, headers=h)
    assert r.status_code == 200 and r.json()["anonymous"] is True
    assert c.post("/api/v1/feedback", json={"topic": "pay", "rating": 3}, headers=h).status_code == 409  # one a month
    assert c.post("/api/v1/feedback", json={"topic": "nope", "rating": 3}, headers=hdr(c, EMPLOYEE)).status_code == 422
    assert c.get("/api/v1/feedback/summary", headers=hdr(c, EMPLOYEE)).status_code == 403
    assert c.get("/api/v1/feedback/summary?months=1", headers=hdr(c, HR_EXEC)).status_code == 200
    assert c.post("/api/v1/feedback", json={"topic": "pay", "rating": 3}, headers={}).status_code == 401


# ================================================================ the assistant side ================================================================
def test_the_assistant_cannot_submit_feedback_or_change_a_finding():
    names = {t.name for role in ("employee", "manager", "hr_executive", "hr_manager", "payroll_officer", "sysadmin") for spec in build_for_role(role)[0] for t in spec["tools"]}
    assert not {n for n in names if "feedback" in n and n != "get_feedback_summary"}
    assert not {n for n in names if n.startswith(("acknowledge", "resolve", "dismiss", "run_monitor", "snooze", "submit_feedback"))}


def test_compliance_monitoring_is_offered_to_hr_and_the_payroll_officer_only():
    offers = {role: {s["name"] for s in build_for_role(role)[0]} for role in ("employee", "manager", "hr_executive", "hr_manager", "payroll_officer", "sysadmin")}
    assert {r for r, n in offers.items() if "compliance-monitoring" in n} == {"hr_executive", "hr_manager", "payroll_officer"}
    tools = {role: {t.name for s in build_for_role(role)[0] if s["name"] == "compliance-monitoring" for t in s["tools"]} for role in ("hr_executive", "payroll_officer")}
    assert "check_policy_conflicts" in tools["hr_executive"] and "check_policy_conflicts" not in tools["payroll_officer"]
    ws = {role: {t.name for s in build_for_role(role)[0] if s["name"] == "workforce-intelligence" for t in s["tools"]} for role in ("hr_executive", "payroll_officer")}
    assert {"forecast_headcount", "get_feedback_summary"} <= ws["hr_executive"] and not {"forecast_headcount", "get_feedback_summary"} & ws["payroll_officer"]


class Recording(ScriptedModel):
    calls: list = Field(default_factory=list)

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls.append(list(messages))
        yield from super()._stream(messages, stop=stop, run_manager=run_manager, **kwargs)


def tool_output(email, tool_name, args) -> str:
    """The supervisor delegates to compliance-monitoring, whose scripted model calls one tool; returns what that tool gave back to the model."""
    model = Recording(messages=iter([tool_call("task", {"description": "x", "subagent_type": "compliance-monitoring"}, "t1"), tool_call(tool_name, args, "t2"), AIMessage("done"), AIMessage("ok")]))
    with TestClient(create_app(model=model)) as client:
        tok = client.post("/api/v1/auth/dev-token", json={"email": email}).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        tid = client.post("/api/v1/threads", headers=h).json()["thread_id"]
        with client.stream("POST", f"/api/v1/threads/{tid}/messages", json={"text": "what needs attention"}, headers=h) as r:
            for _ in r.iter_lines():
                pass
    results = [m.content for call_ in model.calls for m in call_ if isinstance(m, ToolMessage) and m.name == tool_name]
    assert results, "the subagent never received a result from " + tool_name
    return str(results[-1])


def test_the_model_reads_findings_through_the_subagent_and_a_refusal_comes_back_as_text():
    """The tool result is the service's own. A refused read becomes a readable error for the model (no crash) and never leaks the other monitor's data."""
    ok = tool_output(HR_MANAGER, "list_monitor_findings", {"monitor": "probation_ending"})
    assert "probation_ending" in ok or ok.strip() in ("[]", "")
    refused = tool_output(PAYROLL, "list_monitor_findings", {"monitor": "anomaly:late_pattern"})
    assert "may not read" in refused and "EMP-" not in refused
    conflicts_out = tool_output(HR_EXEC, "check_policy_conflicts", {})
    assert "annual leave days" in conflicts_out and "late grace period" in conflicts_out
