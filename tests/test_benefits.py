"""Stage S3: dependants, expense and medical claims paid with salary, interest-free staff loans, asset return condition.
All amounts are made up; receipts are tiny fake PDFs."""
import base64
import json
import secrets
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, storage
from hr_agent.core.db import get_admin_engine as get_engine
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.main import create_app
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.assets import service as assets
from hr_agent.modules.benefits import service as benefits
from hr_agent.modules.payroll import loans, policy, statutory
from hr_agent.modules.payroll import service as payroll

TODAY = date(2026, 11, 27)  # the November run is a draft: approved claims and loans are paid in it
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
EMPLOYEE, HR_MANAGER, HR_EXEC = USERS["employee"], USERS["hr_manager"], USERS["hr_executive"]
TABLES = ("hr.claims", "hr.dependants", "hr.loans", "hr.pay_policies", "hr.payroll_adjustments", "hr.notifications", "approval.requests",
          "hr.assets", "hr.asset_assignments", "hr.final_settlements")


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
    files = [r[0] for r in q("select receipt_file from hr.claims where id > :i", i=mx["hr.claims"])]
    with get_engine().begin() as c:
        c.execute(text("set local session_replication_role = replica"))
        for t in TABLES:
            c.execute(text(f"delete from {t} where id > :i"), {"i": mx[t]})
    for f in files:
        storage.delete(f.removeprefix("storage:").rsplit(".", 1)[0])


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def hdr(c, email):
    return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}


def set_policy(c, **parts):
    return call(c, policy.save, ctx_of(HR_MANAGER), policy.Policy.model_validate(parts))


def pdf() -> bytes:
    return b"%PDF-1.4\n" + secrets.token_bytes(32)  # a different receipt each time


def boss() -> str:
    return q("select u.email from hr.users u join hr.employees e on e.manager_id=u.employee_id join hr.users x on x.employee_id=e.id where x.email=:m", m=EMPLOYEE)[0][0]


def run_line(c):
    async def go():
        async with db.session() as s:
            calc, _ = await payroll.calculate(s, 2026, 11)
        return calc[ctx_of(EMPLOYEE).employee_id]
    return c.portal.call(go)


def test_claims_need_a_receipt_stay_in_the_limits_and_are_paid_with_salary_untaxed(c):
    me = ctx_of(EMPLOYEE)
    with pytest.raises(Invalid, match="does not offer"):
        call(c, benefits.submit, me, "expense", "travel", date(2026, 11, 20), 3000, "Client visit taxi", None, pdf())
    set_policy(c, claims={"enabled": True, "hr_approval_above": 5000, "expense_max_per_claim": 20000, "medical_yearly_cap": 30000, "claim_within_days": 60})
    with pytest.raises(Invalid, match="at most 20,000"):
        call(c, benefits.submit, me, "expense", "travel", date(2026, 11, 20), 25000, "Flight", None, pdf())
    with pytest.raises(Invalid, match="PDF, PNG or JPEG"):
        call(c, benefits.submit, me, "expense", "travel", date(2026, 11, 20), 3000, "Taxi", None, b"not a receipt")
    with pytest.raises(Invalid, match="within 60 days"):
        call(c, benefits.submit, me, "expense", "travel", date(2026, 9, 1), 3000, "Taxi", None, pdf())
    with pytest.raises(Invalid, match="dependant"):
        call(c, benefits.submit, me, "expense", "travel", date(2026, 11, 20), 3000, "Taxi", 1, pdf())
    receipt = pdf()
    body = {"kind": "expense", "category": "travel", "spent_on": "2026-11-20", "amount": 3000, "description": "Client visit taxi",
            "receipt": base64.b64encode(receipt).decode()}
    r = c.post("/api/v1/claims", json=body, headers=hdr(c, EMPLOYEE))
    assert r.status_code == 201, r.text
    sent = r.json()
    assert sent["approver"] == "line manager"
    with pytest.raises(Conflict, match="already claimed"):
        call(c, benefits.submit, me, "expense", "meals", date(2026, 11, 21), 1000, "Same receipt again", None, receipt)
    # the assistant sees the request but not what was bought
    agent = next(x for x in call(c, approvals.list_pending, ctx_of(boss()), for_agent=True) if x["id"] == sent["approval_id"])
    assert not {"claim_details", "amount", "kind", "spent_on"} & set(agent)  # nothing about the spending, not even the amount
    # receipt: the claimant, the approver and HR; nobody else
    assert c.get(f"/api/v1/claims/{sent['claim_id']}/receipt", headers=hdr(c, EMPLOYEE)).content == receipt
    assert c.get(f"/api/v1/claims/{sent['claim_id']}/receipt", headers=hdr(c, boss())).status_code == 200
    assert c.get(f"/api/v1/claims/{sent['claim_id']}/receipt", headers=hdr(c, USERS["payroll_officer"])).status_code == 404
    before = run_line(c)
    with pytest.raises(NotFound):
        call(c, approvals.decide, ctx_of(HR_MANAGER), sent["approval_id"], "approve")  # the line manager decides
    assert call(c, approvals.decide, ctx_of(boss()), sent["approval_id"], "approve") == "approved"  # at or below 5,000: one approval
    mine = call(c, benefits.mine, me)
    assert mine["claims"][0]["status"] == "approved" and mine["claims"][0]["paid_with"] == "2026-11"
    after = run_line(c)
    assert after["additions"] == before["additions"] + 3000 and after["tax"] == before["tax"]  # a reimbursement is not income


def test_medical_claims_for_verified_dependants_share_a_yearly_cap_and_large_ones_also_go_to_hr(c):
    me = ctx_of(EMPLOYEE)
    set_policy(c, claims={"enabled": True, "hr_approval_above": 5000, "medical_yearly_cap": 30000})
    r = c.post("/api/v1/benefits/dependants", json={"full_name": "Test Child", "relation": "child", "birth_date": "2018-03-01"}, headers=hdr(c, EMPLOYEE))
    assert r.status_code == 201
    dep = r.json()["id"]
    with pytest.raises(Invalid, match="verified"):
        call(c, benefits.submit, me, "medical", "consultation", date(2026, 11, 22), 8000, "Paediatrician", dep, pdf())
    with pytest.raises(NotAllowed):
        call(c, benefits.verify_dependant, ctx_of(HR_EXEC), call(c, benefits.add_dependant, ctx_of(HR_EXEC), "Own Spouse", "spouse", date(1990, 1, 1))["id"], True)
    assert any(x["id"] == dep for x in c.get("/api/v1/benefits/dependants/pending", headers=hdr(c, HR_EXEC)).json())
    assert c.post(f"/api/v1/benefits/dependants/{dep}/verify", json={"verified": True}, headers=hdr(c, HR_EXEC)).json()["status"] == "verified"
    sent = call(c, benefits.submit, me, "medical", "consultation", date(2026, 11, 22), 8000, "Paediatrician", dep, pdf())
    with pytest.raises(Invalid, match="at most 30,000"):
        call(c, benefits.submit, me, "medical", "hospital", date(2026, 11, 23), 23000, "Hospital stay", None, pdf())  # pending counts too
    assert call(c, approvals.decide, ctx_of(boss()), sent["approval_id"], "approve") == "approved"
    claim = q("select status, stage, approval_id from hr.claims where id=:i", i=sent["claim_id"])[0]
    assert claim[:2] == ("pending", "hr") and claim[2] != sent["approval_id"]  # above 5,000: the HR manager next
    assert not q("select 1 from hr.payroll_adjustments where note=:n", n=f"Medical claim #{sent['claim_id']}")
    assert call(c, approvals.decide, ctx_of(HR_MANAGER), claim[2], "approve") == "approved"
    assert q("select kind, amount, year, month from hr.payroll_adjustments where note=:n", n=f"Medical claim #{sent['claim_id']}") == [("reimbursement", 8000, 2026, 11)]
    assert call(c, benefits.mine, me)["medical_used_this_year"] == 8000
    # a cancelled claim frees its share of the cap
    other = call(c, benefits.submit, me, "medical", "medicine", date(2026, 11, 24), 2000, "Medicine", None, pdf())
    assert call(c, benefits.cancel, me, other["claim_id"])["status"] == "cancelled"
    assert call(c, benefits.mine, me)["medical_used_this_year"] == 8000


def test_loans_are_interest_free_repaid_from_salary_and_one_at_a_time(c):
    me = ctx_of(EMPLOYEE)
    assert loans.schedule(1000, 3) == [333, 333, 334]
    with pytest.raises(Invalid, match="does not offer"):
        call(c, loans.request, me, 10000, 5, "Family wedding")
    set_policy(c, loans={"enabled": True, "max_multiple_of_basic": 2, "max_months": 12, "max_instalment_percent_of_gross": 25})
    terms = c.get("/api/v1/loans/me", headers=hdr(c, EMPLOYEE)).json()
    assert terms["offered"] and terms["max_amount"] > 0
    with pytest.raises(Invalid, match="at most"):
        call(c, loans.request, me, terms["max_amount"] + 1, 12, "Too much")
    with pytest.raises(Invalid, match="take more months"):
        call(c, loans.request, me, terms["max_instalment"] * 2, 1, "One month")
    r = c.post("/api/v1/loans", json={"amount": 12000, "months": 6, "reason": "Family wedding"}, headers=hdr(c, EMPLOYEE))
    assert r.status_code == 201, r.text
    sent = r.json()
    assert sent["instalment"] == 2000 and sent["approver"] == "HR manager"
    with pytest.raises(Conflict, match="already have a loan"):
        call(c, loans.request, me, 1000, 1, "Second one")
    agent = next(x for x in call(c, approvals.list_pending, ctx_of(HR_MANAGER), for_agent=True) if x["id"] == sent["approval_id"])
    assert "loan_terms" not in agent
    assert call(c, approvals.decide, ctx_of(HR_MANAGER), sent["approval_id"], "approve") == "approved"
    rows = q("select kind, amount, year, month from hr.payroll_adjustments where approval_id=:r order by year, month", r=sent["approval_id"])
    assert rows[0] == ("loan_disbursement", 12000, 2026, 11)
    assert rows[1:] == [("loan_recovery", 2000, y, m) for y, m in ((2026, 12), (2027, 1), (2027, 2), (2027, 3), (2027, 4), (2027, 5))]
    mine = call(c, loans.mine, me)["loans"][0]
    assert mine["status"] == "approved" and mine["repaid"] == 0 and mine["remaining"] == 12000 and mine["paid_with"] == "2026-11"
    assert run_line(c)["additions"] >= 12000  # paid with the November salary
    with pytest.raises(Conflict, match="already have a loan"):
        call(c, loans.request, me, 1000, 1, "While one is open")


def test_an_asset_comes_back_damaged_or_is_lost_and_a_lost_one_is_no_longer_held(c):
    hr = ctx_of(HR_MANAGER)
    code = q("select code from hr.employees where id=:i", i=ctx_of(EMPLOYEE).employee_id)[0][0]
    a = call(c, assets.register, hr, "TEST-LIC-1", "licence", "Design tool licence", None)
    call(c, assets.assign, hr, a["id"], code, None)
    with pytest.raises(Invalid, match="what happened"):
        call(c, assets.take_back, hr, a["id"], None, "lost")
    r = c.post(f"/api/v1/assets/{a['id']}/return", json={"condition": "lost", "note": "Account closed by vendor"}, headers=hdr(c, HR_MANAGER))
    assert r.status_code == 200 and r.json()["status"] == "lost"
    assert q("select condition from hr.asset_assignments where asset_id=:a", a=a["id"]) == [("lost",)]
    assert not q("select 1 from hr.assets where id=:a and assigned_to_id is not null", a=a["id"])


def x(sql, **p):
    with get_engine().begin() as conn:
        conn.execute(text("set local session_replication_role = replica"))  # handed-off records are frozen by a trigger; tests only
        conn.execute(text(sql), p)


def test_reimbursements_and_loan_money_never_count_as_taxable_income_in_later_months_or_statements(c):
    me = ctx_of(EMPLOYEE).employee_id
    sep_rec = q("select p.id, p.additions, p.net_pay from hr.payroll_records p join hr.payroll_runs u on u.id=p.run_id where u.year=2026 and u.month=9 and p.employee_id=:e", e=me)[0]
    base = run_line(c)["tax"]
    try:  # September (handed to Finance) paid 50,000 more in additions
        x("update hr.payroll_records set additions=additions+50000, net_pay=net_pay+50000 where id=:i", i=sep_rec[0])
        x("insert into hr.payroll_adjustments (employee_id, year, month, kind, amount, note, status, created_by_id, created_at) "
          "values (:e,2026,9,'arrear',50000,'test arrear','approved',:e,now())", e=me)
        taxed = run_line(c)["tax"]
        assert taxed > base  # an arrear is income: November's tax goes up
        x("update hr.payroll_adjustments set kind='reimbursement' where employee_id=:e and note='test arrear'", e=me)
        assert run_line(c)["tax"] == base  # a reimbursement is not: November's tax is unchanged
        csv_name, body = call(c, statutory.journal, ctx_of(USERS["payroll_officer"]), 2026, 9)
        rows = [r.split(",") for r in body.strip().splitlines()[1:]]
        assert any("Expense and medical claims reimbursed" in r[2] and r[3] == "50000" for r in rows)
        assert sum(int(r[3]) for r in rows) == sum(int(r[4]) for r in rows)  # still balances
    finally:
        x("update hr.payroll_records set additions=:a, net_pay=:n where id=:i", a=sep_rec[1], n=sep_rec[2], i=sep_rec[0])


def test_an_hr_manager_decides_a_claim_once_and_an_hr_managers_own_goes_to_their_manager_only(c):
    set_policy(c, claims={"enabled": True, "hr_approval_above": 5000, "expense_max_per_claim": 20000})
    sent = call(c, benefits.submit, ctx_of(HR_EXEC), "expense", "travel", date(2026, 11, 20), 8000, "Field visit", None, pdf())
    assert sent["approver"] == "line manager"  # the HR executive reports to the HR manager
    assert call(c, approvals.decide, ctx_of(HR_MANAGER), sent["approval_id"], "approve") == "approved"
    assert q("select status from hr.claims where id=:i", i=sent["claim_id"])[0][0] == "approved"  # no second step back to the same person
    own = call(c, benefits.submit, ctx_of(HR_MANAGER), "expense", "travel", date(2026, 11, 20), 8000, "Audit trip", None, pdf())
    hrm_boss = q("select m.email from hr.users u join hr.employees e on e.id=u.employee_id join hr.users m on m.employee_id=e.manager_id where u.email=:m", m=HR_MANAGER)[0][0]
    assert call(c, approvals.decide, ctx_of(hrm_boss), own["approval_id"], "approve") == "approved"
    assert q("select status from hr.claims where id=:i", i=own["claim_id"])[0][0] == "approved"  # never a second step to themselves


def test_a_claim_is_not_approved_once_the_settlement_is_prepared_and_a_settled_loan_shows_nothing_left(c):
    me = ctx_of(EMPLOYEE)
    set_policy(c, claims={"enabled": True}, loans={"enabled": True, "max_multiple_of_basic": 2})
    sent = call(c, benefits.submit, me, "expense", "travel", date(2026, 11, 20), 2000, "Taxi", None, pdf())
    loan = call(c, loans.request, me, 6000, 3, "Rent deposit")
    assert call(c, approvals.decide, ctx_of(HR_MANAGER), loan["approval_id"], "approve") == "approved"
    x("insert into hr.final_settlements (employee_id, separation_type, last_working_day, lines, total, policy_version, status, approval_id, prepared_by_id, created_at) "
      "values (:e,'resignation','2026-12-15','[]',0,0,'pending',0,:e,now())", e=me.employee_id)
    with pytest.raises(Conflict, match="settlement"):
        call(c, approvals.decide, ctx_of(boss()), sent["approval_id"], "approve")
    x("update hr.final_settlements set status='approved' where employee_id=:e and status='pending'", e=me.employee_id)
    mine = call(c, loans.mine, me)["loans"][0]
    assert (mine["status"], mine["remaining"]) == ("settled", 0)


def test_a_rehired_persons_old_settlement_neither_settles_a_new_loan_nor_blocks_a_claim(c):
    me = ctx_of(EMPLOYEE)
    set_policy(c, claims={"enabled": True}, loans={"enabled": True, "max_multiple_of_basic": 2})
    x("insert into hr.final_settlements (employee_id, separation_type, last_working_day, lines, total, policy_version, status, approval_id, prepared_by_id, created_at) "
      "values (:e,'resignation','2001-06-30','[]',0,0,'approved',0,:e,'2001-07-05')", e=me.employee_id)  # a former employment, before the join date
    loan = call(c, loans.request, me, 6000, 3, "Rent deposit")
    assert call(c, approvals.decide, ctx_of(HR_MANAGER), loan["approval_id"], "approve") == "approved"
    mine = call(c, loans.mine, me)["loans"][0]
    assert mine["status"] == "approved" and mine["remaining"] == 6000
    sent = call(c, benefits.submit, me, "expense", "travel", date(2026, 11, 20), 2000, "Taxi", None, pdf())
    assert call(c, approvals.decide, ctx_of(boss()), sent["approval_id"], "approve") == "approved"


def test_a_rejected_dependant_can_be_removed(c):
    me = ctx_of(EMPLOYEE)
    d = call(c, benefits.add_dependant, me, "Test Spouse", "spouse", date(1992, 5, 5))
    call(c, benefits.verify_dependant, ctx_of(HR_EXEC), d["id"], False)
    assert c.delete(f"/api/v1/benefits/dependants/{d['id']}", headers=hdr(c, EMPLOYEE)).json()["status"] == "removed"


def test_settlement_route_mirrors_the_run_for_month_end_and_mid_month_leavers():
    assert not benefits._settled_by_settlement(None, 2026, 12)
    assert benefits._settled_by_settlement(date(2026, 12, 15), 2026, 12)  # mid-month leaver: not in the December run
    assert not benefits._settled_by_settlement(date(2026, 12, 31), 2026, 12)  # month-end leaver: paid by the December run
    assert benefits._settled_by_settlement(date(2026, 12, 31), 2027, 1)
    assert not benefits._settled_by_settlement(date(2027, 1, 10), 2026, 12)


def test_loan_lines_in_the_journal_balance_and_a_tiny_loan_is_refused(c):
    me = ctx_of(EMPLOYEE).employee_id
    set_policy(c, loans={"enabled": True})
    with pytest.raises(Invalid, match="at least 1 BDT"):
        call(c, loans.request, ctx_of(EMPLOYEE), 5, 6, "Tiny")
    rec = q("select p.id, p.additions, p.other_deduction from hr.payroll_records p join hr.payroll_runs u on u.id=p.run_id where u.year=2026 and u.month=9 and p.employee_id=:e", e=me)[0]
    try:  # September paid a 10,000 loan and recovered a 3,000 instalment of an older one
        x("update hr.payroll_records set additions=additions+10000, other_deduction=other_deduction+3000, net_pay=net_pay+7000 where id=:i", i=rec[0])
        x("insert into hr.payroll_adjustments (employee_id, year, month, kind, amount, note, status, created_by_id, created_at) values "
          "(:e,2026,9,'loan_disbursement',10000,'test loan','approved',:e,now()), (:e,2026,9,'loan_recovery',3000,'test loan','approved',:e,now())", e=me)
        _, body = call(c, statutory.journal, ctx_of(USERS["payroll_officer"]), 2026, 9)
        rows = [r.split(",") for r in body.strip().splitlines()[1:]]
        assert [r[3:5] for r in rows if "Staff loans" in r[2]] == [["7000", "0"]]
        assert sum(int(r[3]) for r in rows) == sum(int(r[4]) for r in rows)
    finally:
        x("update hr.payroll_records set additions=:a, other_deduction=:o, net_pay=net_pay-7000 where id=:i", a=rec[1], o=rec[2], i=rec[0])


def test_hr_executives_do_not_see_hr_managers_claims_and_a_removed_dependant_stops_approval(c):
    set_policy(c, claims={"enabled": True, "hr_approval_above": 50000})
    own = call(c, benefits.submit, ctx_of(HR_MANAGER), "expense", "travel", date(2026, 11, 20), 1000, "Taxi", None, pdf())
    assert own["claim_id"] not in {x["id"] for x in c.get("/api/v1/claims", headers=hdr(c, HR_EXEC)).json()}
    assert c.get(f"/api/v1/claims/{own['claim_id']}/receipt", headers=hdr(c, HR_EXEC)).status_code == 404
    me = ctx_of(EMPLOYEE)
    d = call(c, benefits.add_dependant, me, "Test Parent Child", "child", date(2015, 1, 1))
    call(c, benefits.verify_dependant, ctx_of(HR_EXEC), d["id"], True)
    sent = call(c, benefits.submit, me, "medical", "medicine", date(2026, 11, 22), 1500, "Medicine", d["id"], pdf())
    call(c, benefits.remove_dependant, me, d["id"])
    with pytest.raises(Conflict, match="no longer registered"):
        call(c, approvals.decide, ctx_of(boss()), sent["approval_id"], "approve")
