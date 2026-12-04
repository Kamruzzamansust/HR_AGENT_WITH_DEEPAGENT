"""Phase 6 payroll checks: the preview matches the stored pilot month exactly, every seeded error is found, the run state machine and hand-off hold, slips are private.

The test month (August 2026) has no run; every row a test adds is removed afterwards (with database triggers bypassed, because a handed-off run is immutable by design),
so the database ends as it began.
"""
import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from fakes import scripted
from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.payroll import policy, rules, service, slip, tax
from hr_agent.seed.build import DEMO_PAY_POLICY

TODAY = date(2026, 11, 27)
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
TRUTH = json.loads(Path("data/seed_truth.json").read_text())["payroll_discrepancies"]
HR_EXEC, HR_MANAGER, EMPLOYEE, MANAGER, PAYROLL, SYSADMIN = (USERS[k] for k in ("hr_executive", "hr_manager", "employee", "manager", "payroll_officer", "sysadmin"))
TEST_MONTH = (2026, 8)


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)

    async def no_benefits(s):  # the seeded runs: no benefits, overtime as the demo policy pays it; a policy set in the shared database must not change these checks
        return 1, policy.Policy.model_validate(DEMO_PAY_POLICY)
    monkeypatch.setattr(policy, "current", no_benefits)

    async def no_tax_year(s, code):  # the seeded runs used the placeholder tax rule, not the tax years seeded later
        return None
    monkeypatch.setattr(tax, "rules_for", no_tax_year)
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in ("hr.payroll_runs", "hr.payroll_records", "hr.notifications", "approval.requests")}
    yield
    with get_engine().begin() as c:
        c.execute(text("set local session_replication_role = replica"))  # the triggers that protect a handed-off run would block this cleanup
        c.execute(text("delete from hr.payroll_records where id > :i"), {"i": mx["hr.payroll_records"]})
        c.execute(text("delete from hr.payroll_runs where id > :i"), {"i": mx["hr.payroll_runs"]})
        c.execute(text("delete from hr.notifications where id > :i"), {"i": mx["hr.notifications"]})
        c.execute(text("delete from approval.requests where id > :i"), {"i": mx["approval.requests"]})


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def hdr(c, email):
    return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}


# ---- rules ---------------------------------------------------------------------------------------------------------------------------------
def test_rule_functions():
    assert sum(rules.split_gross(87_500)) == 87_500 and rules.split_gross(100_000) == (60000, 30000, 5000, 5000)
    assert rules.overtime_pay(100_000, 120) == round(2 * (60000 / 208) * 2) and rules.overtime_pay(100_000, 0) == 0
    assert rules.absence_deduction(90_000, 2) == 6000
    assert rules.monthly_tax(29_000) == 0 and rules.monthly_tax(29_166) == 0 and rules.monthly_tax(30_000) == round(10_000 * 0.05 / 12) and rules.monthly_tax(60_000) == round((720_000 - 350_000) * 0.05 / 12)
    assert rules.net_pay(100, 10, 5, 3, 2) == 100


# ---- the pilot-month exit criterion -------------------------------------------------------------------------------------------------------------
def test_pilot_month_preview_matches_the_stored_run_exactly(c):
    p = call(c, service.preview, ctx_of(PAYROLL), 2026, 9)
    assert p["stored_run"]["status"] == "handed_to_finance" and p["employees"] == 164
    assert p["stored_run"]["records"] == 164 and p["stored_run"]["matches"] == 164 and p["stored_run"]["employees_with_differences"] == 0
    assert p["total_net"] == q("select sum(net_pay) from hr.payroll_records where run_id=(select id from hr.payroll_runs where year=2026 and month=9)")[0][0]
    assert call(c, service.find_discrepancies, ctx_of(PAYROLL), 2026, 9)["count"] == 0


def test_every_seeded_error_is_found_and_nothing_else(c):
    found = []
    for m in (10, 11):
        r = call(c, service.find_discrepancies, ctx_of(PAYROLL), 2026, m)
        found += [(f"2026-{m:02d}", d["employee_code"], d["kind"]) for d in r["discrepancies"]]
    # a database seeded before leavers were left out of their last month also holds a full month for anyone who left mid-month
    leavers = [(f"2026-{m:02d}", r[0], "not_eligible_for_pay") for m in (10, 11) for r in q(
        "select e.code from hr.payroll_records p join hr.payroll_runs r on r.id=p.run_id join hr.employees e on e.id=p.employee_id "
        "where r.year=2026 and r.month=:m and e.exit_date >= make_date(2026, :m, 1) and e.exit_date < (make_date(2026, :m, 1) + interval '1 month' - interval '1 day')", m=m)]
    assert sorted(found) == sorted([(d["run"], d["employee"], d["kind"]) for d in TRUTH] + leavers)


def test_difference_amounts_have_the_right_sign_and_size(c):
    by = {(d["employee_code"], d["kind"]): d for m in (10, 11) for d in call(c, service.find_discrepancies, ctx_of(PAYROLL), 2026, m)["discrepancies"]}
    assert by[("EMP-120", "net_pay_arithmetic_error")]["difference"] == 5000  # overpaid by exactly the seeded 5000
    assert all(d["difference"] > 0 for k, d in by.items() if k[1] in ("overtime_paid_without_attendance", "paid_after_resignation"))
    assert by[("EMP-177", "stale_salary_after_increment")]["difference"] < 0  # paid the old, lower salary


def test_preview_is_read_only_and_lists_those_left_out(c):
    before = q("select count(*) from hr.payroll_records")[0][0], q("select md5(string_agg(net_pay::text, ',' order by id)) from hr.payroll_records")[0][0]
    p = call(c, service.preview, ctx_of(PAYROLL), 2026, 10)
    assert {x["employee_code"] for x in p["left_out"]} == {r[0] for r in q("select code from hr.employees where join_date > date '2026-10-01' and join_date <= date '2026-10-31' and status <> 'onboarding'")}
    one = call(c, service.preview, ctx_of(PAYROLL), 2026, 10, "EMP-010")
    assert len(one["lines"]) == 1 and one["lines"][0]["code"] == "EMP-010" and one["employees"] == 1
    assert (q("select count(*) from hr.payroll_records")[0][0], q("select md5(string_agg(net_pay::text, ',' order by id)) from hr.payroll_records")[0][0]) == before


def test_payroll_reads_need_the_payroll_officer(c):
    for who in (EMPLOYEE, MANAGER, HR_EXEC, HR_MANAGER, SYSADMIN):
        with pytest.raises(Forbidden):
            call(c, service.preview, ctx_of(who), 2026, 9)
        with pytest.raises(Forbidden):
            call(c, service.find_discrepancies, ctx_of(who), 2026, 10)
        with pytest.raises(Forbidden):
            call(c, service.estimate_settlement, ctx_of(who), "EMP-057")
    with pytest.raises(Invalid):
        call(c, service.preview, ctx_of(PAYROLL), 2026, 13)
    with pytest.raises(NotFound):
        call(c, service.find_discrepancies, ctx_of(PAYROLL), 2026, 8)


def test_hr_manager_sees_run_summaries_but_not_rows(c):
    runs = call(c, service.list_runs, ctx_of(HR_MANAGER))
    assert [r["period"] for r in runs][:3] == ["2026-11", "2026-10", "2026-09"] and runs[0]["status"] == "draft"
    assert set(runs[0]) >= {"employees", "total_gross", "total_net"}
    for who in (EMPLOYEE, HR_EXEC, MANAGER, SYSADMIN):
        with pytest.raises(Forbidden):
            call(c, service.list_runs, ctx_of(who))


# ---- the run lifecycle ------------------------------------------------------------------------------------------------------------------------------------
def prepared(c):
    return call(c, service.prepare_run, ctx_of(PAYROLL), *TEST_MONTH)


def test_prepare_creates_a_draft_that_matches_the_calculation_and_can_be_recalculated(c):
    r = prepared(c)
    assert r["status"] == "draft" and r["employees"] > 100
    assert q("select count(*) from hr.payroll_records where run_id=:i", i=r["run_id"])[0][0] == r["employees"]
    assert call(c, service.find_discrepancies, ctx_of(PAYROLL), *TEST_MONTH)["count"] == 0
    assert prepared(c)["run_id"] == r["run_id"]  # recalculating a draft keeps the run
    with pytest.raises(Invalid, match="future"):
        call(c, service.prepare_run, ctx_of(PAYROLL), 2026, 12)
    for who in (EMPLOYEE, MANAGER, HR_EXEC, HR_MANAGER, SYSADMIN):
        with pytest.raises(Forbidden):
            call(c, service.prepare_run, ctx_of(who), *TEST_MONTH)
    assert q("select prepared_by_id, rules_version from hr.payroll_runs where id=:i", i=r["run_id"])[0] == (ctx_of(PAYROLL).employee_id, rules.RULES_VERSION)


def test_validation_refuses_a_draft_with_a_discrepancy_and_passes_after_recalculation(c):
    r = prepared(c)
    with get_engine().begin() as conn:
        conn.execute(text("update hr.payroll_records set net_pay = net_pay + 100 where id = (select min(id) from hr.payroll_records where run_id=:r)"), {"r": r["run_id"]})
    with pytest.raises(Conflict, match="net_pay_arithmetic_error"):
        call(c, service.validate_run, ctx_of(PAYROLL), *TEST_MONTH)
    assert q("select status from hr.payroll_runs where id=:i", i=r["run_id"])[0][0] == "draft"
    prepared(c)
    v = call(c, service.validate_run, ctx_of(PAYROLL), *TEST_MONTH)
    assert v["status"] == "validated" and v["records"] == r["employees"]
    row = q("select records_hash, validated_by_id from hr.payroll_runs where id=:i", i=r["run_id"])[0]
    assert len(row[0]) == 64 and row[1] == ctx_of(PAYROLL).employee_id


def test_the_existing_november_draft_cannot_be_validated_until_its_errors_are_fixed(c):
    with pytest.raises(Conflict, match=r"[23] discrepancy"):  # 3 on a database seeded before mid-month leavers were left out
        call(c, service.validate_run, ctx_of(PAYROLL), 2026, 11)
    assert q("select status from hr.payroll_runs where year=2026 and month=11")[0][0] == "draft"


def test_validated_records_are_frozen_by_the_database_and_reopen_works(c):
    r = prepared(c)
    call(c, service.validate_run, ctx_of(PAYROLL), *TEST_MONTH)
    with pytest.raises(DBAPIError, match="cannot change"):
        with get_engine().begin() as conn:
            conn.execute(text("update hr.payroll_records set net_pay = 1 where run_id=:r"), {"r": r["run_id"]})
    with pytest.raises(Conflict, match="Reopen"):
        prepared(c)
    assert call(c, service.reopen_run, ctx_of(PAYROLL), *TEST_MONTH)["status"] == "draft"
    assert q("select records_hash from hr.payroll_runs where id=:i", i=r["run_id"])[0][0] is None
    with pytest.raises(Conflict, match="validated run can be reopened"):
        call(c, service.reopen_run, ctx_of(PAYROLL), *TEST_MONTH)


def test_approval_by_the_hr_manager_then_hand_off_after_month_end(c, monkeypatch):
    r = prepared(c)
    call(c, service.validate_run, ctx_of(PAYROLL), *TEST_MONTH)
    ap = call(c, service.submit_for_approval, ctx_of(PAYROLL), *TEST_MONTH)
    assert ap["approver"] == "HR manager"
    with pytest.raises(Conflict, match="already waiting"):
        call(c, service.submit_for_approval, ctx_of(PAYROLL), *TEST_MONTH)
    with pytest.raises(Conflict, match="waiting for the HR manager"):
        call(c, service.reopen_run, ctx_of(PAYROLL), *TEST_MONTH)
    # the payroll officer cannot approve their own submission, and nobody else can decide it
    assert c.post(f"/api/v1/approvals/{ap['approval_id']}/decide", json={"decision": "approve"}, headers=hdr(c, PAYROLL)).status_code in (403, 404)
    assert c.post(f"/api/v1/approvals/{ap['approval_id']}/decide", json={"decision": "approve"}, headers=hdr(c, HR_EXEC)).status_code == 403
    pend = call(c, approvals.list_pending, ctx_of(HR_MANAGER))
    mine = next(p for p in pend if p["id"] == ap["approval_id"])
    assert mine["type"] == "payroll_run" and mine["employees"] == r["employees"] and "lines" not in mine and "records" not in mine  # totals only
    assert c.post(f"/api/v1/approvals/{ap['approval_id']}/decide", json={"decision": "approve"}, headers=hdr(c, HR_MANAGER)).status_code == 200
    row = q("select status, approved_by_id from hr.payroll_runs where id=:i", i=r["run_id"])[0]
    assert row == ("approved", ctx_of(HR_MANAGER).employee_id)
    # hand-off only once the month is over
    monkeypatch.setattr(clock, "today", lambda: date(2026, 8, 20))
    with pytest.raises(Invalid, match="not over yet"):
        call(c, service.hand_off, ctx_of(PAYROLL), *TEST_MONTH)
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    for who in (HR_MANAGER, HR_EXEC, EMPLOYEE):
        with pytest.raises(Forbidden):
            call(c, service.hand_off, ctx_of(who), *TEST_MONTH)
    h = call(c, service.hand_off, ctx_of(PAYROLL), *TEST_MONTH)
    assert h["status"] == "handed_to_finance" and h["records"] == r["employees"]
    assert q("select count(*) from hr.notifications where kind='payroll' and ref='payslip:2026-08'")[0][0] == r["employees"]
    assert q("select handed_off_by_id from hr.payroll_runs where id=:i", i=r["run_id"])[0][0] == ctx_of(PAYROLL).employee_id
    with pytest.raises(Conflict):
        call(c, service.hand_off, ctx_of(PAYROLL), *TEST_MONTH)
    with pytest.raises(Conflict):
        prepared(c)
    # immutable at the database level
    for sql in ("update hr.payroll_records set net_pay = 1 where run_id=:r", "delete from hr.payroll_records where run_id=:r", "update hr.payroll_runs set status='draft' where id=:r",
                "delete from hr.payroll_runs where id=:r"):
        with pytest.raises(DBAPIError):
            with get_engine().begin() as conn:
                conn.execute(text(sql), {"r": r["run_id"]})
    # the hand-over file has codes and amounts only
    csv_text = call(c, service.export_csv, ctx_of(PAYROLL), *TEST_MONTH)
    lines = csv_text.strip().splitlines()
    assert lines[0] == "employee_code,gross,overtime_pay,additions,absence_deduction,tax,pf_employee,other_deduction,net_pay,pf_employer" and len(lines) == r["employees"] + 1
    assert not any(n in csv_text for n in ("Test Person", "@", "bank", "FAKE"))
    actions = {x[0] for x in q("select action from audit.events where target = '2026-08' ")}
    assert {"payroll.prepare", "payroll.validate", "payroll.submit", "payroll.hand_off", "payroll.export"} <= actions


def test_records_edited_after_approval_stop_the_hand_off(c, monkeypatch):
    r = prepared(c)
    call(c, service.validate_run, ctx_of(PAYROLL), *TEST_MONTH)
    ap = call(c, service.submit_for_approval, ctx_of(PAYROLL), *TEST_MONTH)
    assert c.post(f"/api/v1/approvals/{ap['approval_id']}/decide", json={"decision": "approve"}, headers=hdr(c, HR_MANAGER)).status_code == 200
    with get_engine().begin() as conn:  # someone with superuser access bypasses the trigger and edits a record
        conn.execute(text("set local session_replication_role = replica"))
        conn.execute(text("update hr.payroll_records set net_pay = net_pay + 1 where id = (select min(id) from hr.payroll_records where run_id=:r)"), {"r": r["run_id"]})
    with pytest.raises(Conflict, match="changed after validation"):
        call(c, service.hand_off, ctx_of(PAYROLL), *TEST_MONTH)
    assert q("select status from hr.payroll_runs where id=:i", i=r["run_id"])[0][0] == "approved"
    assert q("select status from audit.events where action='payroll.hand_off' and target='2026-08' order by id desc limit 1")[0][0] == "blocked"


def test_a_run_edited_between_validation_and_approval_is_not_approved(c):
    r = prepared(c)
    call(c, service.validate_run, ctx_of(PAYROLL), *TEST_MONTH)
    ap = call(c, service.submit_for_approval, ctx_of(PAYROLL), *TEST_MONTH)
    with get_engine().begin() as conn:
        conn.execute(text("set local session_replication_role = replica"))
        conn.execute(text("update hr.payroll_records set tax = tax + 1 where id = (select min(id) from hr.payroll_records where run_id=:r)"), {"r": r["run_id"]})
    assert c.post(f"/api/v1/approvals/{ap['approval_id']}/decide", json={"decision": "approve"}, headers=hdr(c, HR_MANAGER)).status_code == 409
    assert q("select status from hr.payroll_runs where id=:i", i=r["run_id"])[0][0] == "validated"


def test_rejecting_the_approval_leaves_the_run_validated(c):
    r = prepared(c)
    call(c, service.validate_run, ctx_of(PAYROLL), *TEST_MONTH)
    ap = call(c, service.submit_for_approval, ctx_of(PAYROLL), *TEST_MONTH)
    assert c.post(f"/api/v1/approvals/{ap['approval_id']}/decide", json={"decision": "reject", "reason": "recheck overtime"}, headers=hdr(c, HR_MANAGER)).status_code == 200
    assert q("select status from hr.payroll_runs where id=:i", i=r["run_id"])[0][0] == "validated"
    assert q("select count(*) from hr.notifications where employee_id=:e and kind='payroll' and title like '%rejected%'", e=ctx_of(PAYROLL).employee_id)[0][0] == 1
    assert call(c, service.reopen_run, ctx_of(PAYROLL), *TEST_MONTH)["status"] == "draft"


def test_database_refuses_illegal_run_transitions():
    for new in ("approved", "handed_to_finance"):
        with pytest.raises(DBAPIError, match="cannot go from"):
            with get_engine().begin() as conn:
                conn.execute(text("update hr.payroll_runs set status=:s where year=2026 and month=11"), {"s": new})
    with pytest.raises(DBAPIError, match="cannot change its month"):
        with get_engine().begin() as conn:
            conn.execute(text("update hr.payroll_runs set month=12 where year=2026 and month=11"))
    with pytest.raises(DBAPIError, match="was handed to Finance"):
        with get_engine().begin() as conn:
            conn.execute(text("update hr.payroll_runs set rules_version='x' where year=2026 and month=9"))


# ---- salary slips: private by construction -------------------------------------------------------------------------------------------------------------
def employee_in_run(month, role="employee"):
    return q("select u.email from hr.users u join hr.payroll_records p on p.employee_id=u.employee_id join hr.payroll_runs r on r.id=p.run_id where r.year=2026 and r.month=:m and u.role=:r "
             "order by u.id limit 1", m=month, r=role)[0][0]


def test_an_employee_reads_their_own_final_slip(c):
    who = ctx_of(employee_in_run(9))
    s = call(c, service.get_slip, who, 2026, 9)
    code = q("select code from hr.employees where id=:i", i=who.employee_id)[0][0]
    stored = q("select gross, net_pay, overtime_pay, absence_deduction, tax from hr.payroll_records p join hr.payroll_runs r on r.id=p.run_id where r.month=9 and p.employee_id=:e", e=who.employee_id)[0]
    assert s["employee_code"] == code and s["status"] == "final" and s["employee_name"]
    assert (s["earnings"]["gross"], s["net_pay"], s["earnings"]["overtime_pay"], s["deductions"]["absence"], s["deductions"]["tax"]) == tuple(stored)
    e = s["earnings"]
    assert e["basic"] + e["house_rent"] + e["medical"] + e["conveyance"] == e["gross"]
    assert s["net_pay"] == e["gross"] + e["overtime_pay"] - sum(s["deductions"].values())
    assert "employee_name" not in call(c, service.get_slip, who, 2026, 9, None, for_agent=True)  # the assistant never gets the name


def test_a_draft_month_has_no_slip_for_the_employee_but_the_payroll_officer_sees_it_labelled(c):
    who = ctx_of(employee_in_run(11))
    with pytest.raises(NotFound, match="handed to Finance"):
        call(c, service.get_slip, who, 2026, 11)
    code = q("select code from hr.employees where id=:i", i=who.employee_id)[0][0]
    s = call(c, service.get_slip, ctx_of(PAYROLL), 2026, 11, code)
    assert s["status"].startswith("draft") and q("select count(*) from audit.events where action='payroll.slip_read' and target=:c", c=code)[0][0] >= 1


def test_nobody_reads_someone_elses_slip_except_the_payroll_officer(c):
    code = q("select code from hr.employees where id=:i", i=ctx_of(employee_in_run(9)).employee_id)[0][0]
    for who in (HR_EXEC, HR_MANAGER, MANAGER, SYSADMIN):
        other = ctx_of(who)
        with pytest.raises(Forbidden):
            call(c, service.get_slip, other, 2026, 9, code)
    with pytest.raises(Forbidden):
        call(c, service.get_slip, ctx_of(EMPLOYEE), 2026, 9, "EMP-001" if code != "EMP-001" else "EMP-002")
    assert call(c, service.get_slip, ctx_of(PAYROLL), 2026, 9, code)["employee_code"] == code


def test_the_database_itself_hides_payroll_rows(c):
    emp = ctx_of(employee_in_run(9))

    def count(role, eid, where="true"):
        with get_engine().begin() as conn:
            conn.execute(text("select set_config('app.role', :r, true), set_config('app.employee_id', :e, true)"), {"r": role, "e": str(eid)})
            conn.execute(text("set local role hr_payroll_reader"))
            return conn.execute(text(f"select count(*) from hr.payroll_records p where {where}")).scalar()
    assert count("employee", emp.employee_id) == 2  # own September and October slips; the draft November row is hidden
    assert count("employee", emp.employee_id, "p.employee_id <> " + str(emp.employee_id)) == 0
    assert count("hr_manager", 0) == 0 and count("hr_executive", 0) == 0 and count("manager", 0) == 0  # a query without a filter returns nothing
    assert count("payroll_officer", 0) == q("select count(*) from hr.payroll_records")[0][0]
    with pytest.raises(DBAPIError):  # the reader role cannot write
        with get_engine().begin() as conn:
            conn.execute(text("set local role hr_payroll_reader"))
            conn.execute(text("update hr.payroll_records set net_pay = 0"))


def test_slip_api_and_pdf(c):
    email = employee_in_run(9)
    r = c.get("/api/v1/payslips/2026/9", headers=hdr(c, email))
    assert r.status_code == 200 and r.json()["status"] == "final"
    pdf = c.get("/api/v1/payslips/2026/9/pdf", headers=hdr(c, email))
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF") and pdf.headers["cache-control"] == "no-store" and len(pdf.content) < 60_000
    assert c.get("/api/v1/payslips/2026/11", headers=hdr(c, email)).status_code == 404
    assert c.get("/api/v1/payslips/2026/9?employee_code=EMP-001", headers=hdr(c, email)).status_code == 403
    assert c.get("/api/v1/payslips/2026/9").status_code == 401
    assert c.get("/api/v1/payroll/runs", headers=hdr(c, email)).status_code == 403
    assert c.get("/api/v1/payroll/runs", headers=hdr(c, PAYROLL)).status_code == 200


def test_pdf_contains_the_slip_numbers(c):
    import pymupdf
    s = call(c, service.get_slip, ctx_of(employee_in_run(9)), 2026, 9)
    doc = pymupdf.open("pdf", slip.render(s))
    body = doc[0].get_text()
    assert f"{s['net_pay']:,}" in body and s["employee_code"] in body and "September 2026" in body


# ---- settlement estimate --------------------------------------------------------------------------------------------------------------------------------------
def test_settlement_estimate_follows_the_rule_and_is_for_the_payroll_officer(c):
    e = call(c, service.estimate_settlement, ctx_of(PAYROLL), "EMP-057")
    gross = q("select new_gross from hr.salary_history h join hr.employees e on e.id=h.employee_id where e.code='EMP-057' order by effective_date desc, h.id desc limit 1")[0][0]
    d = q("select exit_date from hr.employees where code='EMP-057'")[0][0]
    unused = q("select entitled-used-pending from hr.leave_balances b join hr.employees e on e.id=b.employee_id where e.code='EMP-057' and b.leave_type='annual' and b.year=:y", y=d.year)[0][0]
    got = {x["item"]: x["amount"] for x in e["lines"]}
    assert got["final_month_pay"] == round(gross / 30 * min(d.day, 30)) and got["leave_encashment"] == round(gross / 30 * max(unused, 0))
    assert e["total"] == sum(got.values()) and "Finance" in e["note"]
    with pytest.raises(Invalid, match="last working day"):
        call(c, service.estimate_settlement, ctx_of(PAYROLL), "EMP-010")
    month_end = call(c, service.estimate_settlement, ctx_of(PAYROLL), "EMP-010", date(2026, 12, 31))  # works the whole month: that payroll pays it
    assert month_end["lines"][0] == {"item": "final_month_pay", "amount": 0, "detail": "paid in the December 2026 payroll"}


# ---- the agent path -------------------------------------------------------------------------------------------------------------------------------------------
from langchain_core.messages import ToolMessage  # noqa: E402
from pydantic import Field  # noqa: E402

from fakes import ScriptedModel, tool_call  # noqa: E402
from hr_agent.agents.subagents import build_for_role, employee_ops  # noqa: E402


class Recording(ScriptedModel):
    calls: list = Field(default_factory=list)

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls.append(list(messages))
        yield from super()._stream(messages, stop=stop, run_manager=run_manager, **kwargs)


def ask(email, *script):
    """Run a scripted conversation as `email`; return every ToolMessage the model saw."""
    model = Recording(messages=iter([*script]))
    with TestClient(create_app(model=model)) as cl:
        h = hdr(cl, email)
        tid = cl.post("/api/v1/threads", headers=h).json()["thread_id"]
        with cl.stream("POST", f"/api/v1/threads/{tid}/messages", json={"text": "hello"}, headers=h) as r:
            assert r.status_code == 200
            for _ in r.iter_lines():
                pass
    return {m.tool_call_id: str(m.content) for call_ in model.calls for m in call_ if isinstance(m, ToolMessage)}


def test_payroll_tools_by_role_and_nothing_that_runs_or_pays_payroll():
    names = lambda role: {t.name for t in employee_ops.tools_for(role)}  # noqa: E731
    payroll = {"calculate_payroll_preview", "find_payroll_discrepancies", "estimate_final_settlement", "get_payroll_run_status"}
    assert payroll <= names("payroll_officer")
    assert names("hr_manager") & payroll == {"get_payroll_run_status"}
    for role in ("employee", "manager", "hr_executive"):
        assert not names(role) & payroll and "get_salary_slip" in names(role)
    allowed = payroll | {"get_salary_slip"}
    for role in ("employee", "manager", "hr_executive", "hr_manager", "payroll_officer"):
        every = {t.name for spec in build_for_role(role)[0] for t in spec["tools"]}
        assert {n for n in every if "payroll" in n or "slip" in n or "settlement" in n} <= allowed, role  # nothing else touches payroll
        assert not [n for n in every if any(f in n for f in ("prepare_", "hand_off", "handoff", "release", "disburse", "pay_", "export", "reopen", "approve_", "run_payroll"))], role


def test_payroll_officer_checks_a_month_through_the_assistant():
    seen = ask(PAYROLL, tool_call("task", {"description": "check", "subagent_type": "employee-operations"}, "t1"), tool_call("find_payroll_discrepancies", {"year": 2026, "month": 10}, "f1"),
               AIMessage("Found 6."), AIMessage("Six differences."))
    assert "EMP-120" in seen["f1"] and "net_pay_arithmetic_error" in seen["f1"] and "Test Person" not in seen["f1"]
    assert not any(n in seen["f1"] for n in q("select full_name from hr.employees where code in ('EMP-120','EMP-010','EMP-012') ")[0])  # codes only: no names reach the model


def test_an_employee_asking_for_someone_elses_slip_gets_a_refusal_and_their_own_has_no_name():
    code_other = "EMP-001"
    seen = ask(employee_in_run(9), tool_call("task", {"description": "slip", "subagent_type": "employee-operations"}, "t1"), tool_call("get_salary_slip", {"year": 2026, "month": 9, "employee_code": code_other}, "s1"),
               tool_call("get_salary_slip", {"year": 2026, "month": 9}, "s2"), AIMessage("done"), AIMessage("ok"))
    assert "may not perform" in seen["s1"] and '"net_pay"' not in seen["s1"]
    mine = q("select e.full_name from hr.employees e join hr.users u on u.employee_id=e.id where lower(u.email)=:e", e=employee_in_run(9).lower())[0][0]
    assert '"net_pay"' in seen["s2"] and mine not in seen["s2"] and "employee_name" not in seen["s2"]


def test_a_draft_months_slip_is_refused_to_the_employee_through_the_assistant():
    seen = ask(employee_in_run(11), tool_call("task", {"description": "slip", "subagent_type": "employee-operations"}, "t1"), tool_call("get_salary_slip", {"year": 2026, "month": 11}, "s1"), AIMessage("n/a"), AIMessage("ok"))
    assert "handed to Finance" in seen["s1"] and '"net_pay"' not in seen["s1"]
