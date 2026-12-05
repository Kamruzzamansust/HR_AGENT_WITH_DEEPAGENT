"""Stage S3: benefit plans (health, life, allowance), the enrolment window and life events, payroll lines, journal, gratuity provision.
All amounts and names are made up."""
import csv
import io
import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db
from hr_agent.core.db import get_admin_engine as get_engine
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.benefits import plans
from hr_agent.modules.benefits import service as benefits
from hr_agent.modules.payroll import policy, rules, settlement, statutory, tax
from hr_agent.modules.payroll import service as payroll

TODAY = date(2026, 11, 27)  # the November run is a draft: cover starts in November
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
EMPLOYEE, HR_MANAGER, HR_EXEC, PAYROLL = USERS["employee"], USERS["hr_manager"], USERS["hr_executive"], USERS["payroll_officer"]
TABLES = ("hr.gratuity_postings", "hr.benefit_plans", "hr.benefit_windows", "hr.benefit_enrolments", "hr.dependants", "hr.pay_policies", "hr.notifications", "approval.requests")


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def x(sql, **p):
    with get_engine().begin() as conn:
        conn.execute(text("set local session_replication_role = replica"))
        conn.execute(text(sql), p)


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in TABLES}
    yield
    with get_engine().begin() as c:
        c.execute(text("set local session_replication_role = replica"))
        for t in TABLES:
            c.execute(text(f"delete from {t} where id > :i"), {"i": mx[t]})


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def hdr(c, email):
    return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}


def run_line(c):
    async def go():
        async with db.session() as s:
            calc, _ = await payroll.calculate(s, 2026, 11)
        return calc[ctx_of(EMPLOYEE).employee_id]
    return c.portal.call(go)


def three_plans(c):
    hr = ctx_of(HR_MANAGER)
    return (call(c, plans.add_plan, hr, "Test Health", "health", 500, 0, "Group health cover"),
            call(c, plans.add_plan, hr, "Test Life", "life", 200, 0, "Group life cover"),
            call(c, plans.add_plan, hr, "Test Phone", "allowance", 0, 1500, "Phone allowance"))


def test_plans_are_the_hr_managers_and_enrolment_in_the_window_changes_pay_from_the_next_open_month(c):
    me = ctx_of(EMPLOYEE)
    with pytest.raises(Forbidden):
        call(c, plans.add_plan, me, "Mine", "health", 0, 0, "")
    with pytest.raises(Invalid, match="no allowance"):
        call(c, plans.add_plan, ctx_of(HR_MANAGER), "Odd", "health", 100, 100, "")
    health, life, phone = three_plans(c)
    with pytest.raises(Invalid, match="life event"):
        call(c, plans.enrol, me, health["id"], [], [], None)  # no window, not a new joiner
    r = c.post("/api/v1/benefits/windows", json={"opens_on": "2026-11-20", "closes_on": "2026-12-10"}, headers=hdr(c, HR_MANAGER))
    assert r.status_code == 201, r.text
    with pytest.raises(Conflict):
        call(c, plans.open_window, ctx_of(HR_MANAGER), date(2026, 12, 1), date(2026, 12, 20))
    dep = call(c, benefits.add_dependant, me, "Test Spouse", "spouse", date(1991, 2, 2))["id"]
    with pytest.raises(Invalid, match="verified"):
        call(c, plans.enrol, me, health["id"], [dep], [], None)
    call(c, benefits.verify_dependant, ctx_of(HR_EXEC), dep, True)
    before = run_line(c)
    got = c.post("/api/v1/benefits/enrolments", json={"plan_id": health["id"], "dependant_ids": [dep]}, headers=hdr(c, EMPLOYEE))
    assert got.status_code == 201 and got.json()["status"] == "active" and got.json()["approval_id"] is None  # inside the window: no approval
    with pytest.raises(Invalid, match="add up to 100"):
        call(c, plans.enrol, me, life["id"], [], [{"name": "Test Nominee", "relation": "spouse", "share": 90}], None)
    call(c, plans.enrol, me, life["id"], [], [{"name": "Test Nominee", "relation": "spouse", "share": 60}, {"name": "Test Child", "relation": "child", "share": 40}], None)
    call(c, plans.enrol, me, phone["id"], [], [], None)
    mine = c.get("/api/v1/benefits/plans/me", headers=hdr(c, EMPLOYEE)).json()
    assert mine["window"]["closes_on"] == "2026-12-10" and {e["plan"]: e["starts"] for e in mine["enrolments"]} == {"Test Health": "2026-11", "Test Life": "2026-11", "Test Phone": "2026-11"}
    after = run_line(c)
    assert after["other_deduction"] == before["other_deduction"] + 500 * 2 + 200  # health: employee and spouse; life: employee
    assert after["additions"] == before["additions"] + 1500 and after["tax"] >= before["tax"]  # the allowance is taxable pay
    # a mid-month leaver is in no run: the settlement pays the allowance for the days worked and takes the month's premium share
    code = q("select code from hr.employees where id=:i", i=me.employee_id)[0][0]
    est = call(c, settlement.estimate, ctx_of(PAYROLL), code, None, date(2026, 11, 15))["lines"]
    assert [x["amount"] for x in est if x["item"] == "benefit_allowance"] == [750]
    assert sum(x["amount"] for x in est if x["item"] == "benefit_premium") == -(500 * 2 + 200)
    with pytest.raises(Conflict, match="health cover"):  # a covered dependant leaves the cover first, so the premium follows the people covered
        call(c, benefits.remove_dependant, me, dep)
    # changing cover in the window replaces the old enrolment from the same month: nothing is charged twice
    call(c, plans.enrol, me, health["id"], [], [], None)
    assert run_line(c)["other_deduction"] == before["other_deduction"] + 500 + 200
    # HR sees who is covered, not the nominees
    listed = c.get("/api/v1/benefits/enrolments", headers=hdr(c, HR_EXEC)).json()
    assert any(e["plan"] == "Test Life" for e in listed) and all(e.get("nominees") is None for e in listed)
    call(c, plans.enrol, ctx_of(HR_MANAGER), phone["id"], [], [], None)  # HR executives do not see the HR managers' own cover
    boss = q("select code from hr.employees where id=:i", i=ctx_of(HR_MANAGER).employee_id)[0][0]
    assert boss not in {e["employee_code"] for e in c.get("/api/v1/benefits/enrolments", headers=hdr(c, HR_EXEC)).json()}
    assert boss in {e["employee_code"] for e in c.get("/api/v1/benefits/enrolments", headers=hdr(c, HR_MANAGER)).json()}
    # leaving in the window: a marker row that ends cover, shown as a leave that costs nothing
    call(c, plans.leave_plan, me, phone["id"], None)
    left = next(e for e in call(c, plans.mine, me)["enrolments"] if e["action"] == "leave")
    assert (left["status"], left["monthly_allowance"], left["monthly_deduction"]) == ("ended", 0, 0)
    assert run_line(c)["additions"] == before["additions"]


def test_outside_the_window_a_life_event_needs_the_hr_manager_and_the_assistant_never_sees_it(c, monkeypatch):
    me = ctx_of(EMPLOYEE)
    health, _, _ = three_plans(c)
    sent = call(c, plans.enrol, me, health["id"], [], [], "Got married on 2026-11-20")
    assert sent["status"] == "pending" and sent["approver"] == "HR manager"
    with pytest.raises(Conflict, match="waiting"):
        call(c, plans.enrol, me, health["id"], [], [], "Again")
    agent = next(a for a in call(c, approvals.list_pending, ctx_of(HR_MANAGER), for_agent=True) if a["id"] == sent["approval_id"])
    assert "enrolment_details" not in agent
    assert call(c, approvals.decide, ctx_of(HR_MANAGER), sent["approval_id"], "approve") == "approved"
    assert q("select status, start_year, start_month from hr.benefit_enrolments where id=:i", i=sent["enrolment_id"])[0] == ("active", 2026, 11)
    with pytest.raises(Invalid, match="life event"):
        call(c, plans.leave_plan, me, health["id"], None)
    left = call(c, plans.leave_plan, me, health["id"], "Spouse's employer covers us")
    assert call(c, approvals.decide, ctx_of(HR_MANAGER), left["approval_id"], "approve") == "approved"
    assert q("select status from hr.benefit_enrolments where id=:i", i=sent["enrolment_id"])[0][0] == "ended"
    assert q("select body from hr.notifications where employee_id=:e order by id desc limit 1", e=me.employee_id)[0][0] == "Your cover will not start."  # it began this open month
    # closing a plan ends everyone's cover and cancels pending changes
    again = call(c, plans.enrol, me, health["id"], [], [], "Child born")
    assert call(c, plans.close_plan, ctx_of(HR_MANAGER), health["id"])["active"] is False
    assert q("select status from approval.requests where id=:i", i=again["approval_id"])[0][0] == "cancelled"


def test_the_journal_owes_the_premium_share_to_the_insurer_and_posts_the_gratuity_provision(c):
    me = ctx_of(EMPLOYEE).employee_id
    health, _, _ = three_plans(c)
    rec = q("select p.id, p.other_deduction, p.net_pay from hr.payroll_records p join hr.payroll_runs u on u.id=p.run_id where u.year=2026 and u.month=9 and p.employee_id=:e", e=me)[0]
    try:  # September (handed to Finance) deducted a 500 premium share
        x("update hr.payroll_records set other_deduction=other_deduction+500, net_pay=net_pay-500 where id=:i", i=rec[0])
        x("insert into hr.benefit_enrolments (employee_id, plan_id, dependant_ids, nominees, action, reason, status, start_year, start_month, created_at) "
          "values (:e,:p,'[]','[]','join','window','active',2026,9,now())", e=me, p=health["id"])
        _, body = call(c, statutory.journal, ctx_of(PAYROLL), 2026, 9)
        rows = list(csv.reader(io.StringIO(body)))[1:]
        assert [r[3:5] for r in rows if "premiums" in r[2]] == [["0", "500"]]
        assert sum(int(r[3]) for r in rows) == sum(int(r[4]) for r in rows)
        g_now, g_before = (q("select liability, previous from hr.gratuity_postings where year=2026 and month=9") or [(0, 0)])[0]  # none: an old month
        assert sum(int(r[4]) - int(r[3]) for r in rows if "Gratuity provision (liability)" == r[2]) == g_now - g_before  # zero lines are left out
        _, again = call(c, statutory.journal, ctx_of(PAYROLL), 2026, 9)
        assert again == body  # re-exporting gives the same journal
        code = q("select code from hr.employees where id=:i", i=me)[0][0]  # September's run already took the premium: a settlement does not again
        assert not [x for x in call(c, settlement.estimate, ctx_of(PAYROLL), code, None, date(2026, 9, 15))["lines"] if x["item"].startswith("benefit")]
    finally:
        x("update hr.payroll_records set other_deduction=:o, net_pay=:n where id=:i", o=rec[1], n=rec[2], i=rec[0])


def test_gratuity_provision_is_what_everyone_would_be_owed_at_the_month_end(c):
    call(c, policy.save, ctx_of(HR_MANAGER), policy.Policy.model_validate(
        {"gratuity": {"enabled": True, "base": "basic", "tiers": [{"from_years": 0, "months_per_year": 1}], "min_service_years": 1}}))
    assert c.get("/api/v1/payroll/gratuity-provision", params={"year": 2026, "month": 12}, headers=hdr(c, EMPLOYEE)).status_code == 403
    r = c.get("/api/v1/payroll/gratuity-provision", params={"year": 2026, "month": 12}, headers=hdr(c, PAYROLL))
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    p = r.json()
    assert p["liability"] > 0 and p["movement"] == p["liability"] - p["previous"]
    one = next(x for x in p["people"] if x["years"] >= 1)
    assert one["amount"] == rules.gratuity(one["base"], one["years"], policy.Policy().gratuity.tiers)
    assert all(x["amount"] == 0 for x in p["people"] if x["years"] < 1)  # under the minimum service: nothing yet


def _gratuity_rows(c, y, m):
    _, body = call(c, statutory.journal, ctx_of(PAYROLL), y, m)
    return {r[2]: (int(r[3]), int(r[4])) for r in list(csv.reader(io.StringIO(body)))[1:] if "Gratuity" in r[2]}


def test_the_journal_books_the_opening_gratuity_liability_then_only_moves_from_what_it_posted(c):
    call(c, policy.save, ctx_of(HR_MANAGER), policy.Policy.model_validate(
        {"gratuity": {"enabled": True, "base": "basic", "tiers": [{"from_years": 0, "months_per_year": 1}], "min_service_years": 1}}))
    kept = q("select id, year, month, liability, previous, created_at from hr.gratuity_postings")  # real postings: put back afterwards
    try:
        _posting_cases(c)
    finally:
        x("delete from hr.gratuity_postings")
        for r in kept:
            x("insert into hr.gratuity_postings (id, year, month, liability, previous, created_at) values (:i,:y,:m,:l,:p,:t)",
              i=r[0], y=r[1], m=r[2], l=r[3], p=r[4], t=r[5])


def _posting_cases(c):
    x("delete from hr.gratuity_postings")  # start from none
    # October is handed off too: September is an old journal (booked before gratuity lines), so it does not start the chain
    assert _gratuity_rows(c, 2026, 9) == {} and q("select count(*) from hr.gratuity_postings")[0][0] == 0
    x("update hr.payroll_runs set status='approved' where year=2026 and month=10")  # now September is the newest handed-off month
    try:
        sep = _gratuity_rows(c, 2026, 9)
    finally:
        x("update hr.payroll_runs set status='handed_to_finance' where year=2026 and month=10")
    total, prev = q("select liability, previous from hr.gratuity_postings where year=2026 and month=9")[0]
    assert prev == 0 and total > 0 and sep["Gratuity provision (liability)"] == (0, total)  # the first posting books the opening balance
    # whatever was posted before is the starting point, not a recalculation of the month before
    x("delete from hr.gratuity_postings")
    x("insert into hr.gratuity_postings (year, month, liability, previous, created_at) values (2026, 8, :l, 0, now())", l=total + 1000)
    assert _gratuity_rows(c, 2026, 9)["Gratuity provision (liability)"] == (1000, 0)  # a fall of 1000 against the posted figure
    # a month exported after a later one moves nothing: the later posting already took the balance there
    x("delete from hr.gratuity_postings")
    x("insert into hr.gratuity_postings (year, month, liability, previous, created_at) values (2026, 12, 777, 0, now())")
    assert _gratuity_rows(c, 2026, 9) == {}  # zero lines are left out of the journal


def test_a_mid_month_joiner_is_paid_by_hand_and_the_run_lists_their_benefit_lines(c):
    me = ctx_of(EMPLOYEE).employee_id
    _, _, phone = three_plans(c)
    join = q("select join_date from hr.employees where id=:i", i=me)[0][0]
    x("insert into hr.benefit_enrolments (employee_id, plan_id, dependant_ids, nominees, action, reason, status, start_year, start_month, created_at) "
      "values (:e,:p,'[]','[]','join','joiner','active',2026,11,now())", e=me, p=phone["id"])
    try:
        x("update hr.employees set join_date='2026-11-10' where id=:i", i=me)

        async def go():
            async with db.session() as s:
                return (await payroll.calculate(s, 2026, 11))[1]
        code = q("select code from hr.employees where id=:i", i=me)[0][0]
        entry = next(x for x in c.portal.call(go) if x["employee_code"] == code)
        assert entry["benefit_lines"] == [{"kind": "benefit_allowance", "amount": 1050}]  # 21 days of 1500, pro-rated like a settlement
    finally:
        x("update hr.employees set join_date=:d where id=:i", d=join, i=me)


def test_windows_can_be_scheduled_seen_and_closed_and_a_leave_after_a_close_is_refused(c):
    hr, me = ctx_of(HR_MANAGER), ctx_of(EMPLOYEE)
    later = call(c, plans.open_window, hr, date(2026, 12, 10), date(2026, 12, 20))
    assert [w["open_now"] for w in c.get("/api/v1/benefits/windows", headers=hdr(c, HR_MANAGER)).json()] == [False]
    assert c.get("/api/v1/benefits/windows", headers=hdr(c, EMPLOYEE)).status_code == 403
    gone = c.post(f"/api/v1/benefits/windows/{later['id']}/close", headers=hdr(c, HR_MANAGER)).json()
    assert gone["closes_on"] == "2026-12-09" and c.get("/api/v1/benefits/windows", headers=hdr(c, HR_MANAGER)).json() == []  # cancelled
    now = call(c, plans.open_window, hr, date(2026, 12, 5), date(2026, 12, 20))  # a cancelled window no longer overlaps
    call(c, plans.close_window, hr, now["id"])
    with pytest.raises(NotFound):
        call(c, plans.close_window, hr, now["id"])
    # a leave waiting for approval when the plan closes: the cover has already ended, so approving it is refused
    health, _, phone = three_plans(c)
    x("insert into hr.benefit_enrolments (employee_id, plan_id, dependant_ids, nominees, action, reason, status, start_year, start_month, created_at) "
      "values (:e,:p,'[]','[]','join','window','active',2026,10,now())", e=me.employee_id, p=health["id"])
    left = call(c, plans.leave_plan, me, health["id"], "Spouse's employer covers us")
    x("update hr.benefit_enrolments set status='ended', end_year=2026, end_month=10 where plan_id=:p and status='active'", p=health["id"])
    x("update hr.benefit_plans set active=false where id=:p", p=health["id"])  # as a close that skipped the locked request leaves it
    with pytest.raises(Conflict, match="already ended"):
        call(c, approvals.decide, hr, left["approval_id"], "approve")
    # the employee's own tax projection counts the allowance still running, like payroll
    before = call(c, tax.my_projection, me)
    x("insert into hr.benefit_enrolments (employee_id, plan_id, dependant_ids, nominees, action, reason, status, start_year, start_month, created_at) "
      "values (:e,:p,'[]','[]','join','window','active',2026,11,now())", e=me.employee_id, p=phone["id"])
    after = call(c, tax.my_projection, me)
    if before["available"]:
        assert (after["income"] - before["income"]) % 1500 == 0 and after["income"] > before["income"]  # 1500 for each month still to pay


def test_an_approved_runs_journal_is_a_preview_and_a_mismatched_run_is_refused(c):
    health, _, _ = three_plans(c)
    try:
        x("update hr.payroll_runs set status='approved' where year=2026 and month=9")
        stored = q("select count(*) from hr.gratuity_postings")[0][0]
        call(c, statutory.journal, ctx_of(PAYROLL), 2026, 9)
        assert q("select count(*) from hr.gratuity_postings")[0][0] == stored  # nothing stored before hand-off: a reopened run stays fresh
    finally:
        x("update hr.payroll_runs set status='handed_to_finance' where year=2026 and month=9")
    x("update hr.benefit_plans set employee_share=900000000 where id=:p", p=health["id"])
    x("insert into hr.benefit_enrolments (employee_id, plan_id, dependant_ids, nominees, action, reason, status, start_year, start_month, created_at) "
      "values (:e,:p,'[]','[]','join','window','active',2026,9,now())", e=ctx_of(EMPLOYEE).employee_id, p=health["id"])
    with pytest.raises(Conflict, match="do not match"):  # premiums the run never deducted: the journal would go negative
        call(c, statutory.journal, ctx_of(PAYROLL), 2026, 9)


def test_gratuity_has_its_own_scale_per_separation_type_and_a_paid_exit_month_is_not_paid_again(c):
    call(c, policy.save, ctx_of(HR_MANAGER), policy.Policy.model_validate({"gratuity": {
        "enabled": True, "base": "basic", "tiers": [{"from_years": 0, "months_per_year": 1}], "min_service_years": 1,
        "by_separation": {"resignation": [{"from_years": 5, "months_per_year": 14 / 30}, {"from_years": 10, "months_per_year": 1}]}}}))
    code = q("select code from hr.employees where id=:i", i=ctx_of(EMPLOYEE).employee_id)[0][0]

    def grat(sep):
        return next(x for x in call(c, settlement.estimate, ctx_of(PAYROLL), code, sep, date(2026, 11, 30))["lines"] if x["item"] == "gratuity")
    term, resign = grat("termination"), grat("resignation")
    assert term["amount"] > 0 and "resignation scale" not in term["detail"]  # the default scale: 30 days a year
    assert resign["amount"] < term["amount"]  # 14 days a year from 5 years, nothing below
    assert ("resignation scale" in resign["detail"] and "14 days" in resign["detail"]) or "below the resignation scale" in resign["detail"]
    saved = c.get("/api/v1/payroll/policy", headers=hdr(c, HR_MANAGER)).json()["policy"]["gratuity"]["by_separation"]
    assert saved["resignation"][0]["from_years"] == 5  # stored and served as policy data
    call(c, policy.save, ctx_of(HR_MANAGER), policy.Policy.model_validate({"gratuity": {
        "enabled": True, "base": "basic", "tiers": [{"from_years": 40, "months_per_year": 1}], "min_service_years": 1}}))
    assert grat("termination")["detail"].endswith("below the first tier of the gratuity scale")  # no own scale: the default one, named so
    with pytest.raises(ValueError, match="different number of years"):
        policy.Policy.model_validate({"gratuity": {"by_separation": {"death": [{"from_years": 0, "months_per_year": 1}, {"from_years": 0, "months_per_year": 2}]}}})
    # September's run (handed to Finance) paid the employee: an exit on 15 September is not paid again in the settlement
    first = call(c, settlement.estimate, ctx_of(PAYROLL), code, None, date(2026, 9, 15))["lines"][0]
    assert first == {"item": "final_month_pay", "amount": 0, "detail": "paid in the September 2026 payroll"}
