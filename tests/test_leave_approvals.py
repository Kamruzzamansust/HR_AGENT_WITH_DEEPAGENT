"""Phase 2 exit checks: apply -> approve -> balance/attendance update end-to-end, and every way the approval engine must refuse.

Runs against the seeded database inside one TestClient (so the DB pool lives in the app's event loop). Each test's rows are removed
and balances restored afterwards. "Today" is pinned to the fictional company date (a Friday).
"""
import asyncio
import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted, tool_call
from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.subagents.employee_ops import tools_for as ops_tools_for
from hr_agent.core import clock
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.main import create_app
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.attendance import service as attendance
from hr_agent.modules.leave import service as leave

TODAY = date(2026, 11, 27)
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
EMPLOYEE, HR_MANAGER, HR_EXEC, SYSADMIN, OTHER_MANAGER = USERS["employee"], USERS["hr_manager"], USERS["hr_executive"], USERS["sysadmin"], USERS["manager"]


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


MANAGER = q("select u.email from hr.users u where u.employee_id=(select manager_id from hr.employees where code='EMP-010')")[0][0]


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    max_lr = q("select coalesce(max(id),0) from hr.leave_requests")[0][0]
    max_ap = q("select coalesce(max(id),0) from approval.requests")[0][0]
    max_nt = q("select coalesce(max(id),0) from hr.notifications")[0][0]
    bal = q("select id, used, pending from hr.leave_balances")
    yield
    with get_engine().begin() as c:
        c.execute(text("delete from hr.attendance_records where status='leave' and work_date > :t"), {"t": TODAY})
        c.execute(text("delete from approval.requests where id > :i"), {"i": max_ap})
        c.execute(text("delete from hr.notifications where id > :i"), {"i": max_nt})
        c.execute(text("delete from hr.leave_requests where id > :i"), {"i": max_lr})
        c.execute(text("update hr.leave_balances set used=:u, pending=:p where id=:i"), [{"i": b[0], "u": b[1], "p": b[2]} for b in bal])


@pytest.fixture
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def hdr(c, email):
    return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}


def submit(c, email=EMPLOYEE, lt="annual", start="2026-12-06", end="2026-12-10", reason="Family trip"):
    return call(c, leave.submit, ctx_of(email), lt, date.fromisoformat(start), date.fromisoformat(end), reason)


def balance(code, lt):
    return q("select entitled, used, pending from hr.leave_balances where employee_id=(select id from hr.employees where code=:c) and leave_type=:t and year=2026", c=code, t=lt)[0]


def check(c, lt, start, end=None, days=None, email=EMPLOYEE):
    return call(c, leave.check, ctx_of(email), lt, date.fromisoformat(start), date.fromisoformat(end) if end else None, days)


# ---- validation rules -----------------------------------------------------------------------
def test_weekly_off_and_public_holidays_are_not_counted(c):
    v = check(c, "annual", "2026-12-10", "2026-12-14")  # Thu, Fri, Sat, Sun, Mon
    assert v["ok"] and v["days"] == 3
    v = check(c, "annual", "2026-12-15", "2026-12-17")  # Tue, Wed (Victory Day), Thu
    assert v["days"] == 2


def test_days_to_end_date_skips_weekend_and_holiday(c):
    v = check(c, "annual", "2026-12-14", days=4)  # Mon, Tue, Thu(Wed is Victory Day), Sun
    assert v["end_date"] == "2026-12-20" and v["days"] == 4


@pytest.mark.parametrize("lt,start,end,fragment", [
    ("annual", "2026-12-01", "2026-12-02", "7 days notice"),
    ("casual", "2026-11-29", "2026-11-29", "1 working day notice"),  # request on a Friday for Sunday: no working day of notice
    ("annual", "2026-11-20", "2026-11-22", "in the past"),
    ("annual", "2026-12-11", "2026-12-12", "no leave day would be used"),  # Fri+Sat only
    ("annual", "2026-12-28", "2027-01-05", "two calendar years"),
    ("annual", "2026-12-10", "2026-12-08", "before the start"),
    ("maternity", "2026-12-06", "2026-12-10", "not available"),  # male employee
])
def test_policy_errors_block_the_request(c, lt, start, end, fragment):
    v = check(c, lt, start, end)
    assert not v["ok"] and any(fragment in e for e in v["errors"]), v


def test_sick_leave_can_start_today_and_warns_about_certificate(c):
    v = check(c, "sick", "2026-11-29", "2026-12-03")
    assert v["ok"] and any("medical certificate" in w for w in v["warnings"])
    assert not check(c, "sick", "2026-11-27", "2026-11-27")["ok"]  # today is a Friday: weekly holiday, no leave day used


def test_exceeding_balance_is_an_exception_for_the_hr_manager(c):
    v = check(c, "annual", "2026-12-06", days=19)  # 18 available
    assert v["ok"] and v["approver"] == "HR manager" and v["exception_reasons"]
    assert check(c, "annual", "2026-12-06", days=5)["approver"] == "reporting manager"


def test_team_cap_warns_when_more_than_30_percent_would_be_away(c):
    # EMP-010's team has 9 people: with 3 colleagues already away, a 4th is 44%
    team = [r[0] for r in q("select id from hr.employees where manager_id=(select manager_id from hr.employees where code='EMP-010') and code<>'EMP-010' limit 3")]
    with get_engine().begin() as conn:
        for e in team:
            conn.execute(text("insert into hr.leave_requests (employee_id, leave_type, start_date, end_date, days, reason, status, created_at) "
                              "values (:e,'casual','2026-12-07','2026-12-07',1,'x','approved',now())"), {"e": e})
    v = check(c, "annual", "2026-12-07", "2026-12-07")
    assert v["ok"] and any("30%" in w for w in v["warnings"])


# ---- apply -> approve -> balance & attendance --------------------------------------------------------
def test_apply_approve_updates_leave_request_attendance_and_keeps_balance_consistent(c):
    before = balance("EMP-010", "annual")
    r = submit(c)
    assert r["submitted"] and r["days"] == 5 and r["approver"] == "reporting manager"
    assert balance("EMP-010", "annual")[2] == before[2] + 5  # pending counts against available immediately
    ap = r["approval_id"]
    assert [x["id"] for x in c.get("/api/v1/approvals/pending", headers=hdr(c, MANAGER)).json() if x["id"] == ap] == [ap]
    res = c.post(f"/api/v1/approvals/{ap}/decide", json={"decision": "approve"}, headers=hdr(c, MANAGER))
    assert res.status_code == 200 and res.json()["status"] == "approved"
    lr = q("select status, approver_id from hr.leave_requests where id=:i", i=r["leave_request_id"])[0]
    assert lr[0] == "approved" and lr[1] == ctx_of(MANAGER).employee_id
    days = q("select work_date from hr.attendance_records where employee_id=(select id from hr.employees where code='EMP-010') and status='leave' and work_date > :t order by 1", t=TODAY)
    assert [d[0].isoformat() for d in days] == ["2026-12-06", "2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10"]
    after = balance("EMP-010", "annual")
    assert after[0] - after[1] - after[2] == before[0] - before[1] - before[2] - 5  # available fell by exactly 5, once
    assert q("select count(*) from audit.events where action='approval.approve' and target=:t and status='ok'", t=f"approval:{ap}")[0][0] == 1


def test_reject_releases_the_balance_and_writes_no_attendance(c):
    before = balance("EMP-010", "casual")
    r = submit(c, lt="casual", start="2026-12-01", end="2026-12-02")
    assert balance("EMP-010", "casual")[2] == before[2] + 2
    res = c.post(f"/api/v1/approvals/{r['approval_id']}/decide", json={"decision": "reject", "reason": "Release freeze"}, headers=hdr(c, MANAGER))
    assert res.json()["status"] == "rejected"
    assert balance("EMP-010", "casual") == before
    assert q("select status from hr.leave_requests where id=:i", i=r["leave_request_id"])[0][0] == "rejected"
    assert q("select count(*) from hr.attendance_records where status='leave' and work_date > :t", t=TODAY)[0][0] == 0


def test_seeded_requests_pass_the_integrity_check(c):
    rows = q("select payload, payload_hash from approval.requests where id <= 16")
    assert len(rows) == 16 and all(approvals.payload_hash(p) == h for p, h in rows)


def test_invalid_request_is_refused_by_submit_even_if_validation_was_skipped(c):
    n = q("select count(*) from hr.leave_requests")[0][0]
    r = submit(c, start="2026-12-01", end="2026-12-02")  # annual with 4 days notice
    assert r["submitted"] is False and r["errors"]
    assert q("select count(*) from hr.leave_requests")[0][0] == n


def test_exception_request_goes_to_hr_manager_only(c):
    r = submit(c, start="2026-12-06", end="2026-12-31")  # 19 days vs 18 available
    assert r["submitted"] and r["approver"] == "HR manager"
    ap = r["approval_id"]
    assert c.get(f"/api/v1/approvals/{ap}", headers=hdr(c, MANAGER)).status_code == 404  # reporting manager cannot even see it
    assert c.post(f"/api/v1/approvals/{ap}/decide", json={"decision": "approve"}, headers=hdr(c, MANAGER)).status_code == 404
    assert c.post(f"/api/v1/approvals/{ap}/decide", json={"decision": "approve"}, headers=hdr(c, HR_MANAGER)).json()["status"] == "approved"


# ---- the approval engine must refuse ----------------------------------------------------------------
def test_only_the_named_approver_can_decide(c):
    ap = submit(c)["approval_id"]
    for email in (OTHER_MANAGER, HR_MANAGER):  # another manager, and the HR manager: neither is the reporting manager
        assert c.post(f"/api/v1/approvals/{ap}/decide", json={"decision": "approve"}, headers=hdr(c, email)).status_code == 404
    assert c.post(f"/api/v1/approvals/{ap}/decide", json={"decision": "approve"}, headers=hdr(c, EMPLOYEE)).status_code == 403  # role cannot decide
    assert q("select status from approval.requests where id=:i", i=ap)[0][0] == "pending"


def test_requester_cannot_decide_own_request(c):
    mgr = ctx_of(MANAGER)
    payload = {"leave_request_id": 0, "employee_code": "x", "leave_type": "annual", "start": "2026-12-06", "end": "2026-12-06", "days": 1}

    async def make():
        from hr_agent.core import db
        async with db.session() as s, s.begin():
            return (await approvals.create(s, type_="leave_request", payload=payload, requested_by_id=mgr.employee_id, required_role="manager", approver_id=mgr.employee_id)).id
    ap = call(c, make)
    res = c.post(f"/api/v1/approvals/{ap}/decide", json={"decision": "approve"}, headers=hdr(c, MANAGER))
    assert res.status_code == 403 and "own request" in res.json()["detail"]


def test_tampered_payload_is_not_executed(c):
    r = submit(c)
    with get_engine().begin() as conn:  # someone edits the approved payload after submission: 5 days becomes 1
        conn.execute(text("update approval.requests set payload = jsonb_set(payload::jsonb, '{days}', '1')::json where id=:i"), {"i": r["approval_id"]})
    res = c.post(f"/api/v1/approvals/{r['approval_id']}/decide", json={"decision": "approve"}, headers=hdr(c, MANAGER))
    assert res.status_code == 409 and "integrity" in res.json()["detail"]
    assert q("select status from approval.requests where id=:i", i=r["approval_id"])[0][0] == "pending"
    assert q("select status from hr.leave_requests where id=:i", i=r["leave_request_id"])[0][0] == "pending"
    assert q("select count(*) from hr.attendance_records where status='leave' and work_date > :t", t=TODAY)[0][0] == 0
    assert q("select count(*) from audit.events where target=:t and status='blocked'", t=f"approval:{r['approval_id']}")[0][0] == 1


def test_leave_row_edited_after_submission_cannot_be_approved(c):
    r = submit(c)
    with get_engine().begin() as conn:
        conn.execute(text("update hr.leave_requests set end_date='2026-12-24' where id=:i"), {"i": r["leave_request_id"]})
    res = c.post(f"/api/v1/approvals/{r['approval_id']}/decide", json={"decision": "approve"}, headers=hdr(c, MANAGER))
    assert res.status_code == 409
    assert q("select status from approval.requests where id=:i", i=r["approval_id"])[0][0] == "pending"  # decision rolled back with its effect
    assert q("select count(*) from hr.attendance_records where status='leave' and work_date > :t", t=TODAY)[0][0] == 0


def test_a_request_can_be_decided_only_once_even_concurrently(c):
    ap = submit(c)["approval_id"]
    mgr = ctx_of(MANAGER)

    async def race():
        return await asyncio.gather(*[approvals.decide(mgr, ap, "approve") for _ in range(4)], return_exceptions=True)
    out = call(c, race)
    assert sum(1 for o in out if o == "approved") == 1 and all(isinstance(o, approvals.Conflict) for o in out if o != "approved")
    assert q("select count(*) from hr.attendance_records where status='leave' and work_date > :t", t=TODAY)[0][0] == 5
    assert c.post(f"/api/v1/approvals/{ap}/decide", json={"decision": "reject"}, headers=hdr(c, MANAGER)).status_code == 409  # cannot flip later


def test_expired_request_cannot_be_approved_and_releases_the_balance(c):
    before = balance("EMP-010", "annual")
    r = submit(c)
    with get_engine().begin() as conn:
        conn.execute(text("update approval.requests set expires_at = now() - interval '1 day' where id=:i"), {"i": r["approval_id"]})
    assert c.post(f"/api/v1/approvals/{r['approval_id']}/decide", json={"decision": "approve"}, headers=hdr(c, MANAGER)).status_code == 410
    assert q("select status from approval.requests where id=:i", i=r["approval_id"])[0][0] == "expired"
    assert q("select status from hr.leave_requests where id=:i", i=r["leave_request_id"])[0][0] == "cancelled"
    assert balance("EMP-010", "annual") == before


def test_expire_overdue_job_closes_stale_requests(c):
    before = balance("EMP-010", "casual")
    r = submit(c, lt="casual", start="2026-12-01", end="2026-12-01")
    with get_engine().begin() as conn:
        conn.execute(text("update approval.requests set expires_at = now() - interval '1 minute' where id=:i"), {"i": r["approval_id"]})
    assert call(c, approvals.expire_overdue) >= 1
    assert balance("EMP-010", "casual") == before


# ---- cancel, overlap, concurrency, privacy ------------------------------------------------------------
def test_employee_can_cancel_a_pending_request_but_not_someone_elses_or_an_approved_one(c):
    before = balance("EMP-010", "annual")
    r = submit(c)
    other = ctx_of(OTHER_MANAGER)
    assert call(c, leave.cancel, other, r["leave_request_id"])["cancelled"] is False
    assert call(c, leave.cancel, ctx_of(EMPLOYEE), r["leave_request_id"])["cancelled"] is True
    assert balance("EMP-010", "annual") == before and q("select status from approval.requests where id=:i", i=r["approval_id"])[0][0] == "cancelled"
    assert c.post(f"/api/v1/approvals/{r['approval_id']}/decide", json={"decision": "approve"}, headers=hdr(c, MANAGER)).status_code == 409
    r2 = submit(c)
    c.post(f"/api/v1/approvals/{r2['approval_id']}/decide", json={"decision": "approve"}, headers=hdr(c, MANAGER))
    assert call(c, leave.cancel, ctx_of(EMPLOYEE), r2["leave_request_id"])["cancelled"] is False


def test_overlapping_requests_are_refused_even_when_submitted_at_the_same_moment(c):
    async def race():
        ctx = ctx_of(EMPLOYEE)
        return await asyncio.gather(*[leave.submit(ctx, "annual", date(2026, 12, 6), date(2026, 12, 10), "x") for _ in range(3)])
    out = call(c, race)
    assert sum(1 for o in out if o["submitted"]) == 1
    assert balance("EMP-010", "annual")[2] == 5  # counted once


def test_sick_leave_reason_is_never_stored_or_shown_to_the_approver(c):
    r = submit(c, lt="sick", start="2026-11-29", end="2026-11-29", reason="Chemotherapy appointment")
    assert r["submitted"]
    assert q("select reason from hr.leave_requests where id=:i", i=r["leave_request_id"])[0][0] == "Sick leave"
    view = c.get(f"/api/v1/approvals/{r['approval_id']}", headers=hdr(c, MANAGER)).json()
    assert view["reason"] is None and "Chemotherapy" not in json.dumps(view)


def test_approver_view_has_what_is_needed_to_decide(c):
    r = submit(c)
    v = c.get(f"/api/v1/approvals/{r['approval_id']}", headers=hdr(c, MANAGER)).json()
    assert v["employee_code"] == "EMP-010" and v["days"] == 5 and v["reason"] == "Family trip" and "balance_available_after_this_request" in v


# ---- permissions ----------------------------------------------------------------------------------
def test_who_may_list_and_decide(c):
    assert c.get("/api/v1/approvals/pending", headers=hdr(c, EMPLOYEE)).status_code == 403
    assert c.get("/api/v1/approvals/pending", headers=hdr(c, SYSADMIN)).status_code == 403  # no automatic HR data access
    assert c.get("/api/v1/approvals/pending", headers=hdr(c, MANAGER)).status_code == 200
    assert c.get("/api/v1/approvals/pending").status_code in (401, 403)


def test_manager_sees_only_requests_naming_them(c):
    seeded = {r[0] for r in q("select id from approval.requests where id<=16 and approver_id=:m", m=ctx_of(MANAGER).employee_id)}
    seen = {x["id"] for x in c.get("/api/v1/approvals/pending", headers=hdr(c, MANAGER)).json()}
    assert seen == seeded
    hr_seen = {x["id"] for x in c.get("/api/v1/approvals/pending", headers=hdr(c, HR_MANAGER)).json()}
    assert 16 in hr_seen and not (hr_seen & seeded)  # the seeded over-balance exception, none of the manager-routed ones


def test_agent_offers_approval_listing_only_to_roles_that_can_use_it():
    names = lambda role: {t.name for t in ops_tools_for(role)}  # noqa: E731
    assert "list_pending_approvals" not in names("employee") and "list_pending_approvals" in names("manager") and "list_pending_approvals" in names("hr_manager")
    assert not any("approve" in n or "decide" in n for n in names("hr_manager"))  # the assistant has no tool that decides


# ---- attendance --------------------------------------------------------------------------------------
@pytest.fixture
def att_restore():
    snap = q("select employee_id, work_date, check_in, check_out, status, worked_minutes, overtime_minutes from hr.attendance_records "
             "where employee_id=(select id from hr.employees where code='EMP-010') and work_date between '2026-11-15' and '2026-11-26'")
    yield
    with get_engine().begin() as conn:
        conn.execute(text("delete from hr.attendance_records where employee_id=(select id from hr.employees where code='EMP-010') and work_date between '2026-11-15' and '2026-11-26'"))
        for r in snap:
            conn.execute(text("insert into hr.attendance_records (employee_id, work_date, check_in, check_out, status, worked_minutes, overtime_minutes) "
                              "values (:a,:b,:c,:d,:e,:f,:g)"), dict(zip("abcdefg", r)))


CSV = "employee_code,date,check_in,check_out\n"


def imp(c, body, email=HR_EXEC):
    return c.post("/api/v1/attendance/import", content=body.encode(), headers={**hdr(c, email), "Content-Type": "text/csv"})


def test_attendance_import_applies_late_and_overtime_rules_and_is_idempotent(c, att_restore):
    body = CSV + "EMP-010,2026-11-16,09:10,18:00\nEMP-010,2026-11-17,09:11,18:00\nEMP-010,2026-11-18,09:00,19:40\nEMP-010,2026-11-19,08:55,\n"
    first = imp(c, body)
    assert first.status_code == 200, first.text
    rows = {r[0].isoformat(): r[1:] for r in q("select work_date, status, worked_minutes, overtime_minutes from hr.attendance_records "
                                                "where employee_id=(select id from hr.employees where code='EMP-010') and work_date between '2026-11-16' and '2026-11-19'")}
    assert rows["2026-11-16"][0] == "present"  # exactly 10 minutes is within grace
    assert rows["2026-11-17"][0] == "late"
    assert rows["2026-11-18"][1:] == (580, 100)  # 640 minutes minus 60 lunch; 100 beyond 480
    assert rows["2026-11-19"][0] == "missing_checkout"
    again = imp(c, body).json()
    assert again["created"] == 0 and again["updated"] == 4
    assert q("select count(*) from hr.attendance_records where employee_id=(select id from hr.employees where code='EMP-010') and work_date between '2026-11-16' and '2026-11-19'")[0][0] == 4


@pytest.mark.parametrize("row,fragment", [
    ("EMP-999,2026-11-16,09:00,18:00", "unknown employee_code"),
    ("EMP-010,2026-12-30,09:00,18:00", "future"),
    ("EMP-010,2026-11-17,18:00,09:00", "not after check_in"),
    ("EMP-010,16/11/2026,09:00,18:00", "Invalid isoformat"),
])
def test_bad_rows_reject_the_whole_file_and_write_nothing(c, att_restore, row, fragment):
    n = q("select count(*) from hr.attendance_records")[0][0]
    res = imp(c, CSV + "EMP-010,2026-11-16,09:00,18:00\n" + row + "\n")
    assert res.status_code == 422 and any(fragment in e for e in res.json()["detail"]["errors"])
    assert q("select count(*) from hr.attendance_records")[0][0] == n


def test_import_refuses_days_on_approved_leave_and_duplicate_rows(c, att_restore):
    with get_engine().begin() as conn:
        conn.execute(text("delete from hr.attendance_records where employee_id=(select id from hr.employees where code='EMP-010') and work_date='2026-11-22'"))
        conn.execute(text("insert into hr.attendance_records (employee_id, work_date, status, worked_minutes, overtime_minutes) "
                          "values ((select id from hr.employees where code='EMP-010'), '2026-11-22', 'leave', 0, 0)"))
    errs = imp(c, CSV + "EMP-010,2026-11-22,09:00,18:00\nEMP-010,2026-11-16,09:00,18:00\nEMP-010,2026-11-16,09:00,18:00\n").json()["detail"]["errors"]
    assert any("approved leave" in e for e in errs) and any("duplicate" in e for e in errs)


def test_only_hr_roles_may_import_and_bad_files_are_rejected(c):
    assert imp(c, CSV, EMPLOYEE).status_code == 403 and imp(c, CSV, MANAGER).status_code == 403 and imp(c, CSV, SYSADMIN).status_code == 403
    assert imp(c, "a,b\n1,2\n").status_code == 422  # wrong header
    assert imp(c, CSV).status_code == 422  # no rows


def test_my_attendance_summary_reports_own_month(c):
    s = call(c, attendance.summary, ctx_of(EMPLOYEE), "2026-10")
    assert s["month"] == "2026-10" and s["days_recorded"] > 15 and sum(s["by_status"].values()) == s["days_recorded"]


# ---- the agent path: chat -> confirm card -> submission -----------------------------------------------------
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


def delegate_ops():
    return tool_call("task", {"description": "apply for leave", "subagent_type": "employee-operations"}, "t1")


def pending_for_masud():
    return q("select count(*) from hr.leave_requests where employee_id=(select id from hr.employees where code='EMP-010') and status='pending'")[0][0]


def test_leave_is_only_submitted_after_the_user_confirms():
    model = scripted(delegate_ops(), tool_call("validate_leave_request", {"leave_type": "annual", "start_date": "2026-12-06", "days": 5}, "v1"),
                     tool_call("submit_leave_request", {"leave_type": "annual", "start_date": "2026-12-06", "end_date": "2026-12-10", "reason": "Trip"}, "s1"),
                     AIMessage("Submitted."), AIMessage("Your request is pending your manager's approval."))
    with TestClient(create_app(model=model)) as c:
        h = hdr(c, EMPLOYEE)
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        ev = stream(c, f"/api/v1/threads/{tid}/messages", h, {"text": "5 days annual leave from Dec 6"})
        assert "confirm_required" in [e[0] for e in ev] and ev[-1][0] != "error"
        assert pending_for_masud() == 0  # paused before anything is written
        ev2 = stream(c, f"/api/v1/threads/{tid}/resume", h, {"decisions": [{"type": "approve"}]})
        assert ev2[-1][0] == "done"
        assert pending_for_masud() == 1
        # the assistant has no way to approve: the request waits for the manager
        assert q("select status from approval.requests order by id desc limit 1")[0][0] == "pending"


def test_declined_confirmation_submits_nothing():
    model = scripted(delegate_ops(), tool_call("submit_leave_request", {"leave_type": "casual", "start_date": "2026-12-01", "end_date": "2026-12-01", "reason": "x"}, "s1"),
                     AIMessage("Okay, not submitted."), AIMessage("I did not submit the request."))
    with TestClient(create_app(model=model)) as c:
        h = hdr(c, EMPLOYEE)
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        stream(c, f"/api/v1/threads/{tid}/messages", h, {"text": "casual leave Dec 1"})
        stream(c, f"/api/v1/threads/{tid}/resume", h, {"decisions": [{"type": "reject", "message": "No"}]})
    assert pending_for_masud() == 0


def test_confirmed_but_invalid_request_is_still_refused_by_the_service():
    model = scripted(delegate_ops(), tool_call("submit_leave_request", {"leave_type": "annual", "start_date": "2026-12-01", "end_date": "2026-12-02", "reason": "x"}, "s1"),
                     AIMessage("It was not accepted."), AIMessage("The request was refused: not enough notice."))
    with TestClient(create_app(model=model)) as c:
        h = hdr(c, EMPLOYEE)
        tid = c.post("/api/v1/threads", headers=h).json()["thread_id"]
        stream(c, f"/api/v1/threads/{tid}/messages", h, {"text": "annual leave tomorrow"})
        stream(c, f"/api/v1/threads/{tid}/resume", h, {"decisions": [{"type": "approve"}]})
    assert pending_for_masud() == 0
