"""HRIS phase H4: vacancies, adding candidates with an encrypted CV, the blind pipeline board, the candidate page, interviews and feedback."""
import base64
import json
from datetime import date, datetime, timedelta

import pymupdf  # already used by the CV parser
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.core.config import settings
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.main import create_app
from hr_agent.modules.recruitment import pipeline
from test_api import USERS, login, sql


def write(q, **p):
    with get_engine().begin() as c:
        return c.execute(text(q), p).rowcount


def code_of(role):
    return sql("select e.code from hr.employees e join hr.users u on u.employee_id=e.id where lower(u.email)=lower(:e)", e=USERS[role])[0][0]


def a_cv() -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Test Applicant\nPython developer with 6 years of experience.\nSkills: python, fastapi, postgresql, docker", fontsize=11)
    return doc.tobytes()


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as client:
        yield client


@pytest.fixture
def vacancy(c, tmp_path, monkeypatch):
    """An open test vacancy whose hiring manager is the test manager, removed with everything hung on it."""
    monkeypatch.setattr(settings, "STORAGE_DIR", str(tmp_path))
    dept = sql("select code from hr.departments order by id limit 1")[0][0]
    body = {"title": "Test Backend Engineer", "department_code": dept, "hiring_manager_code": code_of("manager"), "openings": 1,
            "required_skills": ["python", "FastAPI", "kubernetes"], "min_experience_years": 3, "salary_min": 80000, "salary_max": 120000}
    r = c.post("/api/v1/vacancies", headers=login(c, "hr_executive"), json=body)
    assert r.status_code == 201, r.text
    code = r.json()["code"]
    yield code, body
    vid = sql("select id from hr.job_vacancies where code=:c", c=code)[0][0]
    apps = [x[0] for x in sql("select id from hr.applications where vacancy_id=:v", v=vid)]
    cands = [x[0] for x in sql("select candidate_id from hr.applications where vacancy_id=:v", v=vid)]
    for a in apps:
        write("delete from approval.requests where type='application_decision' and (payload->>'application_id')::int=:a", a=a)
        write("delete from hr.interviews where application_id=:a", a=a)
    write("delete from hr.applications where vacancy_id=:v", v=vid)
    for cid in cands:
        write("delete from hr.candidates where id=:c and not exists (select 1 from hr.applications where candidate_id=:c)", c=cid)
    write("delete from hr.job_vacancies where id=:v", v=vid)


def add(c, h, code, email="test.applicant@mail.example", cv=None):
    body = {"full_name": "Test Applicant", "email": email, "phone": "+88001000777777", "source": "referral",
            "cv": base64.b64encode(cv if cv is not None else a_cv()).decode()}
    return c.post(f"/api/v1/vacancies/{code}/applications", headers=h, json=body)


def test_vacancies_are_opened_by_hr_and_seen_by_their_hiring_manager_without_pay(c, vacancy):
    code, body = vacancy
    assert c.post("/api/v1/vacancies", headers=login(c, "employee"), json=body).status_code == 403
    as_hr = c.get(f"/api/v1/vacancies/{code}", headers=login(c, "hr_manager")).json()
    assert as_hr["salary_max"] == 120000 and as_hr["required_skills"] == ["FastAPI", "Kubernetes", "Python"]  # typed in any case, stored as the skills list names
    assert c.post("/api/v1/vacancies", headers=login(c, "hr_executive"), json={**body, "required_skills": ["Telepathy"]}).status_code == 422
    assert c.post("/api/v1/vacancies", headers=login(c, "hr_executive"), json={**body, "hiring_manager_code": code_of("employee")}).status_code == 422  # cannot see vacancies
    as_mgr = c.get(f"/api/v1/vacancies/{code}", headers=login(c, "manager")).json()
    assert as_mgr["title"] == "Test Backend Engineer" and "salary_min" not in as_mgr
    assert code in {v["code"] for v in c.get("/api/v1/vacancies", headers=login(c, "manager")).json()}
    assert c.get(f"/api/v1/vacancies/{code}", headers=login(c, "employee")).status_code == 403


def test_a_candidate_is_added_with_an_encrypted_cv_and_screened_from_it(c, vacancy, tmp_path):
    code, _ = vacancy
    hr = login(c, "hr_executive")
    r = add(c, hr, code)
    assert r.status_code == 201, r.text
    ref = r.json()["application_ref"]
    assert add(c, hr, code).status_code == 409  # same person, same vacancy
    assert add(c, hr, code, email="other@mail.example", cv=b"just text, not a CV").status_code == 422
    stored = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert len(stored) == 1 and b"%PDF" not in stored[0].read_bytes()  # encrypted at rest
    aid = int(ref.split("-")[1])
    out = pipeline.screen_application(aid)  # the Celery task body, reading the CV through a temporary decrypted copy
    assert out["score"] is not None and "unreadable_cv" not in out["flags"]
    skills = json.loads(json.dumps(sql("select extracted from hr.applications where id=:i", i=aid)[0][0]))["skills"]
    assert {"Python", "FastAPI"} <= set(skills)
    board = c.get(f"/api/v1/vacancies/{code}", headers=hr).json()["board"]
    assert [x["application_ref"] for x in board["applied"]] == [ref]
    assert "Test Applicant" not in json.dumps(board) and "mail.example" not in json.dumps(board)  # the board is blind


def test_the_candidate_page_and_cv_are_for_hr_and_the_hiring_manager_and_are_audited(c, vacancy):
    code, _ = vacancy
    ref = add(c, login(c, "hr_executive"), code).json()["application_ref"]
    who = c.get(f"/api/v1/applications/{ref}/candidate", headers=login(c, "manager")).json()
    assert who["full_name"] == "Test Applicant" and who["has_cv"] is True
    assert c.get(f"/api/v1/applications/{ref}/candidate", headers=login(c, "employee")).status_code == 403
    cv = c.get(f"/api/v1/applications/{ref}/cv", headers=login(c, "hr_manager"))
    assert cv.status_code == 200 and cv.content.startswith(b"%PDF") and cv.headers["cache-control"] == "no-store"
    assert sql("select count(*) from audit.events where action in ('recruit.view_candidate','recruit.download_cv') and target=:t", t=ref)[0][0] == 2


def test_interview_feedback_only_after_it_happened_and_decisions_wait_for_approval(c, vacancy):
    code, _ = vacancy
    hr = login(c, "hr_executive")
    ref = add(c, hr, code).json()["application_ref"]
    aid = int(ref.split("-")[1])
    assert c.post(f"/api/v1/applications/{ref}/shortlist", headers=hr, json={"shortlisted": True}).status_code == 200
    start = datetime.now() + timedelta(days=1)
    while start.weekday() in (4, 5) or sql("select 1 from hr.holidays where holiday_date=:d", d=start.date()):
        start += timedelta(days=1)
    booked = c.post(f"/api/v1/applications/{ref}/interviews", headers=hr, json={"start": start.replace(hour=11, minute=0).isoformat(), "mode": "online"})
    assert booked.status_code == 201, booked.text
    iid = booked.json()["interview_id"]
    mine = c.get("/api/v1/hiring/interviews/mine", headers=login(c, "manager")).json()
    assert any(i["id"] == iid for i in mine)  # the hiring manager is the interviewer
    fb = {"rating": 4, "feedback": "Clear on API design and testing."}
    assert c.post(f"/api/v1/hiring/interviews/{iid}/feedback", headers=login(c, "manager"), json=fb).status_code == 422  # not yet happened
    write("update hr.interviews set scheduled_at=now() - interval '1 hour' where id=:i", i=iid)
    assert c.post(f"/api/v1/hiring/interviews/{iid}/feedback", headers=login(c, "employee"), json=fb).status_code == 404  # not their interview
    assert c.post(f"/api/v1/hiring/interviews/{iid}/feedback", headers=login(c, "manager"), json=fb).json()["status"] == "completed"
    assert c.post(f"/api/v1/hiring/interviews/{iid}/feedback", headers=login(c, "manager"), json=fb).status_code == 409  # recorded once
    assert c.get("/api/v1/hiring/interviews/mine", headers=login(c, "employee")).status_code == 403
    no_terms = c.post(f"/api/v1/applications/{ref}/decision", headers=hr, json={"decision": "offer", "reason": "Strong interview, meets all requirements"})
    assert no_terms.status_code == 422  # an offer carries its pay and start date
    dg = sql("select d.id, d.gross_min from hr.designations d join hr.job_vacancies v on v.department_id=d.department_id where v.code=:c order by d.level limit 1", c=code)[0]
    day = date.today() + timedelta(days=14)
    while day.weekday() in (4, 5) or sql("select 1 from hr.holidays where holiday_date=:d", d=day):
        day += timedelta(days=1)
    terms = {"designation_id": dg[0], "monthly_gross": dg[1], "start_date": day.isoformat(), "probation_months": 3}
    d = c.post(f"/api/v1/applications/{ref}/decision", headers=hr, json={"decision": "offer", "reason": "Strong interview, meets all requirements", "terms": terms})
    assert d.status_code == 201 and sql("select status from approval.requests where id=:i", i=d.json()["approval_id"])[0][0] == "pending"
    assert sql("select status from hr.applications where id=:i", i=aid)[0][0] == "interview"  # nothing changes until the HR manager approves


def test_candidate_details_stay_out_of_the_url(c, vacancy):
    code, _ = vacancy
    r = c.post(f"/api/v1/vacancies/{code}/applications?full_name=Test+Applicant&email=x@mail.example&phone=%2B88001000777777",
               headers={**login(c, "hr_executive"), "Content-Type": "application/octet-stream"}, content=a_cv())
    assert r.status_code == 422 and "Test Applicant" not in r.text


def test_a_second_application_does_not_replace_the_first_ones_cv(c, vacancy):
    code, body = vacancy
    hr = login(c, "hr_executive")
    first = add(c, hr, code).json()["application_ref"]
    other = c.post("/api/v1/vacancies", headers=hr, json={**body, "title": "Test Second Vacancy"}).json()["code"]
    try:
        second = add(c, hr, other).json()["application_ref"]
        files = sql("select a.cv_file from hr.applications a where a.id = any(:i) order by a.id", i=[int(first.split("-")[1]), int(second.split("-")[1])])
        assert files[0][0] and files[1][0] and files[0][0] != files[1][0]
        assert sql("select c.cv_file from hr.candidates c join hr.applications a on a.candidate_id=c.id where a.id=:i", i=int(first.split("-")[1]))[0][0] is None
    finally:
        vid = sql("select id from hr.job_vacancies where code=:c", c=other)[0][0]
        write("delete from hr.applications where vacancy_id=:v", v=vid)
        write("delete from hr.job_vacancies where id=:v", v=vid)
