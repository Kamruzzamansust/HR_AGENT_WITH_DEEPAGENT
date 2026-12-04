"""HRIS phase H5b: review cycles, goals, self review, manager review, calibration and closing into appraisal history."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.core import clock
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.main import create_app
from test_api import USERS, login, sql

CODE = "2099-T1"


def write(q, **p):
    with get_engine().begin() as c:
        return c.execute(text(q), p).rowcount


def emp(role):
    return sql("select e.id, e.code from hr.employees e join hr.users u on u.employee_id=e.id where lower(u.email)=lower(:e)", e=USERS[role])[0]


def cleanup():
    cid = sql("select id from hr.review_cycles where code=:c", c=CODE)
    if cid:
        write("delete from hr.goals where cycle_id=:c", c=cid[0][0])
        write("delete from hr.review_forms where cycle_id=:c", c=cid[0][0])
        write("delete from hr.review_cycles where id=:c", c=cid[0][0])
    write("delete from hr.performance_reviews where cycle=:c", c=CODE)
    write("delete from hr.notifications where ref=:r", r=f"review:{CODE}")


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as client:
        yield client


@pytest.fixture
def cycle(c):
    """An open test cycle in which the test employee is reviewed by the test manager."""
    cleanup()
    today = clock.today()
    body = {"code": CODE, "name": "Test cycle", "period_start": (today - timedelta(days=30)).isoformat(), "period_end": (today + timedelta(days=150)).isoformat(),
            "self_due": (today + timedelta(days=10)).isoformat(), "manager_due": (today + timedelta(days=20)).isoformat()}
    assert c.post("/api/v1/reviews/cycles", headers=login(c, "employee"), json=body).status_code == 403
    assert c.post("/api/v1/reviews/cycles", headers=login(c, "hr_executive"), json=body).status_code == 201
    assert c.post("/api/v1/reviews/cycles", headers=login(c, "hr_executive"), json={**body, "code": "2026-H1"}).status_code == 409  # past appraisals use it
    opened = c.post(f"/api/v1/reviews/cycles/{CODE}/open", headers=login(c, "hr_executive"))
    assert opened.status_code == 200 and opened.json()["forms"] == sql("select count(*) from hr.employees where status in ('active','probation') and join_date <= :d",
                                                                          d=today + timedelta(days=150))[0][0]
    write("update hr.review_forms set manager_id=:m where employee_id=:e and cycle_id=(select id from hr.review_cycles where code=:c)",
          m=emp("manager")[0], e=emp("employee")[0], c=CODE)
    yield CODE
    cleanup()


def test_goals_are_the_persons_or_their_reviewers_and_weigh_at_most_100(c, cycle):
    me = login(c, "employee")
    g = {"title": "Ship the leave module", "measure": "Released and used by 3 teams", "weight": 60}
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/goals", headers=me, json=g).status_code == 201
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/goals", headers=me, json={**g, "weight": 50}).status_code == 422  # 110%
    by_mgr = c.post(f"/api/v1/reviews/cycles/{cycle}/goals?employee_code={emp('employee')[1]}", headers=login(c, "manager"), json={**g, "title": "Mentor a junior", "weight": 40})
    assert by_mgr.status_code == 201
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/goals?employee_code={emp('employee')[1]}", headers=login(c, "hr_manager"), json=g).status_code == 404  # not their reviewer
    gid = by_mgr.json()["goal_id"]
    assert c.put(f"/api/v1/reviews/cycles/{cycle}/goals/{gid}", headers=me, json={**g, "title": "Mentor a junior", "weight": 40, "progress": 50}).status_code == 200
    mine = c.get("/api/v1/reviews/me", headers=me).json()
    assert [x["weight"] for x in mine["goals"]] == [60, 40] and mine["goals"][1]["progress"] == 50 and mine["cycle"]["code"] == cycle


def test_a_review_goes_from_self_to_manager_to_calibration_to_history(c, cycle):
    me, mgr, hrm = login(c, "employee"), login(c, "manager"), login(c, "hr_manager")
    form_id = next(r["form_id"] for r in c.get(f"/api/v1/reviews/cycles/{cycle}/team", headers=mgr).json() if r["employee_code"] == emp("employee")[1])
    review = {"rating": 4, "kpi_achievement_pct": 95, "comment": "Delivered the leave screens on time and helped two colleagues. " * 6}  # longer than 300: kept whole
    assert c.post(f"/api/v1/reviews/forms/{form_id}/manager-review", headers=mgr, json=review).status_code == 409  # wait for the self review
    assert c.get(f"/api/v1/reviews/forms/{form_id}", headers=mgr).json()["self_comment"] is None
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/self-review", headers=me, json={"rating": 4, "comment": "I shipped the leave screens and fixed many bugs."}).status_code == 200
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/self-review", headers=me, json={"rating": 5, "comment": "Trying to change my self review afterwards."}).status_code == 409
    assert c.post(f"/api/v1/reviews/forms/{form_id}/manager-review", headers=login(c, "hr_executive"), json=review).status_code == 404  # not the reviewer
    assert c.post(f"/api/v1/reviews/forms/{form_id}/manager-review", headers=mgr, json=review).json()["status"] == "calibration"
    assert c.get("/api/v1/reviews/me", headers=me).json()["manager_rating"] is None  # hidden until the cycle closes

    assert c.post(f"/api/v1/reviews/forms/{form_id}/calibrate", headers=hrm, json={"final_rating": 3}).status_code == 409  # not in calibration yet
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/calibration", headers=login(c, "hr_executive")).status_code == 403
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/calibration", headers=hrm).status_code == 200
    assert c.post(f"/api/v1/reviews/forms/{form_id}/calibrate", headers=hrm, json={"final_rating": 3}).status_code == 422  # differs without a note
    own = sql("select id from hr.review_forms where employee_id=:e and cycle_id=(select id from hr.review_cycles where code=:c)", e=emp("hr_manager")[0], c=cycle)[0][0]
    assert c.post(f"/api/v1/reviews/forms/{own}/calibrate", headers=hrm, json={"final_rating": 5}).status_code == 403  # never their own
    assert next(f for f in c.get(f"/api/v1/reviews/cycles/{cycle}", headers=hrm).json()["forms"] if f["id"] == own)["final_rating"] is None
    # the HR manager's final rating is set by the person they report to (the test manager), once that person has reviewed them
    write("update hr.review_forms set manager_rating=4, kpi_achievement_pct=100, manager_comment='Strong year', status='calibration' where id=:i", i=own)
    assert c.get(f"/api/v1/reviews/forms/{own}", headers=mgr).json()["can_finalize"] is True
    assert c.post(f"/api/v1/reviews/forms/{own}/calibrate", headers=mgr, json={"final_rating": 4}).status_code == 200
    assert c.get(f"/api/v1/reviews/forms/{form_id}", headers=mgr).json()["final_rating"] is None  # a reviewer waits for the close like everyone
    assert c.post(f"/api/v1/reviews/forms/{form_id}/calibrate", headers=hrm, json={"final_rating": 4}).status_code == 200
    top = sql("select id from hr.review_forms where manager_id is null and cycle_id=(select id from hr.review_cycles where code=:c) limit 1", c=cycle)[0][0]
    assert c.post(f"/api/v1/reviews/forms/{top}/calibrate", headers=hrm, json={"final_rating": 4}).status_code == 422  # nobody reviewed: a note is the reasoning
    assert c.post(f"/api/v1/reviews/forms/{top}/calibrate", headers=hrm, json={"final_rating": 4, "note": "Board feedback on the year's results"}).status_code == 200
    detail = c.get(f"/api/v1/reviews/cycles/{cycle}", headers=hrm).json()
    assert detail["rating_spread"]["final_rating"]["4"] >= 1

    assert "still need a final rating" in c.post(f"/api/v1/reviews/cycles/{cycle}/close", headers=hrm).json()["detail"]
    write("update hr.review_forms set final_rating=3, status='calibration' where cycle_id=(select id from hr.review_cycles where code=:c) and final_rating is null", c=cycle)
    assert c.post(f"/api/v1/reviews/cycles/{cycle}/close", headers=hrm).json()["status"] == "closed"
    assert sql("select rating, kpi_achievement_pct, length(manager_comment) from hr.performance_reviews where cycle=:c and employee_id=:e", c=cycle, e=emp("employee")[0])[0] \
        == (4, 95, len(review["comment"].strip()))
    final = c.get("/api/v1/reviews/me", headers=me).json()
    assert final["final_rating"] == 4 and final["manager_comment"].startswith("Delivered")


def test_people_outside_the_review_see_nothing(c, cycle):
    form_id = sql("select id from hr.review_forms where employee_id=:e and cycle_id=(select id from hr.review_cycles where code=:c)", e=emp("employee")[0], c=cycle)[0][0]
    assert c.get(f"/api/v1/reviews/forms/{form_id}", headers=login(c, "payroll_officer")).status_code == 404
    assert c.get(f"/api/v1/reviews/cycles/{cycle}", headers=login(c, "manager")).status_code == 403
    rows = c.get("/api/v1/reviews/cycles", headers=login(c, "employee")).json()
    assert all(r["forms"] is None for r in rows)


def test_a_review_moves_to_another_reviewer_until_it_is_written(c, cycle):
    form_id = sql("select id from hr.review_forms where employee_id=:e and cycle_id=(select id from hr.review_cycles where code=:c)", e=emp("employee")[0], c=cycle)[0][0]
    assert c.patch(f"/api/v1/reviews/forms/{form_id}/reviewer", headers=login(c, "manager"), json={"reviewer_code": emp("hr_manager")[1]}).status_code == 403
    assert c.patch(f"/api/v1/reviews/forms/{form_id}/reviewer", headers=login(c, "hr_executive"), json={"reviewer_code": emp("employee")[1]}).status_code == 422
    assert c.patch(f"/api/v1/reviews/forms/{form_id}/reviewer", headers=login(c, "hr_executive"), json={"reviewer_code": emp("hr_manager")[1]}).status_code == 200
    assert any(r["form_id"] == form_id for r in c.get(f"/api/v1/reviews/cycles/{cycle}/team", headers=login(c, "hr_manager")).json())


def test_a_draft_can_be_corrected_or_deleted_and_past_deadlines_are_refused(c):
    hr = login(c, "hr_executive")
    today = clock.today()
    body = {"code": "2099-T2", "name": "Draft test", "period_start": today.isoformat(), "period_end": (today + timedelta(days=90)).isoformat(),
            "self_due": (today - timedelta(days=1)).isoformat(), "manager_due": (today + timedelta(days=20)).isoformat()}
    assert c.post("/api/v1/reviews/cycles", headers=hr, json={**body, "period_start": (today - timedelta(days=9)).isoformat()}).status_code == 422  # deadline passed
    body["self_due"] = (today + timedelta(days=10)).isoformat()
    assert c.post("/api/v1/reviews/cycles", headers=hr, json=body).status_code == 201
    try:
        edit = {k: v for k, v in body.items() if k != "code"} | {"name": "Draft test, renamed"}
        assert c.put("/api/v1/reviews/cycles/2099-T2", headers=hr, json=edit).status_code == 200
        assert sql("select name from hr.review_cycles where code='2099-T2'")[0][0] == "Draft test, renamed"
        assert c.delete("/api/v1/reviews/cycles/2099-T2", headers=hr).status_code == 200
        assert not sql("select 1 from hr.review_cycles where code='2099-T2'")
    finally:
        write("delete from hr.review_cycles where code='2099-T2'")
