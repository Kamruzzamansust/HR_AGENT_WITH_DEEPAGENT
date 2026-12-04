"""Monthly report as a Celery job: request returns at once, the worker builds the files as the requester, and the requester is told.

Every row a test adds is removed and every change is restored. Reports are written to a temporary folder, never to data/reports.
"""
import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock
from hr_agent.core.celery_app import celery_app
from hr_agent.core.config import settings
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.core.errors import NotFound, Unavailable
from hr_agent.core.rbac import Forbidden
from hr_agent.main import create_app
from hr_agent.modules.analytics import jobs, report
from hr_agent.modules.analytics.tasks import generate_report_task

TODAY = date(2026, 11, 27)
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
HR_EXEC, HR_MANAGER, EMPLOYEE = USERS["hr_executive"], USERS["hr_manager"], USERS["employee"]
CREATED = ["hr.report_jobs", "hr.notifications", "audit.events"]
UNDO: list = []


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).all()


def x(sql, **p):
    with get_engine().begin() as c:
        return c.execute(text(sql), p)


def ctx_of(email) -> HRRequestContext:
    r = q("select u.id, u.role, e.id, e.department_id from hr.users u join hr.employees e on e.id=u.employee_id where lower(u.email)=:e", e=email.lower())[0]
    return HRRequestContext(tenant_id="meghna", user_id=str(r[0]), employee_id=r[2], role=r[1], department_id=r[3], email=email)


def call(c, fn, *a, **k):
    return c.portal.call(lambda: fn(*a, **k))


@pytest.fixture(autouse=True)
def sandbox(monkeypatch, tmp_path):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    monkeypatch.setattr(settings, "REPORTS_DIR", str(tmp_path))
    queued: list[int] = []
    monkeypatch.setattr(jobs, "_enqueue", queued.append)  # no broker: the test runs the task body itself
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in CREATED}
    UNDO.clear()
    yield queued
    with get_engine().begin() as conn:
        conn.execute(text("set local session_replication_role = replica"))  # LOCAL: ends with this transaction, so the pooled connection keeps its triggers
        for sql, p in reversed(UNDO):
            conn.execute(text(sql), p)
        for t in CREATED:
            conn.execute(text(f"delete from {t} where id > :i"), {"i": mx[t]})


@pytest.fixture
def queued(sandbox):
    return sandbox


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("unused")))) as client:
        yield client


def hdr(c, email):
    return {"Authorization": f"Bearer {c.post('/api/v1/auth/dev-token', json={'email': email}).json()['access_token']}"}


def job_row(job_id):
    return q("select status, error, result from hr.report_jobs where id=:i", i=job_id)[0]


def test_the_task_is_registered_and_the_worker_imports_it():
    import hr_agent.worker  # noqa: F401
    assert "hr.generate_report" in celery_app.tasks


def test_request_returns_at_once_with_a_queued_job_and_an_audit_row(c, queued):
    r = c.post("/api/v1/reports/monthly/jobs", json={"month": "2026-10"}, headers=hdr(c, HR_EXEC))
    assert r.status_code == 202
    body = r.json()
    assert body["status"] == "queued" and body["month"] == "2026-10" and body["report"] is None
    assert queued == [body["job_id"]]
    assert job_row(body["job_id"])[0] == "queued"
    assert q("select count(*) from audit.events where action='report.job_start' and target=:t", t=f"job:{body['job_id']}")[0][0] == 1
    assert not list(Path(settings.REPORTS_DIR).iterdir())  # nothing was built in the request


def test_the_same_request_again_returns_the_job_in_flight(c, queued):
    a = call(c, jobs.start, ctx_of(HR_EXEC), "2026-10")
    b = call(c, jobs.start, ctx_of(HR_EXEC), "2026-10")
    assert a["job_id"] == b["job_id"] and queued == [a["job_id"]]
    other = call(c, jobs.start, ctx_of(HR_EXEC), "2026-09")  # a different month is a different job
    assert other["job_id"] != a["job_id"]


def test_worker_builds_the_files_as_the_requester_and_tells_them(c, queued):
    ctx = ctx_of(HR_MANAGER)
    job_id = call(c, jobs.start, ctx, "2026-10")["job_id"]
    generate_report_task.run(job_id)  # the worker path: own engine, rebuilt context
    status, error, result = job_row(job_id)
    assert (status, error) == ("done", None)
    assert result["variant"] == "pay-div" and set(result["files"]) == {"html", "pdf"}  # HR manager gets every section
    assert all((Path(settings.REPORTS_DIR) / name).is_file() for name in result["files"].values())
    assert q("select count(*) from audit.events where action='report.monthly' and actor_id=:a", a=int(ctx.user_id))[0][0] >= 1  # audited as the requester
    note = q("select title, body, ref from hr.notifications where employee_id=:e and kind='report' order by id desc limit 1", e=ctx.employee_id)[0]
    assert "ready" in note[0] and note[2] == f"report_job:{job_id}" and "http" not in note[1]
    out = call(c, jobs.status, ctx, job_id)
    assert out["status"] == "done" and out["report"]["links"]["pdf"].endswith(".pdf") and out["report"]["headline"]


def test_variant_follows_the_requesters_role(c, queued):
    job_id = call(c, jobs.start, ctx_of(HR_EXEC), "2026-10")["job_id"]
    generate_report_task.run(job_id)
    assert job_row(job_id)[2]["variant"] == "base"


def test_a_message_delivered_twice_builds_the_report_once(c, queued, monkeypatch):
    job_id = call(c, jobs.start, ctx_of(HR_EXEC), "2026-10")["job_id"]
    generate_report_task.run(job_id)
    built = []
    real = report.generate

    async def counting(ctx, month=None):
        built.append(month)
        return await real(ctx, month)
    monkeypatch.setattr(report, "generate", counting)
    generate_report_task.run(job_id)  # acks_late redelivery
    assert built == [] and job_row(job_id)[0] == "done"


def test_a_user_who_lost_the_permission_gets_a_failed_job_not_a_report(c, queued):
    ctx = ctx_of(HR_EXEC)
    job_id = call(c, jobs.start, ctx, "2026-10")["job_id"]
    undo_role = q("select role from hr.users where id=:i", i=int(ctx.user_id))[0][0]
    UNDO.append(("update hr.users set role=:r where id=:i", {"r": undo_role, "i": int(ctx.user_id)}))
    x("update hr.users set role='employee' where id=:i", i=int(ctx.user_id))  # demoted after asking: the worker reads the current role
    generate_report_task.run(job_id)
    status, error, result = job_row(job_id)
    assert status == "failed" and result is None and error
    assert not list(Path(settings.REPORTS_DIR).iterdir())
    assert "could not be made" in q("select title from hr.notifications where employee_id=:e and kind='report' order by id desc limit 1", e=ctx.employee_id)[0][0]


def test_an_unexpected_error_is_recorded_without_leaking_its_text(c, queued, monkeypatch):
    async def boom(ctx, month=None):
        raise RuntimeError("secret detail: SELECT salary FROM ...")
    monkeypatch.setattr(report, "generate", boom)
    job_id = call(c, jobs.start, ctx_of(HR_EXEC), "2026-10")["job_id"]
    generate_report_task.run(job_id)
    status, error, _ = job_row(job_id)
    assert status == "failed" and error == "Report generation failed." and "secret" not in error
    assert call(c, jobs.status, ctx_of(HR_EXEC), job_id)["error"] == "Report generation failed."


def test_only_the_requester_can_read_a_job(c, queued):
    job_id = call(c, jobs.start, ctx_of(HR_EXEC), "2026-10")["job_id"]
    generate_report_task.run(job_id)
    with pytest.raises(NotFound):
        call(c, jobs.status, ctx_of(HR_MANAGER), job_id)  # even another HR role: same answer as a missing job
    assert c.get(f"/api/v1/reports/jobs/{job_id}", headers=hdr(c, HR_MANAGER)).status_code == 404
    assert c.get(f"/api/v1/reports/jobs/{job_id}", headers=hdr(c, HR_EXEC)).json()["status"] == "done"


def test_an_employee_cannot_start_or_read_a_job(c, queued):
    before = q("select count(*) from hr.report_jobs")[0][0]
    assert c.post("/api/v1/reports/monthly/jobs", json={}, headers=hdr(c, EMPLOYEE)).status_code == 403
    with pytest.raises(Forbidden):
        call(c, jobs.status, ctx_of(EMPLOYEE), 1)
    assert queued == [] and q("select count(*) from hr.report_jobs")[0][0] == before


def test_bad_months_are_refused_before_anything_is_queued(c, queued):
    for bad in ("2027-01", "2024-12", "2026-13", "x"):
        r = c.post("/api/v1/reports/monthly/jobs", json={"month": bad}, headers=hdr(c, HR_EXEC))
        assert r.status_code in (400, 422), bad
    assert queued == []


def test_a_queue_outage_fails_the_job_and_does_not_block_a_retry(c, queued, monkeypatch):
    def boom(job_id):
        raise ConnectionError("broker down")
    monkeypatch.setattr(jobs, "_enqueue", boom)
    with pytest.raises(Unavailable):
        call(c, jobs.start, ctx_of(HR_EXEC), "2026-10")
    last = q("select id, status from hr.report_jobs order by id desc limit 1")[0]
    assert last[1] == "failed"
    monkeypatch.setattr(jobs, "_enqueue", queued.append)
    again = call(c, jobs.start, ctx_of(HR_EXEC), "2026-10")
    assert again["job_id"] != last[0] and again["status"] == "queued"  # the failed job is not "in flight"


def test_a_job_that_lost_its_worker_reads_as_failed(c, queued):
    job_id = call(c, jobs.start, ctx_of(HR_EXEC), "2026-10")["job_id"]
    x("update hr.report_jobs set created_at=:t where id=:i", t=datetime.now() - timedelta(minutes=jobs.STALE_MINUTES + 1), i=job_id)
    out = call(c, jobs.status, ctx_of(HR_EXEC), job_id)
    assert out["status"] == "failed" and out["report"] is None
    again = call(c, jobs.start, ctx_of(HR_EXEC), "2026-10")  # and it no longer blocks a new request
    assert again["job_id"] != job_id


def test_the_agent_tools_start_and_read_a_job(c, queued):
    from hr_agent.agents.subagents.workforce_intelligence import tools_for
    tools = {t.name: t for t in tools_for("hr_executive")}
    assert "start_monthly_report" in tools and "get_report_status" in tools and "generate_monthly_report" not in tools
    assert "background job" in tools["start_monthly_report"].description and "NOT ready" in tools["start_monthly_report"].description
