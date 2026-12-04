"""Phase R: offers (terms, approval, letter, the candidate's answer), hire to employee, the public careers page, interview reminders and no-shows."""
import base64
import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, mail, storage
from hr_agent.core.config import settings
from hr_agent.core.db import get_admin_engine as get_engine
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.main import create_app
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.interviews import service as interviews
from hr_agent.modules.recruitment import careers, offers
from hr_agent.modules.recruitment import service as recruitment
from hr_agent.modules.recruitment import tasks as rtasks

USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
HR, HRM = USERS["hr_executive"], USERS["hr_manager"]
TODAY = date(2026, 11, 27)
CREATED = ["hr.offers", "hr.career_applications", "approval.requests", "hr.salary_history", "hr.salary_structures", "hr.notifications", "hr.ai_interviews", "hr.applications",
           "hr.candidates", "hr.employees", "audit.events"]
CV = Path("data/documents/cvs/CAND-001_Zahir_Siddique.pdf").read_bytes()  # fake seed CV


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.test")
    monkeypatch.setattr(settings, "MAIL_FROM", "HR <hr@example.test>")
    sent_mail, queued = [], {"offer": [], "career": []}
    monkeypatch.setattr(mail, "send", lambda to, subject, body: sent_mail.append((to, subject, body)))
    monkeypatch.setattr(rtasks.send_offer_task, "apply_async", lambda args, countdown=0: queued["offer"].append(args[0]))
    monkeypatch.setattr(rtasks.send_career_confirmation_task, "delay", lambda i: queued["career"].append(i))
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in CREATED}
    statuses = q("select id, status from hr.applications")
    files = set(Path(settings.STORAGE_DIR).rglob("*"))
    yield sent_mail, queued
    with get_engine().begin() as conn:
        conn.execute(text("set local session_replication_role = replica"))
        for t in CREATED:
            conn.execute(text(f"delete from {t} where id > :i"), {"i": mx[t]})
        for i, st in statuses:
            conn.execute(text("update hr.applications set status=:s where id=:i and status<>:s"), {"s": st, "i": i})
    for f in set(Path(settings.STORAGE_DIR).rglob("*")) - files:
        if f.is_file():
            f.unlink()


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def an_interview_application() -> tuple[str, int, tuple]:
    """A shortlisted seed application moved to 'interview', with a designation of its vacancy's department (id, band min, band max)."""
    app_id, dept = q("select a.id, v.department_id from hr.applications a join hr.job_vacancies v on v.id=a.vacancy_id where a.status='shortlisted' order by a.id limit 1")[0]
    with get_engine().begin() as conn:
        conn.execute(text("update hr.applications set status='interview' where id=:i"), {"i": app_id})
    d = q("select id, gross_min, gross_max from hr.designations where department_id=:d order by level limit 1", d=dept)[0]
    return f"APP-{app_id:04d}", app_id, d


def start_day() -> date:
    off = {r[0] for r in q("select holiday_date from hr.holidays")}
    d = TODAY + timedelta(days=14)
    while d.weekday() in clock.WEEKLY_OFF or d in off:
        d += timedelta(days=1)
    return d


def terms(d, gross=None, start=None, months=3) -> dict:
    return {"designation_id": d[0], "monthly_gross": gross or d[1], "start_date": start or start_day(), "probation_months": months}


def approved_offer(c, sandbox) -> tuple[str, int, int]:
    ref, app_id, d = an_interview_application()
    out = call(c, recruitment.propose_decision, ctx_of(HR), ref, "offer", "Strong, relevant answers in both interviews.", terms(d))
    call(c, approvals.decide, ctx_of(HRM), out["approval_id"], "approve")
    oid = sandbox[1]["offer"][-1]
    return ref, app_id, oid


def code_of(oid: int) -> str:
    return offers.make_code(oid, q("select link_nonce from hr.offers where id=:i", i=oid)[0][0])


# ---- offers --------------------------------------------------------------------------------------
def test_an_offer_needs_terms_within_the_designation_band_and_a_start_after_the_answer_period(c):
    ref, _, d = an_interview_application()
    with pytest.raises(Invalid, match="terms"):
        call(c, recruitment.propose_decision, ctx_of(HR), ref, "offer", "Good fit for the role.")  # what the assistant's tool sends
    with pytest.raises(Invalid, match="band"):
        call(c, recruitment.propose_decision, ctx_of(HR), ref, "offer", "Good fit for the role.", terms(d, gross=d[2] + 1))
    with pytest.raises(Invalid, match="answer period"):
        call(c, recruitment.propose_decision, ctx_of(HR), ref, "offer", "Good fit for the role.", terms(d, start=TODAY + timedelta(days=3)))
    out = call(c, recruitment.propose_decision, ctx_of(HR), ref, "offer", "Good fit for the role.", terms(d))
    payload = q("select payload from approval.requests where id=:i", i=out["approval_id"])[0][0]
    assert payload["terms"]["monthly_gross"] == d[1] and payload["terms"]["start_date"] == start_day().isoformat()


def test_an_approved_offer_is_written_emailed_with_a_personal_link_and_the_stored_letter_has_no_link(c, sandbox):
    sent_mail, _ = sandbox
    ref, app_id, oid = approved_offer(c, sandbox)
    assert q("select status from hr.applications where id=:i", i=app_id)[0][0] == "offered"
    letter, status = q("select letter, status from hr.offers where id=:i", i=oid)[0]
    assert status == "approved" and offers.LINK_PLACEHOLDER in letter and "/offer/" not in letter
    call(c, offers.send, oid)
    call(c, offers.send, oid)  # a repeated delivery sends one email
    assert len(sent_mail) == 1 and f"/offer/{code_of(oid)}" in sent_mail[0][2] and "BDT" in sent_mail[0][2]
    assert q("select status from hr.offers where id=:i", i=oid)[0][0] == "sent"


def test_the_candidate_accepts_once_and_hr_is_told(c, sandbox):
    ref, app_id, oid = approved_offer(c, sandbox)
    call(c, offers.send, oid)
    code = code_of(oid)
    info = call(c, offers.info, code)
    assert info["state"] == "open" and "BDT" in info["letter"]
    with pytest.raises(NotFound):
        call(c, offers.info, f"{oid}.wrong-code-0000000000")
    assert call(c, offers.respond, code, True) == {"state": "accepted"}
    with pytest.raises(Conflict, match="already accepted"):
        call(c, offers.respond, code, False)
    assert q("select count(*) from hr.notifications where title='Offer accepted' and ref=:r", r=ref)[0][0] >= 1


def test_a_declined_offer_marks_the_application_declined(c, sandbox):
    _, app_id, oid = approved_offer(c, sandbox)
    call(c, offers.send, oid)
    call(c, offers.respond, code_of(oid), False)
    assert q("select status from hr.applications where id=:i", i=app_id)[0][0] == "declined"


def test_hr_can_withdraw_an_open_offer_and_the_application_goes_back(c, sandbox):
    ref, app_id, oid = approved_offer(c, sandbox)
    call(c, offers.send, oid)
    call(c, offers.withdraw, ctx_of(HR), app_id, "Role put on hold by the department.")
    assert q("select status from hr.offers where id=:i", i=oid)[0][0] == "withdrawn"
    assert q("select status from hr.applications where id=:i", i=app_id)[0][0] == "interview"
    assert call(c, offers.info, code_of(oid))["state"] == "closed"


def test_an_accepted_offer_becomes_an_employee_with_the_approved_pay_in_one_step(c, sandbox):
    ref, app_id, oid = approved_offer(c, sandbox)
    call(c, offers.send, oid)
    call(c, offers.respond, code_of(oid), True)
    data = {"email": "new.hire.r@meghnadigital.example", "phone": None, "gender": "female", "date_of_birth": date(1998, 5, 4), "shift_id": None,
            "work_location": "Dhaka HQ", "employment_type": "permanent", "contract_end": None, "nid_number": None, "tin_number": None, "bank_account": None}
    out = call(c, offers.hire, ctx_of(HR), app_id, data)
    gross, start = q("select monthly_gross, start_date from hr.offers where id=:i", i=oid)[0]
    emp = q("select id, status, join_date, probation_end from hr.employees where code=:c", c=out["employee_code"])[0]
    assert emp[1] == "onboarding" and emp[2] == start and emp[3] == offers.add_months(start, 3) - timedelta(days=1)
    assert q("select new_gross, effective_date from hr.salary_history where employee_id=:e", e=emp[0]) == [(gross, start)]
    assert q("select gross, effective_from from hr.salary_structures where employee_id=:e", e=emp[0]) == [(gross, start)]
    assert q("select status from hr.applications where id=:i", i=app_id)[0][0] == "hired"
    with pytest.raises(Conflict):
        call(c, offers.hire, ctx_of(HR), app_id, data | {"email": "other@meghnadigital.example"})


def test_only_an_accepted_offer_can_be_hired(c, sandbox):
    _, app_id, oid = approved_offer(c, sandbox)
    with pytest.raises(Conflict, match="accepted"):
        call(c, offers.hire, ctx_of(HR), app_id, {"email": "x@meghnadigital.example", "gender": "male", "date_of_birth": date(1990, 1, 1),
                                                  "work_location": "Dhaka", "employment_type": "permanent"})


def test_the_offer_with_its_pay_is_for_hr_only(c, sandbox):
    from hr_agent.core.rbac import Forbidden
    _, app_id, _ = approved_offer(c, sandbox)
    assert call(c, offers.view, ctx_of(HR), app_id)["status"] == "approved"
    with pytest.raises(Forbidden):
        call(c, offers.view, ctx_of(USERS["manager"]), app_id)


# ---- careers page --------------------------------------------------------------------------------
def apply_body(**over) -> dict:
    vac = q("select code from hr.job_vacancies where status='open' order by code limit 1")[0][0]
    return {"vacancy_code": vac, "full_name": "Test Applicant", "email": "applicant.r@example.test", "phone": "01700000001", "consent": True, "website": ""} | over


def test_the_careers_page_is_closed_unless_switched_on(c, monkeypatch):
    monkeypatch.setattr(settings, "CAREERS_ENABLED", False)
    assert c.get("/api/v1/careers/vacancies").status_code == 503


def test_open_vacancies_are_listed_without_pay(c, monkeypatch):
    monkeypatch.setattr(settings, "CAREERS_ENABLED", True)
    rows = c.get("/api/v1/careers/vacancies").json()
    assert rows and all("salary_min" not in r and "salary_max" not in r for r in rows)


def test_an_application_waits_for_email_confirmation_then_reaches_hr(c, sandbox, monkeypatch):
    monkeypatch.setattr(settings, "CAREERS_ENABLED", True)
    body = apply_body()
    r = c.post("/api/v1/careers/apply", json=body | {"cv": base64.b64encode(CV).decode()})
    assert r.status_code == 202 and r.json()["status"] == "check_email"
    rid = q("select id, status from hr.career_applications where email=:e", e=body["email"])[0]
    assert rid[1] == "pending" and sandbox[1]["career"] == [rid[0]]
    assert q("select count(*) from hr.candidates where email=:e", e=body["email"])[0][0] == 0  # HR sees nothing yet
    call(c, careers.send_confirmation, rid[0])
    link = sandbox[0][-1][2].split("/careers/confirm/")[1].split()[0]
    assert c.post("/api/v1/careers/confirm", json={"code": link}).json()["state"] == "confirmed"
    assert c.post("/api/v1/careers/confirm", json={"code": link}).json()["state"] == "confirmed"  # twice: one application
    assert q("select count(*) from hr.applications a join hr.candidates c on c.id=a.candidate_id where c.email=:e", e=body["email"])[0][0] == 1


def test_bots_repeats_and_bad_files_get_nothing_stored(c, sandbox, monkeypatch):
    monkeypatch.setattr(settings, "CAREERS_ENABLED", True)
    cv = base64.b64encode(CV).decode()
    before = q("select count(*) from hr.career_applications")[0][0]
    assert c.post("/api/v1/careers/apply", json=apply_body(website="http://spam.example") | {"cv": cv}).status_code == 202  # hidden field filled
    assert q("select count(*) from hr.career_applications")[0][0] == before
    c.post("/api/v1/careers/apply", json=apply_body() | {"cv": cv})
    again = c.post("/api/v1/careers/apply", json=apply_body() | {"cv": cv})
    assert again.json() == careers.ACCEPTED and q("select count(*) from hr.career_applications")[0][0] == before + 1  # same answer, no second row
    bad = c.post("/api/v1/careers/apply", json=apply_body(email="other.r@example.test") | {"cv": base64.b64encode(b"not a cv").decode()})
    assert bad.status_code == 422
    assert c.post("/api/v1/careers/apply", json=apply_body(email="third.r@example.test", consent=False) | {"cv": cv}).status_code == 422


def test_unconfirmed_applications_are_deleted_with_their_cv(c, sandbox, monkeypatch):
    monkeypatch.setattr(settings, "CAREERS_ENABLED", True)
    c.post("/api/v1/careers/apply", json=apply_body(email="late.r@example.test") | {"cv": base64.b64encode(CV).decode()})
    rid, f = q("select id, cv_file from hr.career_applications where email='late.r@example.test'")[0]
    key = f.removeprefix("storage:").rsplit(".", 1)[0]
    with get_engine().begin() as conn:
        conn.execute(text("update hr.career_applications set created_at=:t where id=:i"), {"t": clock.now() - timedelta(hours=settings.CAREERS_CONFIRM_HOURS + 1), "i": rid})
    assert call(c, careers.purge_unconfirmed) >= 1
    assert not q("select 1 from hr.career_applications where id=:i", i=rid)
    with pytest.raises(Exception):
        storage.get(key)


# ---- interview reminders and no-shows ------------------------------------------------------------
def booked_interview(when: datetime, status="invited") -> int:
    app_id = q("select id from hr.applications where status='shortlisted' order by id limit 1")[0][0]
    hr = ctx_of(HR)
    with get_engine().begin() as conn:
        return conn.execute(text(
            "insert into hr.ai_interviews (application_id, scheduled_at, duration_minutes, status, link_nonce, questions, invite_status, invite_attempts, created_by_id, created_at) "
            "values (:a,:t,10,:s,'abcdef0123456789',cast('[]' as json),'sent',1,:c,:n) returning id"),
            {"a": app_id, "t": when, "s": status, "c": hr.employee_id, "n": clock.now()}).scalar_one()


def test_a_reminder_goes_once_about_a_day_before(c, sandbox):
    soon = booked_interview(clock.now() + timedelta(hours=20))
    later = booked_interview(clock.now() + timedelta(days=3))
    assert call(c, interviews.send_reminders) >= 1
    assert call(c, interviews.send_reminders) == 0  # once
    assert q("select reminder_sent_at is not null from hr.ai_interviews where id=:i", i=soon)[0][0]
    assert not q("select reminder_sent_at is not null from hr.ai_interviews where id=:i", i=later)[0][0]
    assert any("Reminder" in s for _, s, _ in sandbox[0])


def test_a_missed_interview_becomes_a_no_show_and_hr_is_told(c, sandbox):
    missed = booked_interview(clock.now() - interviews.CLOSES_AFTER - timedelta(minutes=5))
    running = booked_interview(clock.now() - timedelta(minutes=5), status="in_progress")
    assert call(c, interviews.mark_no_shows) >= 1
    assert q("select status from hr.ai_interviews where id=:i", i=missed)[0][0] == "no_show"
    assert q("select status from hr.ai_interviews where id=:i", i=running)[0][0] == "in_progress"
    assert q("select count(*) from hr.notifications where title='AI interview: no-show'")[0][0] >= 1
