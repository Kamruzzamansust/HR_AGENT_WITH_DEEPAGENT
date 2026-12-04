"""Phase P: the company pay policy (benefits on or off), payroll adjustments with maker-checker, provident fund, and final settlement."""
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
from hr_agent.core.errors import Conflict, Invalid, NotAllowed
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.payroll import adjustments, fund, policy, rules, service, settlement, tax

TODAY = date(2026, 11, 27)
MONTH = (2026, 8)  # no run exists for it; the tests make and remove one
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
HR_MANAGER, PAYROLL, EMPLOYEE, HR_EXEC = (USERS[k] for k in ("hr_manager", "payroll_officer", "employee", "hr_executive"))
TABLES = ("hr.pf_credits", "hr.pf_returns", "hr.tax_profiles", "hr.pay_policies", "hr.payroll_adjustments", "hr.final_settlements", "hr.payroll_records", "hr.payroll_runs", "hr.notifications", "approval.requests")


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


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


_TOKENS: dict = {}


def hdr(c, email):
    if email not in _TOKENS:
        _TOKENS[email] = {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}
    return _TOKENS[email]


def staff(status="active", n=3):
    """Employees paid for the whole test month, none of them a test user."""
    return [r[0] for r in q("select e.code from hr.employees e where e.status=:s and e.join_date <= '2026-08-01' and e.exit_date is null "
                            "and exists (select 1 from hr.salary_history h where h.employee_id=e.id) "
                            "and not exists (select 1 from hr.users u where u.employee_id=e.id and u.role <> 'employee') order by e.code limit :n", s=status, n=n)]


def set_policy(c, **parts):
    p = policy.Policy.model_validate(parts)
    return call(c, policy.save, ctx_of(HR_MANAGER), p)


def approve(c, approval_id, who=HR_MANAGER):
    r = c.post(f"/api/v1/approvals/{approval_id}/decide", json={"decision": "approve"}, headers=hdr(c, who))
    assert r.status_code == 200, r.text


def record(code):
    return q("select r.gross, r.additions, r.other_deduction, r.pf_employee, r.pf_employer, r.tax, r.absence_deduction, r.overtime_pay, r.net_pay from hr.payroll_records r "
             "join hr.payroll_runs u on u.id=r.run_id join hr.employees e on e.id=r.employee_id where u.year=:y and u.month=:m and e.code=:c", y=MONTH[0], m=MONTH[1], c=code)[0]


# ---- policy ---------------------------------------------------------------------------------------------------------------------------------
def test_nothing_is_offered_until_the_hr_manager_turns_it_on(c):
    before = call(c, policy.read, ctx_of(PAYROLL))
    audit_from = q("select coalesce(max(id),0) from audit.events")[0][0]
    v = set_policy(c, profit_bonus={"enabled": True}, separation_pay_months={"termination": 2})
    assert v["changed"] and v["version"] == before["version"] + 1
    assert set_policy(c, profit_bonus={"enabled": True}, separation_pay_months={"termination": 2}) == {"version": v["version"], "changed": False}
    now = c.get("/api/v1/payroll/policy", headers=hdr(c, PAYROLL)).json()
    assert now["policy"]["profit_bonus"]["enabled"] and not now["policy"]["provident_fund"]["enabled"] and now["policy"]["separation_pay_months"] == {"termination": 2}
    # only the HR manager changes it; an employee cannot even read it
    assert c.put("/api/v1/payroll/policy", json={}, headers=hdr(c, PAYROLL)).status_code == 403
    assert c.get("/api/v1/payroll/policy", headers=hdr(c, EMPLOYEE)).status_code == 403
    assert c.put("/api/v1/payroll/policy", json={"separation_pay_months": {"termination": 40}}, headers=hdr(c, HR_MANAGER)).status_code == 422
    assert c.put("/api/v1/payroll/policy", json={"separation_pay_months": {"sacked": 1}}, headers=hdr(c, HR_MANAGER)).status_code == 422
    assert q("select count(*) from audit.events where action='payroll.policy' and target=:t and id > :i", t=f"pay_policy:{v['version']}", i=audit_from)[0][0] == 1


# ---- adjustments ------------------------------------------------------------------------------------------------------------------------------
def test_a_bonus_the_policy_does_not_offer_is_refused(c):
    set_policy(c)
    with pytest.raises(Invalid, match="does not offer"):
        call(c, adjustments.propose, ctx_of(PAYROLL), *MONTH, "performance_bonus", "H1 bonus", [(staff()[0], 5000)])


def test_profit_bonus_for_several_people_is_approved_once_and_paid_in_the_run(c):
    set_policy(c, profit_bonus={"enabled": True})
    a, b, d = staff()
    with pytest.raises(Forbidden):
        call(c, adjustments.propose, ctx_of(HR_EXEC), *MONTH, "profit_bonus", "2025 profit share", [(a, 1000)])
    with pytest.raises(NotAllowed):
        call(c, adjustments.propose, ctx_of(PAYROLL), *MONTH, "profit_bonus", "2025 profit share", [(a, 1000), (q("select e.code from hr.employees e where e.id=:i", i=ctx_of(PAYROLL).employee_id)[0][0], 1000)])
    with pytest.raises(Conflict, match="handed_to_finance"):
        call(c, adjustments.propose, ctx_of(PAYROLL), 2026, 10, "profit_bonus", "2025 profit share", [(a, 1000)])
    p = call(c, adjustments.propose, ctx_of(PAYROLL), *MONTH, "profit_bonus", "2025 profit share", [(a, 12000), (b, 12000)])
    r = call(c, adjustments.propose, ctx_of(PAYROLL), *MONTH, "recovery", "salary advance repaid", [(d, 3000)])
    assert p["people"] == 2 and p["total"] == 24000 and p["approver"] == "HR manager" and p["status"] == "pending"
    assert r["status"] == "approved" and r["approval_id"] is None  # at or under the 10,000 limit: counts at once
    # the HR manager sees each person and amount; the assistant does not
    human = next(x for x in call(c, approvals.list_pending, ctx_of(HR_MANAGER)) if x["id"] == p["approval_id"])
    agent = next(x for x in call(c, approvals.list_pending, ctx_of(HR_MANAGER), for_agent=True) if x["id"] == p["approval_id"])
    assert len(human["amounts"]) == 2 and human["total"] == 24000 and "amounts" not in agent
    # a draft made before approval does not pay it; approval then shows as a difference until the draft is recalculated
    call(c, service.prepare_run, ctx_of(PAYROLL), *MONTH)
    assert record(a)[1] == 0
    assert record(d)[2] == 3000
    approve(c, p["approval_id"])
    found = {(x["employee_code"], x["kind"]) for x in call(c, service.find_discrepancies, ctx_of(PAYROLL), *MONTH)["discrepancies"]}
    assert {(a, "adjustments_mismatch"), (b, "adjustments_mismatch")} <= found and {x[0] for x in found} == {a, b}  # tax moves with the bonus too
    call(c, service.prepare_run, ctx_of(PAYROLL), *MONTH)
    assert call(c, service.find_discrepancies, ctx_of(PAYROLL), *MONTH)["discrepancies"] == []
    g, add, other, pf_e, _, tax, ab, ot, net = record(a)
    assert add == 12000 and net == rules.net_pay(g, ot, ab, tax, other, add, pf_e)
    assert record(d)[2] == 3000
    call(c, service.validate_run, ctx_of(PAYROLL), *MONTH)
    # the month is closed for adjustments once validated
    with pytest.raises(Conflict, match="validated"):
        call(c, adjustments.propose, ctx_of(PAYROLL), *MONTH, "arrear", "missed allowance", [(a, 500)])
    rows = c.get("/api/v1/payroll/adjustments", params={"year": MONTH[0], "month": MONTH[1]}, headers=hdr(c, PAYROLL)).json()
    assert {(x["employee_code"], x["status"]) for x in rows} == {(a, "approved"), (b, "approved"), (d, "approved")}


def test_a_rejected_adjustment_is_never_paid(c):
    set_policy(c, adjustment_approval_above=0)  # every adjustment needs approval
    a = staff()[0]
    p = call(c, adjustments.propose, ctx_of(PAYROLL), *MONTH, "arrear", "missed allowance", [(a, 700)])
    assert c.post(f"/api/v1/approvals/{p['approval_id']}/decide", json={"decision": "reject"}, headers=hdr(c, HR_MANAGER)).status_code == 200
    call(c, service.prepare_run, ctx_of(PAYROLL), *MONTH)
    assert record(a)[1] == 0
    assert q("select status from hr.payroll_adjustments where approval_id=:r", r=p["approval_id"]) == [("rejected",)]


# ---- provident fund ----------------------------------------------------------------------------------------------------------------------------
def test_provident_fund_is_deducted_from_confirmed_staff_only_when_offered(c):
    a, p = staff()[0], staff("probation", 1)
    call(c, service.prepare_run, ctx_of(PAYROLL), *MONTH)
    assert record(a)[3:5] == (0, 0)
    set_policy(c, provident_fund={"enabled": True, "employee_percent": 10, "employer_percent": 8})
    call(c, service.prepare_run, ctx_of(PAYROLL), *MONTH)
    g, add, other, pf_e, pf_c, tax, ab, ot, net = record(a)
    basic = rules.split_gross(g)[0]
    assert (pf_e, pf_c) == (round(basic * 0.10), round(basic * 0.08)) and net == g + ot + add - ab - tax - pf_e - other
    if p:  # people on probation join the fund once confirmed
        assert record(p[0])[3:5] == (0, 0)
    slip = call(c, service.get_slip, ctx_of(PAYROLL), *MONTH, a)
    assert slip["deductions"]["provident_fund"] == pf_e and slip["employer_provident_fund"] == pf_c
    mine = c.get("/api/v1/payslips/me/provident-fund", headers=hdr(c, EMPLOYEE)).json()
    assert mine["offered"] is True and mine["own"] == 0  # a draft run is not counted


# ---- final settlement ---------------------------------------------------------------------------------------------------------------------------
LEAVER = "EMP-057"


def test_termination_pays_separation_months_and_gratuity_and_dismissal_does_not(c):
    set_policy(c, separation_pay_base="gross", separation_pay_months={"termination": 2}, gratuity={"enabled": True, "min_service_years": 1})
    t = call(c, service.estimate_settlement, ctx_of(PAYROLL), LEAVER, None, "termination")
    lines = {x["item"]: x["amount"] for x in t["lines"]}
    basic = rules.split_gross(t["gross"])[0]
    assert lines["separation_pay"] == 2 * t["gross"]
    assert lines["gratuity"] == (basic * t["completed_years"] if t["completed_years"] >= 1 else 0)
    assert t["total"] == sum(lines.values())
    d = {x["item"]: x["amount"] for x in call(c, service.estimate_settlement, ctx_of(PAYROLL), LEAVER, None, "dismissal")["lines"]}
    assert "separation_pay" not in d and d["gratuity"] == 0
    with pytest.raises(Invalid, match="Separation type"):
        call(c, service.estimate_settlement, ctx_of(PAYROLL), LEAVER, None, "sacked")
    set_policy(c)  # a company offering nothing pays only the last month and leave
    assert {x["item"] for x in call(c, service.estimate_settlement, ctx_of(PAYROLL), LEAVER, None, "termination")["lines"]} == {"final_month_pay", "leave_encashment"}


def closed_leaver():
    """Someone who has left and is in no run still open (a settlement waits for those)."""
    return q("select e.code from hr.employees e where e.exit_date is not null and exists (select 1 from hr.salary_history h where h.employee_id=e.id) "
             "and not exists (select 1 from hr.payroll_records p join hr.payroll_runs r on r.id=p.run_id where p.employee_id=e.id and r.status <> 'handed_to_finance') "
             "and not exists (select 1 from hr.final_settlements f where f.employee_id=e.id) order by e.code limit 1")[0][0]


def test_settlement_is_approved_by_the_hr_manager_and_refused_if_anything_changed(c):
    LEAVER = closed_leaver()  # noqa: N806
    set_policy(c, separation_pay_months={"termination": 2})
    r = c.post("/api/v1/payroll/settlements", json={"employee_code": LEAVER, "separation_type": "termination"}, headers=hdr(c, PAYROLL))
    assert r.status_code == 201, r.text
    p = r.json()
    with pytest.raises(Conflict, match="already"):
        call(c, settlement.propose, ctx_of(PAYROLL), LEAVER, "termination")
    agent = next(x for x in call(c, approvals.list_pending, ctx_of(HR_MANAGER), for_agent=True) if x["id"] == p["approval_id"])
    assert "breakdown" not in agent and "settlement_total" not in agent and "employee_name" not in agent
    # the policy changes before the decision: approval refuses, nothing is fixed
    set_policy(c, separation_pay_months={"termination": 3})
    assert c.post(f"/api/v1/approvals/{p['approval_id']}/decide", json={"decision": "approve"}, headers=hdr(c, HR_MANAGER)).status_code == 409
    assert q("select status from hr.final_settlements where id=:i", i=p["settlement_id"]) == [("pending",)]
    set_policy(c, separation_pay_months={"termination": 2})
    approve(c, p["approval_id"])
    rows = c.get("/api/v1/payroll/settlements", headers=hdr(c, PAYROLL)).json()
    mine = next(x for x in rows if x["id"] == p["settlement_id"])
    assert mine["status"] == "approved" and mine["total"] == p["total"] and any(x["item"] == "separation_pay" for x in mine["lines"])
    assert c.get("/api/v1/payroll/settlements", headers=hdr(c, EMPLOYEE)).status_code == 403


# ---- phase P2: bases and structure, tax years, fund returns, bonus lines --------------------------------------------------------------
def test_bonuses_and_fund_follow_the_base_the_company_chooses():
    # 35,000 gross with a 16,000 basic: one basic as bonus is 16,000, two is 32,000; a fund of 10% of gross takes 3,500
    st = policy.SalaryStructure(basic_percent=100 * 16000 / 35000, house_rent_percent=40, medical_percent=5)
    assert rules.split_gross(35000, st)[0] == 16000 and sum(rules.split_gross(35000, st)) == 35000
    assert policy.base_amount(35000, "basic", st) * 2 == 32000
    assert rules.percent_of(policy.base_amount(35000, "gross", st), 10) == 3500
    fixed = policy.SalaryStructure(method="fixed_allowances", house_rent_percent_of_basic=50, fixed_medical=750, fixed_conveyance=1700)
    assert rules.split_gross(35000, fixed) == (21700, 10850, 750, 1700)
    for name in policy.PRESETS:
        policy.preset(name)  # every preset is a valid policy


def test_salary_tax_arithmetic_follows_the_rules_given():
    r = tax.TaxRules.model_validate(tax.PWC_2025_27)
    assert tax.annual(r, 420_000, "general")["tax"] == 0  # taxable 280,000 is under the 400,000 threshold
    assert tax.annual(r, 1_200_000, "general")["tax"] == 45_000  # 800,000 taxable: 30,000 + 15,000
    assert tax.annual(r, 1_200_000, "general", investment=200_000)["tax"] == 25_000  # rebate: least of 3% of taxable, 10% of investment
    assert tax.annual(r, 1_200_000, "female_or_senior")["tax"] == 37_500
    assert tax.annual(r, 3_000_000, "general")["tax"] == 415_000  # exemption capped at 500,000
    assert tax.annual(r, 650_000, "general")["tax"] == 5_000  # just over the threshold: the minimum tax
    with pytest.raises(ValueError):
        tax.TaxRules.model_validate({**tax.PWC_2025_27, "slabs": [{"size": 100, "rate": 10}]})  # the last slab must take the rest


def test_tax_rules_are_data_and_changing_them_changes_the_deduction(c):
    rich = q("select e.code from hr.employees e join lateral (select new_gross from hr.salary_history h where h.employee_id=e.id order by effective_date desc, id desc limit 1) g on true "
             "where e.status='active' and e.exit_date is null and e.join_date <= '2026-07-01' "
             "and not exists (select 1 from hr.users u where u.employee_id=e.id and u.role <> 'employee') order by g.new_gross desc limit 1")[0][0]
    saved = q("select rules::text, source from hr.tax_years where code='2026-27'")[0]
    try:
        call(c, service.prepare_run, ctx_of(PAYROLL), *MONTH)
        before = record(rich)[5]
        assert before > 0
        body = {"rules": {**tax.PWC_2025_27, "thresholds": {k: 50_000_000 for k in tax.CATEGORIES}}, "source": "test: budget raised every threshold"}
        assert c.put("/api/v1/payroll/tax-years/2026-27", json=body, headers=hdr(c, EMPLOYEE)).status_code == 403
        assert c.put("/api/v1/payroll/tax-years/2026-27", json={**body, "rules": {**body["rules"], "slabs": []}}, headers=hdr(c, PAYROLL)).status_code == 422
        r = c.put("/api/v1/payroll/tax-years/2026-27", json=body, headers=hdr(c, PAYROLL))
        assert r.status_code == 200 and r.json()["created"] is False
        call(c, service.prepare_run, ctx_of(PAYROLL), *MONTH)
        assert record(rich)[5] == 0  # recalculated from the new numbers, nothing in code changed
        assert c.get("/api/v1/payslips/me/tax", headers=hdr(c, EMPLOYEE)).json()["available"] is True
    finally:
        with get_engine().begin() as conn:
            conn.execute(text("update hr.tax_years set rules=cast(:r as jsonb), source=:s where code='2026-27'"), {"r": saved[0], "s": saved[1]})


def test_fund_return_is_approved_by_another_person_then_credited_once(c):
    with pytest.raises(Forbidden):
        call(c, fund.propose_return, ctx_of(EMPLOYEE), "2025-26", 8)
    with pytest.raises(Invalid, match="ends on"):
        call(c, fund.propose_return, ctx_of(PAYROLL), "2026-27", 8)
    with pytest.raises(Invalid):
        call(c, fund.propose_return, ctx_of(PAYROLL), "2025-26", 45)
    r = c.post("/api/v1/payroll/pf-returns", json={"fund_year": "2025-26", "rate": 8.5}, headers=hdr(c, PAYROLL))
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["status"] == "pending" and not q("select 1 from hr.pf_returns where fund_year='2025-26'")  # nothing credited yet
    with pytest.raises(Conflict, match="waiting"):
        call(c, fund.propose_return, ctx_of(HR_MANAGER), "2025-26", 9)
    assert c.get("/api/v1/payroll/pf-returns", headers=hdr(c, PAYROLL)).json()[0]["status"] == "pending"
    approve(c, p["approval_id"])
    assert q("select rate from hr.pf_returns where fund_year='2025-26'") == [(8.5,)]
    with pytest.raises(Conflict, match="already"):
        call(c, fund.propose_return, ctx_of(PAYROLL), "2025-26", 8.5)
    # a credit adds to the member's balance as the employee sees it
    me = ctx_of(EMPLOYEE).employee_id
    rid = q("select id from hr.pf_returns where fund_year='2025-26'")[0][0]
    before = c.get("/api/v1/payslips/me/provident-fund", headers=hdr(c, EMPLOYEE)).json()
    with get_engine().begin() as conn:
        conn.execute(text("insert into hr.pf_credits (return_id, employee_id, own, company) values (:r,:e,120,100) on conflict do nothing"), {"r": rid, "e": me})
    after = c.get("/api/v1/payslips/me/provident-fund", headers=hdr(c, EMPLOYEE)).json()
    assert (after["own"], after["company"]) == (before["own"] + 120, before["company"] + 100)


def test_fund_return_waits_for_the_years_payroll_to_be_final(c):
    call(c, service.prepare_run, ctx_of(PAYROLL), *MONTH)  # a draft inside 2026-27

    async def ready():
        async with db.session() as s:
            await fund._ready(s, "2026-27", rules.fiscal_months("2026-27"))
    with pytest.raises(Conflict, match="not handed to Finance"):
        c.portal.call(ready)


def test_tax_for_a_month_counts_only_months_still_to_come(c):
    r = tax.TaxRules.model_validate(tax.PWC_2025_27)
    person = {"income": 100_000, "regular": 100_000, "join": date(2026, 7, 15), "exit": None, "gender": "male", "born": date(1990, 1, 1)}

    async def due():
        async with db.session() as s:
            return await tax.monthly(s, 2026, 8, {99_999_999: person})  # joined mid-July and was paid by hand: July is not future income
    t = tax.annual(r, 100_000 * 11, "general")["tax"]  # August plus September to June
    assert c.portal.call(due)[99_999_999] == round(t * 100_000 / 1_100_000)


def test_split_adjustments_still_need_approval_and_an_hr_managers_always_do(c):
    a = staff()[0]
    assert call(c, adjustments.propose, ctx_of(PAYROLL), *MONTH, "arrear", "first part", [(a, 8000)])["status"] == "approved"
    second = call(c, adjustments.propose, ctx_of(PAYROLL), *MONTH, "arrear", "second part", [(a, 5000)])
    assert second["status"] == "pending"  # 13,000 for the month is over the 10,000 limit
    hrm = q("select code from hr.employees where id=:i", i=ctx_of(HR_MANAGER).employee_id)[0][0]
    own = call(c, adjustments.propose, ctx_of(PAYROLL), *MONTH, "arrear", "small", [(hrm, 500)])
    assert own["status"] == "pending" and own["approver"] == "their reporting manager"


def test_a_profit_pool_is_shared_by_everyone_including_the_officer(c):
    set_policy(c, profit_bonus={"enabled": True, "method": "equal_share_of_pool"})
    out = call(c, adjustments.bonus_lines, ctx_of(PAYROLL), *MONTH, "profit_bonus", 1_000_000)
    n = int(out["lines"][0]["detail"].rsplit(" ", 1)[1])
    assert n == len(out["lines"]) + len(out["separate"]) + 1 and out["lines"][0]["amount"] == 1_000_000 // n
    assert "Your own share" in out["note"]


def test_bonus_lines_use_the_policy_base_and_leave_out_the_officer(c):
    set_policy(c, festival_bonus={"enabled": True, "base": "basic", "months": 1, "min_service_months": 6})
    out = c.post("/api/v1/payroll/bonuses/calculate", json={"year": MONTH[0], "month": MONTH[1], "kind": "festival_bonus"}, headers=hdr(c, PAYROLL)).json()
    lines = {x["employee_code"]: x["amount"] for x in out["lines"]}
    a = staff()[0]
    gross = q("select new_gross from hr.salary_history h join hr.employees e on e.id=h.employee_id where e.code=:c and h.effective_date <= '2026-08-31' "
              "order by h.effective_date desc, h.id desc limit 1", c=a)[0][0]
    assert lines[a] == rules.split_gross(gross)[0]
    me = q("select code from hr.employees where id=:i", i=ctx_of(PAYROLL).employee_id)[0][0]
    hrm = q("select code from hr.employees where id=:i", i=ctx_of(HR_MANAGER).employee_id)[0][0]
    assert me not in lines and hrm not in lines and out["total"] == sum(lines.values())
    with pytest.raises(Invalid, match="does not offer"):
        call(c, adjustments.bonus_lines, ctx_of(PAYROLL), *MONTH, "profit_bonus")
    assert c.post("/api/v1/payroll/bonuses/calculate", json={"year": 2026, "month": 8, "kind": "festival_bonus"}, headers=hdr(c, EMPLOYEE)).status_code == 403


def test_small_adjustments_count_at_once_and_a_negative_net_pay_blocks_validation(c):
    set_policy(c, adjustment_approval_above=10_000_000)
    a = staff()[0]
    call(c, service.prepare_run, ctx_of(PAYROLL), *MONTH)
    big = record(a)[0] * 3
    assert call(c, adjustments.propose, ctx_of(PAYROLL), *MONTH, "recovery", "overpayment recovered", [(a, big)])["status"] == "approved"
    call(c, service.prepare_run, ctx_of(PAYROLL), *MONTH)
    kinds = {x["kind"] for x in call(c, service.find_discrepancies, ctx_of(PAYROLL), *MONTH)["discrepancies"] if x["employee_code"] == a}
    assert "negative_net_pay" in kinds
    with pytest.raises(Conflict, match="negative_net_pay"):
        call(c, service.validate_run, ctx_of(PAYROLL), *MONTH)
    # nobody gets an adjustment for a month before they joined
    late = q("select code from hr.employees where join_date > '2026-08-31' and status in ('active','probation') limit 1")
    if late:
        with pytest.raises(Invalid, match="Not employed"):
            call(c, adjustments.propose, ctx_of(PAYROLL), *MONTH, "arrear", "test", [(late[0][0], 100)])


def test_settlement_last_month_counts_from_the_join_date_and_month_end_leavers_get_adjustments_in_the_run(c):
    a = staff()[0]
    eid, name = q("select id, full_name from hr.employees where code=:c", c=a)[0]
    call(c, adjustments.propose, ctx_of(PAYROLL), *MONTH, "arrear", "missed allowance", [(a, 500)])  # under the limit: approved at once

    async def lines(join, lwd):
        async with db.session() as s, s.begin():
            out = await settlement.compute(s, (eid, a, name, join, None), "resignation", lwd)
            await s.rollback()  # leave no balance rows behind
        return {x["item"]: x for x in out["lines"]}, out["gross"]
    mid, gross = c.portal.call(lambda: lines(date(2026, 8, 10), date(2026, 8, 15)))
    assert mid["final_month_pay"]["amount"] == round(gross / 30 * 6) and mid["arrear"]["amount"] == 500
    end, _ = c.portal.call(lambda: lines(date(2020, 1, 1), date(2026, 8, 31)))
    assert end["final_month_pay"]["amount"] == 0 and "arrear" not in end  # the August run pays it


def test_a_settlement_waits_for_open_runs_with_the_person_in_them(c):
    call(c, service.prepare_run, ctx_of(PAYROLL), *MONTH)
    with pytest.raises(Conflict, match="Hand it to Finance first"):
        call(c, settlement.propose, ctx_of(PAYROLL), staff()[0], "resignation", date(2026, 12, 31))
