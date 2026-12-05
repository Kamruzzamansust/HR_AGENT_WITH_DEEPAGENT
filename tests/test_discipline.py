"""Stage S4 part 2: disciplinary cases (Labour Act steps, policy timelines, who sees what, dismissal through the termination approval).
All names and text are made up."""
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, storage
from hr_agent.core.db import get_admin_engine as get_engine
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.discipline import service as discipline
from hr_agent.modules.payroll import compensation
from hr_agent.modules.signatures import service as signatures

TODAY = date(2026, 11, 27)
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
EMPLOYEE, HR_MANAGER, HR_EXEC, OTHER = USERS["employee"], USERS["hr_manager"], USERS["hr_executive"], USERS["manager"]
LINE_MANAGER = "sumaiya.khan@meghnadigital.example"  # the employee's line manager in the seed
TABLES = ("hr.increment_holds", "hr.disciplinary_cases", "hr.discipline_policy", "hr.signature_requests", "hr.terminations", "hr.notifications", "approval.requests")
ALLEGATION = "Left the client site twice without telling anyone, on 18 and 20 November."
CHARGE = "On 18 and 20 November 2026 you left the client site during working hours without permission."


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def x(sql, **p):
    with get_engine().begin() as conn:
        conn.execute(text(sql), p)


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


def code_of(email):
    return q("select code from hr.employees e join hr.users u on u.employee_id=e.id where lower(u.email)=:e", e=email.lower())[0][0]


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    noon = clock.local(datetime(2026, 11, 27, 12, 0))
    monkeypatch.setattr(clock, "now", lambda: noon)
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in TABLES}
    yield
    for (k,) in q("select charge_storage_key from hr.disciplinary_cases where id > :i and charge_storage_key is not null", i=mx["hr.disciplinary_cases"]):
        storage.delete(k)
    with get_engine().begin() as c:
        c.execute(text("set local session_replication_role = replica"))
        c.execute(text("delete from hr.disciplinary_events where case_id > :i"), {"i": mx["hr.disciplinary_cases"]})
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


def charged_case(c):
    cid = call(c, discipline.report, ctx_of(LINE_MANAGER), code_of(EMPLOYEE), ALLEGATION)["id"]
    call(c, discipline.assign, ctx_of(HR_MANAGER), cid, code_of(HR_EXEC))
    call(c, discipline.charge, ctx_of(HR_EXEC), cid, CHARGE)
    return cid


def heard_case(c, monkeypatch):
    cid = charged_case(c)
    call(c, discipline.reply, ctx_of(EMPLOYEE), cid, "I was called to the head office both days; my manager knew.")
    at = datetime(2026, 12, 2, 11, 0)
    call(c, discipline.schedule_hearing, ctx_of(HR_EXEC), cid, at, "Meeting room 2, head office")
    later = clock.local(at) + timedelta(hours=2)
    monkeypatch.setattr(clock, "now", lambda: later)
    call(c, discipline.file_report, ctx_of(HR_EXEC), cid, "The visits to the head office are not on record; the charge is partly proven.")
    return cid


def test_a_line_manager_reports_only_a_direct_report_and_sees_only_open_or_closed(c):
    with pytest.raises(NotFound):
        call(c, discipline.report, ctx_of(OTHER), code_of(EMPLOYEE), ALLEGATION)  # not their report
    cid = call(c, discipline.report, ctx_of(LINE_MANAGER), code_of(EMPLOYEE), ALLEGATION)["id"]
    mine = call(c, discipline.my_reports, ctx_of(LINE_MANAGER))
    assert mine[0] == {**mine[0], "id": cid, "state": "open"} and set(mine[0]) == {"id", "employee_code", "employee_name", "created_at", "state"}
    for who in (LINE_MANAGER, EMPLOYEE, OTHER):  # none of them reads the file
        with pytest.raises((Forbidden, NotFound)):
            call(c, discipline.case, ctx_of(who), cid)
    with pytest.raises(NotFound):  # an HR executive not assigned sees nothing
        call(c, discipline.case, ctx_of(HR_EXEC), cid)
    assert cid not in [r["id"] for r in call(c, discipline.cases, ctx_of(HR_EXEC))]
    assert call(c, discipline.mine, ctx_of(EMPLOYEE)) == []  # nothing for the person until charged
    assert q("select allegation <> :a from hr.disciplinary_cases where id=:i", a=ALLEGATION, i=cid)[0][0]  # encrypted at rest
    body = q("select body from hr.notifications where ref=:r", r=f"discipline:{cid}")
    assert body and all("client site" not in b[0] for b in body)  # notices carry no details


def test_the_charge_reply_window_hearing_and_officer_access(c):
    hrm, hre, emp = ctx_of(HR_MANAGER), ctx_of(HR_EXEC), ctx_of(EMPLOYEE)
    cid = call(c, discipline.report, ctx_of(LINE_MANAGER), code_of(EMPLOYEE), ALLEGATION)["id"]
    with pytest.raises(Invalid):
        call(c, discipline.assign, hrm, cid, code_of(EMPLOYEE))  # the officer is an HR colleague
    own = call(c, discipline.open_case, hrm, code_of(OTHER), ALLEGATION)["id"]
    with pytest.raises(NotAllowed):  # whoever raised a case does not enquire into it
        call(c, discipline.assign, hrm, own, code_of(HR_MANAGER))
    with pytest.raises(Conflict):  # no officer yet
        call(c, discipline.charge, hrm, cid, CHARGE)
    call(c, discipline.assign, hrm, cid, code_of(HR_EXEC))
    assert [r["id"] for r in call(c, discipline.cases, hre)] == [cid]
    with pytest.raises(Invalid):  # below the policy's reply window
        call(c, discipline.charge, hre, cid, CHARGE, 3)
    out = call(c, discipline.charge, hre, cid, CHARGE)
    assert out["reply_due_on"] == (TODAY + timedelta(days=7)).isoformat()
    mine = call(c, discipline.mine, emp)
    assert len(mine) == 1 and mine[0]["charge_text"] == CHARGE and mine[0]["can_reply"] and "allegation" not in mine[0]
    data, _ = call(c, discipline.charge_file, emp, cid)
    assert data[:4] == b"%PDF" and signatures.sha256(data) == q("select document_sha256 from hr.signature_requests where id=:i", i=out["signature_id"])[0][0]
    with pytest.raises(Invalid):  # within the reply window and no reply yet
        call(c, discipline.schedule_hearing, hre, cid, datetime(2026, 12, 3, 10, 0), "Meeting room 2")
    with pytest.raises(Invalid):  # less notice than the policy asks
        call(c, discipline.schedule_hearing, hre, cid, datetime(2026, 11, 28, 10, 0), "Meeting room 2")
    call(c, discipline.reply, emp, cid, "I was called to the head office both days; my manager knew.")
    with pytest.raises(Conflict):
        call(c, discipline.reply, emp, cid, "A second reply is not taken by the system at all.")
    call(c, discipline.schedule_hearing, hre, cid, datetime(2026, 12, 1, 10, 0), "Meeting room 2")
    with pytest.raises(Conflict):  # the report comes after the hearing
        call(c, discipline.file_report, hre, cid, "Findings written before the hearing took place at all.")
    f = call(c, discipline.case, hre, cid)
    assert f["allegation"] == ALLEGATION and f["reply_text"].startswith("I was called") and f["status"] == "hearing"
    assert [e["step"] for e in f["events"]] == ["raised", "officer_assigned", "charged", "replied", "hearing_scheduled"]


def test_suspension_is_capped_by_policy_and_ends_with_the_case(c):
    hrm = ctx_of(HR_MANAGER)
    cid = charged_case(c)
    with pytest.raises(Forbidden):
        call(c, discipline.suspend, ctx_of(HR_EXEC), cid, TODAY, 5)  # the HR manager suspends
    with pytest.raises(Invalid):
        call(c, discipline.suspend, hrm, cid, TODAY, 61)
    call(c, discipline.set_policy, hrm, reply_days=10, hearing_notice_days=2, suspension_max_days=90, penalty_suspension_max_days=5, appeal_days=30, increment_hold_max_months=12)
    call(c, discipline.suspend, hrm, cid, TODAY, 61)
    assert call(c, discipline.cases, hrm)[0]["suspended"]
    with pytest.raises(Invalid):
        call(c, discipline.set_policy, hrm, reply_days=5, hearing_notice_days=2, suspension_max_days=90, penalty_suspension_max_days=5, appeal_days=30, increment_hold_max_months=12)  # the Labour Act's seven days
    call(c, discipline.close, hrm, cid, "The visits were approved by the head office after all.")
    r = q("select status, outcome, suspended_until from hr.disciplinary_cases where id=:i", i=cid)[0]
    assert r[0] == "closed" and r[1] == "no_action" and r[2] is None  # it had started today: removed
    assert q("select status from hr.signature_requests where kind='charge' and subject_id=:i", i=cid)[0][0] == "cancelled"
    assert call(c, discipline.mine, ctx_of(EMPLOYEE))[0]["outcome"] == "no_action"


def test_the_decision_after_the_report_and_who_may_decide(c, monkeypatch):
    hrm = ctx_of(HR_MANAGER)
    cid = heard_case(c, monkeypatch)
    with pytest.raises(Forbidden):
        call(c, discipline.decide, ctx_of(HR_EXEC), cid, "warning", "The charge is partly proven by the enquiry report.")
    with pytest.raises(Invalid):
        call(c, discipline.decide, hrm, cid, "suspension", "The charge is partly proven by the enquiry report.", None, 9)
    call(c, discipline.decide, hrm, cid, "suspension", "The charge is partly proven by the enquiry report.", None, 3)
    mine = call(c, discipline.mine, ctx_of(EMPLOYEE))[0]
    assert mine["status"] == "closed" and mine["outcome"] == "suspension" and "3 days" in mine["outcome_note"]
    with pytest.raises(Conflict):
        call(c, discipline.decide, hrm, cid, "warning", "The charge is partly proven by the enquiry report.")


def test_a_dismissal_goes_to_another_hr_manager_through_the_termination_approval(c, monkeypatch):
    hrm = ctx_of(HR_MANAGER)
    cid = heard_case(c, monkeypatch)
    with pytest.raises(Invalid):  # only one HR manager: nobody else can approve
        call(c, discipline.decide, hrm, cid, "dismissal", "Repeated absence from the client site is proven.", TODAY + timedelta(days=5))
    role = q("select role from hr.users where lower(email)=:e", e=OTHER)[0][0]
    x("update hr.users set role='hr_manager' where lower(email)=:e", e=OTHER)
    try:
        out = call(c, discipline.decide, hrm, cid, "dismissal", "Repeated absence from the client site is proven.", TODAY + timedelta(days=5))
        t = q("select status, reason, requested_by_id, details from hr.terminations where id=:i", i=out["termination_id"])[0]
        assert t[:3] == ("forwarded", "misconduct", hrm.employee_id) and "client site" not in t[3]
        with pytest.raises(NotAllowed):  # the decider cannot approve it
            call(c, approvals.decide, hrm, out["approval_id"], "approve")
        seen = next(a for a in call(c, approvals.list_pending, ctx_of(OTHER), for_agent=True) if a["id"] == out["approval_id"])
        assert "case" not in str(seen).lower()  # the assistant does not learn it came from a disciplinary case
        assert call(c, approvals.decide, ctx_of(OTHER), out["approval_id"], "reject", "Not this time.") == "rejected"
        assert call(c, discipline.case, hrm, cid)["termination_status"] == "rejected"
        out2 = call(c, discipline.decide, hrm, cid, "warning", "A final written warning instead of dismissal.")  # decided again
        assert out2["outcome"] == "warning"
    finally:
        x("update hr.users set role=:r where lower(email)=:e", r=role, e=OTHER)


def test_the_person_signs_for_receipt_and_http_access(c):
    cid = charged_case(c)
    emp = hdr(c, EMPLOYEE)
    assert c.get(f"/api/v1/discipline/cases/{cid}", headers=emp).status_code in (403, 404)
    assert c.get(f"/api/v1/discipline/cases/{cid}", headers=hdr(c, HR_MANAGER)).headers["cache-control"] == "no-store"
    mine = c.get("/api/v1/discipline/me", headers=emp).json()
    rid = mine[0]["charge_signature_id"]
    assert c.post(f"/api/v1/signatures/{rid}/code", headers=emp).status_code == 200
    body = q("select body from hr.notifications where ref=:r and title='Your signing code' order by id desc limit 1", r=f"signature:{rid}")[0][0]
    name = q("select full_name from hr.employees where code=:c", c=code_of(EMPLOYEE))[0][0]
    ok = c.post(f"/api/v1/signatures/{rid}/sign", headers=emp, json={"full_name": name, "code": re.search(r"\d{6}", body).group(0)})
    assert ok.status_code == 200
    assert call(c, discipline.case, ctx_of(HR_MANAGER), cid)["charge_received_at"]
    assert c.get(f"/api/v1/discipline/cases/{cid}/notice", headers=hdr(c, OTHER)).status_code in (403, 404)
    assert c.post(f"/api/v1/discipline/me/{cid}/reply", headers=hdr(c, OTHER), json={"reply_text": "Someone else trying to reply here."}).status_code == 404


def test_the_assistant_has_no_tool_for_cases_letters_or_signing():
    assert not any(Path(f"src/hr_agent/modules/{m}/tools.py").exists() for m in ("discipline", "letters", "signatures"))
    agents = " ".join(p.read_text() for p in Path("src/hr_agent/agents").rglob("*.py"))
    assert not re.search(r"modules\.(discipline|letters|signatures)\b", agents)


PAYROLL = USERS["payroll_officer"]


@pytest.fixture
def second_hr_manager():
    """The seed has one HR manager; appeals and demotions need another who took no part."""
    role = q("select role from hr.users where lower(email)=:e", e=OTHER)[0][0]
    x("update hr.users set role='hr_manager' where lower(email)=:e", e=OTHER)
    yield ctx_of(OTHER)
    x("update hr.users set role=:r where lower(email)=:e", r=role, e=OTHER)


def test_a_withheld_increment_blocks_pay_rises_until_an_appeal_overturns_it(c, monkeypatch, second_hr_manager):
    hrm, emp = ctx_of(HR_MANAGER), ctx_of(EMPLOYEE)
    cid = heard_case(c, monkeypatch)
    with pytest.raises(Invalid):
        call(c, discipline.decide, hrm, cid, "withheld_increment", "The charge is partly proven by the enquiry report.", hold_months=13)
    call(c, discipline.decide, hrm, cid, "withheld_increment", "The charge is partly proven by the enquiry report.", hold_months=3)
    with pytest.raises(Invalid, match="withheld"):
        call(c, compensation.propose_revision, ctx_of(PAYROLL), code_of(EMPLOYEE), 95000, date(2027, 1, 1), "annual increment")
    mine = call(c, discipline.mine, emp)[0]
    assert mine["outcome"] == "withheld_increment" and mine["can_appeal"] and "Increment withheld until 2027-02-26" in mine["outcome_note"]
    call(c, discipline.appeal, emp, cid, "I was on approved duty at the head office; my team lead can confirm it.")
    with pytest.raises(Conflict):
        call(c, discipline.appeal, emp, cid, "A second appeal is not taken by the system at all.")
    with pytest.raises(NotAllowed):  # the decider does not hear the appeal
        call(c, discipline.decide_appeal, hrm, cid, "overturned", "The head office confirmed the visits were approved.")
    assert call(c, discipline.case, second_hr_manager, cid)["can_hear_appeal"]
    out = call(c, discipline.decide_appeal, second_hr_manager, cid, "overturned", "The head office confirmed the visits were approved.")
    assert out["outcome"] == "no_action" and out["manual_step"] is None
    assert call(c, compensation.propose_revision, ctx_of(PAYROLL), code_of(EMPLOYEE), 95000, date(2027, 1, 1), "annual increment")["submitted"]
    mine = call(c, discipline.mine, emp)[0]
    assert mine["appeal_outcome"] == "overturned" and mine["outcome"] == "no_action" and not mine["can_appeal"]
    assert mine["outcome_note"].endswith("Changed on appeal to no action: the decision above no longer applies.")


def test_the_appeal_window_closes(c, monkeypatch):
    cid = heard_case(c, monkeypatch)
    call(c, discipline.decide, ctx_of(HR_MANAGER), cid, "warning", "The charge is partly proven by the enquiry report.")
    monkeypatch.setattr(clock, "today", lambda: TODAY + timedelta(days=31))
    with pytest.raises(Conflict, match="window"):
        call(c, discipline.appeal, ctx_of(EMPLOYEE), cid, "I was on approved duty at the head office; my team lead can confirm it.")


DEMOTED = "EMP-032"  # a Senior Software Engineer paid inside the Software Engineer band


def test_a_demotion_is_approved_by_another_hr_manager_then_changes_designation_and_pay(c, monkeypatch, second_hr_manager):
    hrm, hre = ctx_of(HR_MANAGER), ctx_of(HR_EXEC)
    eid = q("select id from hr.employees where code=:c", c=DEMOTED)[0][0]
    pay = q("select basic, house_rent, medical, conveyance, gross, effective_from from hr.salary_structures where employee_id=:e", e=eid)[0]
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in ("hr.assignments", "hr.salary_history", "hr.employment_history")}
    cur = q("select id, valid_to from hr.assignments where employee_id=:e order by valid_from desc limit 1", e=eid)[0]
    try:
        cid = call(c, discipline.open_case, hrm, DEMOTED, "Shared the client's test credentials in a public chat group on 19 November.")["id"]
        call(c, discipline.assign, hrm, cid, code_of(HR_EXEC))
        call(c, discipline.charge, hre, cid, "On 19 November 2026 you shared the client's test credentials in a public chat group.")
        call(c, discipline.schedule_hearing, hre, cid, datetime(2026, 12, 5, 11, 0), "Meeting room 2, head office")
        later = clock.local(datetime(2026, 12, 5, 13, 0))
        monkeypatch.setattr(clock, "now", lambda: later)
        call(c, discipline.file_report, hre, cid, "The credentials were shared; they were rotated within an hour. The charge is proven.")
        note = "The charge is proven; a demotion by one level."
        for bad in ({"new_designation": "AI Engineer", "new_gross": 100000, "effective_date": date(2027, 1, 1)},  # not lower
                    {"new_designation": "Software Engineer", "new_gross": 120000, "effective_date": date(2027, 1, 1)},  # outside the band / a rise
                    {"new_designation": "Software Engineer", "new_gross": 100000, "effective_date": date(2027, 1, 15)}):  # not the 1st
            with pytest.raises(Invalid):
                call(c, discipline.decide, hrm, cid, "demotion", note + " Details follow in the letter.", **bad)
        out = call(c, discipline.decide, hrm, cid, "demotion", note + " Details follow in the letter.", new_designation="Software Engineer",
                   new_gross=100000, effective_date=date(2027, 1, 1))
        assert out["approval_id"] not in [a["id"] for a in call(c, approvals.list_pending, second_hr_manager, for_agent=True)]  # never shown to the assistant
        with pytest.raises(NotAllowed):
            call(c, approvals.decide, hrm, out["approval_id"], "approve")
        assert call(c, approvals.decide, second_hr_manager, out["approval_id"], "approve") == "approved"
        assert q("select new_gross, reason from hr.salary_history where employee_id=:e order by id desc limit 1", e=eid)[0] == (100000, f"Demotion (disciplinary case {cid})")
        assert q("select g.title from hr.assignments a join hr.designations g on g.id=a.designation_id where a.employee_id=:e and a.valid_from='2027-01-01'", e=eid)[0][0] == "Software Engineer"
        assert "demotion_applied" in [e["step"] for e in call(c, discipline.case, hrm, cid)["events"]]
    finally:
        x("delete from hr.assignments where employee_id=:e and id > :i", e=eid, i=mx["hr.assignments"])
        x("update hr.assignments set valid_to=:v where id=:i", v=cur[1], i=cur[0])
        x("delete from hr.salary_history where employee_id=:e and id > :i", e=eid, i=mx["hr.salary_history"])
        x("delete from hr.employment_history where employee_id=:e and id > :i", e=eid, i=mx["hr.employment_history"])
        x("update hr.salary_structures set basic=:b, house_rent=:h, medical=:m, conveyance=:c, gross=:g, effective_from=:f where employee_id=:e",
          b=pay[0], h=pay[1], m=pay[2], c=pay[3], g=pay[4], f=pay[5], e=eid)


def test_a_dismissal_under_appeal_waits_and_a_reduced_outcome_withdraws_it(c, monkeypatch, second_hr_manager):
    hrm, emp = ctx_of(HR_MANAGER), ctx_of(EMPLOYEE)
    cid = heard_case(c, monkeypatch)
    out = call(c, discipline.decide, hrm, cid, "dismissal", "Repeated absence from the client site is proven.", TODAY + timedelta(days=5))
    call(c, discipline.appeal, emp, cid, "This is the first time; I ask for a lighter penalty given my record.")
    with pytest.raises(Conflict, match="appeal"):
        call(c, approvals.decide, second_hr_manager, out["approval_id"], "approve")
    with pytest.raises(Invalid):  # an appeal never makes it heavier or picks something that is not lighter
        call(c, discipline.decide_appeal, second_hr_manager, cid, "reduced", "A lighter penalty fits a first offence.", "suspension")
    call(c, discipline.decide_appeal, second_hr_manager, cid, "reduced", "A lighter penalty fits a first offence.", "censure")
    assert q("select status from approval.requests where id=:i", i=out["approval_id"])[0][0] == "cancelled"
    assert q("select status from hr.terminations where id=:i", i=out["termination_id"])[0][0] == "rejected"
    assert call(c, discipline.mine, emp)[0]["outcome"] == "censure"


def test_hr_lists_signature_records_but_executives_never_see_notice_receipts(c):
    cid = charged_case(c)
    rid = q("select charge_signature_id from hr.disciplinary_cases where id=:i", i=cid)[0][0]
    assert rid in [r["id"] for r in call(c, signatures.listing, ctx_of(HR_MANAGER), kind="charge")]
    assert rid not in [r["id"] for r in call(c, signatures.listing, ctx_of(HR_EXEC))]
    with pytest.raises(NotFound):
        call(c, signatures.evidence, ctx_of(HR_EXEC), rid)
    with pytest.raises(Forbidden):
        call(c, signatures.listing, ctx_of(EMPLOYEE))
