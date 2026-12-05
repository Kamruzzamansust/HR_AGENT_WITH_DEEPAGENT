"""Stage S4 part 3: anonymous engagement surveys (ratings, eNPS, comments; groups of 5 or more; results after closing). All text is made up."""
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
from hr_agent.core.db import get_admin_engine as get_engine
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.surveys import service as surveys

TODAY = date(2026, 11, 27)
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
EMPLOYEE, HR_MANAGER, HR_EXEC = USERS["employee"], USERS["hr_manager"], USERS["hr_executive"]
QUESTIONS = [{"kind": "rating", "text": "How manageable is your workload?"}, {"kind": "enps", "text": "Would you recommend us as a place to work?"},
             {"kind": "comment", "text": "What one thing should change?"}]


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def ctx_row(r) -> HRRequestContext:
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=r[4])


def ctx_of(email) -> HRRequestContext:
    return ctx_row(q("select u.id, u.role, e.id, e.department_id, u.email from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0])


def staff(dept: str, n: int) -> list[HRRequestContext]:
    rows = q("select u.id, u.role, e.id, e.department_id, u.email from hr.users u join hr.employees e on e.id=u.employee_id join hr.departments d on d.id=e.department_id "
             "where d.name=:d and u.is_active and u.role <> 'sysadmin' and e.status in ('active','probation') order by e.id limit :n", d=dept, n=n)
    assert len(rows) == n
    return [ctx_row(r) for r in rows]


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in ("hr.surveys", "hr.notifications")}
    yield
    with get_engine().begin() as c:
        c.execute(text("delete from hr.surveys where id > :i"), {"i": mx["hr.surveys"]})  # responses and receipts go with it
        c.execute(text("delete from hr.notifications where id > :i"), {"i": mx["hr.notifications"]})


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


def opened(c, closes=TODAY + timedelta(days=7)):
    sid = call(c, surveys.create, ctx_of(HR_MANAGER), "Pulse, November", "Five minutes, anonymous.", QUESTIONS, closes)["id"]
    call(c, surveys.open_survey, ctx_of(HR_MANAGER), sid)
    return sid


def answer(c, people, sid, rating=4, score=9, comment="more flexible hours please"):
    for p in people:
        call(c, surveys.respond, p, sid, {"q1": rating, "q2": score, "q3": comment})


def test_responses_have_no_employee_column_and_receipts_no_order():
    cols = {r[0] for r in q("select column_name from information_schema.columns where table_schema='hr' and table_name='survey_responses'")}
    assert cols == {"id", "survey_id", "department_id", "answers"}
    assert {r[0] for r in q("select column_name from information_schema.columns where table_schema='hr' and table_name='survey_receipts'")} == {"survey_id", "employee_id"}


def test_writing_opening_and_answering_once(c):
    hrm, emp = ctx_of(HR_MANAGER), ctx_of(EMPLOYEE)
    with pytest.raises(Forbidden):
        call(c, surveys.create, ctx_of(HR_EXEC), "Pulse", "", QUESTIONS, TODAY + timedelta(days=7))
    for bad in ([], [{"kind": "comment", "text": "Only a comment here"}], [{"kind": "stars", "text": "Rate the canteen"}]):
        with pytest.raises(Invalid):
            call(c, surveys.create, hrm, "Pulse", "", bad, TODAY + timedelta(days=7))
    sid = call(c, surveys.create, hrm, "Pulse, November", "", QUESTIONS, TODAY + timedelta(days=7))["id"]
    with pytest.raises(NotFound):  # a draft cannot be answered
        call(c, surveys.respond, emp, sid, {"q1": 4, "q2": 9})
    call(c, surveys.open_survey, hrm, sid)
    assert q("select count(*) from hr.notifications where ref=:r and employee_id=:e", r=f"survey:{sid}", e=emp.employee_id)[0][0] == 1
    for bad in ({"q1": 6, "q2": 9}, {"q1": 4}, {"q1": "4", "q2": 9}, {"q1": 4, "q2": 9, "q9": 1},
                {"q1": 4, "q2": 9, "q3": "email me at someone@example.com"}):
        with pytest.raises(Invalid):
            call(c, surveys.respond, emp, sid, bad)
    call(c, surveys.respond, emp, sid, {"q1": 4, "q2": 9})
    with pytest.raises(Conflict):
        call(c, surveys.respond, emp, sid, {"q1": 2, "q2": 1})
    assert [s["answered"] for s in call(c, surveys.open_for_me, emp) if s["id"] == sid] == [True]
    assert q("select count(*) from audit.events where action like 'survey.%' and actor_id=:u", u=int(emp.user_id))[0][0] == 0
    with pytest.raises(Conflict):  # nothing to read while it is open
        call(c, surveys.results, hrm, sid)


def test_results_only_for_groups_of_five_after_closing(c):
    hrm = ctx_of(HR_MANAGER)
    sid = opened(c)
    answer(c, staff("Engineering", 4), sid)
    call(c, surveys.close_survey, hrm, sid)
    assert q("select closes_on >= opens_on from hr.surveys where id=:i", i=sid)[0][0]  # closing early never dates it before it opened
    with pytest.raises(NotFound):  # closed: no more answers
        call(c, surveys.respond, ctx_of(EMPLOYEE), sid, {"q1": 4, "q2": 9})
    out = call(c, surveys.results, ctx_of(HR_EXEC), sid)
    assert not out["shown"] and out["responses"] is None and out["questions"] == []


def test_scores_enps_words_and_no_small_group_by_subtraction(c, monkeypatch):
    sid = opened(c)
    eng, sup, ops = staff("Engineering", 6), staff("Customer Support", 6), staff("Operations", 2)
    answer(c, eng, sid, rating=5, score=10, comment="more flexible hours please")
    answer(c, sup, sid, rating=2, score=3, comment="flexible hours and better tools")
    monkeypatch.setattr(clock, "today", lambda: TODAY + timedelta(days=8))  # closes itself after closes_on
    out = call(c, surveys.results, ctx_of(HR_MANAGER), sid)
    rating, enps, words = out["questions"]
    assert out["responses"] == 12 and rating["average"] == 3.5 and rating["counts"] == [0, 6, 0, 0, 6]
    assert (enps["promoters_pct"], enps["detractors_pct"], enps["enps"]) == (50, 50, 0)
    common = dict(words["common_words"])
    assert common.get("flexible") == 12 and "tools" in common and "please" in common  # each used by 5 or more people
    assert {d["department"] for d in out["departments"]} == {"Engineering", "Customer Support"}

    monkeypatch.setattr(clock, "today", lambda: TODAY)
    sid2 = opened(c)
    answer(c, eng + sup + ops, sid2)
    monkeypatch.setattr(clock, "today", lambda: TODAY + timedelta(days=8))
    out2 = call(c, surveys.results, ctx_of(HR_MANAGER), sid2)
    assert out2["responses"] == 14 and len(out2["departments"]) == 1  # showing both would give away the 2 others by subtraction


def test_a_department_comment_block_is_hidden_when_the_other_comments_are_under_five(c, monkeypatch):
    sid = opened(c)
    eng, sup = staff("Engineering", 5), staff("Customer Support", 5)
    answer(c, eng, sid, comment="more flexible hours please")
    for i, p in enumerate(sup):  # one comment only: company-wide minus Engineering would give it away
        call(c, surveys.respond, p, sid, {"q1": 3, "q2": 7, **({"q3": "the tools are slow"} if i == 0 else {})})
    monkeypatch.setattr(clock, "today", lambda: TODAY + timedelta(days=8))
    out = call(c, surveys.results, ctx_of(HR_MANAGER), sid)
    assert out["questions"][2]["shown"] and out["questions"][2]["responses"] == 6
    by = {d["department"]: d["questions"] for d in out["departments"]}
    assert by["Engineering"][0]["shown"] and not by["Engineering"][2]["shown"] and not by["Customer Support"][2]["shown"]


def test_comments_are_cleared_ninety_days_after_closing(c):
    sid = opened(c)
    answer(c, staff("Engineering", 5), sid)
    assert call(c, surveys.purge_comments, TODAY + timedelta(days=30)) == 0
    assert call(c, surveys.purge_comments, TODAY + timedelta(days=120)) >= 5
    assert q("select count(*) from hr.survey_responses where survey_id=:s and answers ? 'q3'", s=sid)[0][0] == 0
    assert q("select count(*) from hr.survey_responses where survey_id=:s and answers ? 'q1'", s=sid)[0][0] == 5


def test_http_access(c):
    def hdr(email):
        return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}
    sid = opened(c)
    emp = hdr(EMPLOYEE)
    assert c.get("/api/v1/surveys", headers=emp).status_code == 403
    assert [s["id"] for s in c.get("/api/v1/surveys/open", headers=emp).json()] == [sid]
    assert c.post(f"/api/v1/surveys/{sid}/respond", headers=emp, json={"answers": {"q1": 3, "q2": 7}}).status_code == 200
    assert c.get(f"/api/v1/surveys/{sid}/results", headers=emp).status_code == 403
    assert c.get("/api/v1/surveys", headers=hdr(HR_EXEC)).json()[0]["responses"] is None  # 1 answer: under 5 is not shown
