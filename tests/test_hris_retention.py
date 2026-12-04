"""HRIS phase H7b: retention. Removal is off by default; when on, only records past their period go (run here with a date in 2000, so only
the 1990 test records are due and none of the seed data)."""
from datetime import date

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.core import storage
from hr_agent.core.config import settings
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner
from hr_agent.main import create_app
from hr_agent.modules.retention import service as retention
from test_api import login, sql

THEN = date(2000, 1, 1)


def write(q, **p):
    with get_engine().begin() as c:
        return c.execute(text(q), p)


@pytest.fixture
def old_records(tmp_path, monkeypatch):
    """A resolved ticket, a notice and a rejected candidate with an uploaded CV, all from 1990."""
    monkeypatch.setattr(settings, "STORAGE_DIR", str(tmp_path))
    emp = sql("select id from hr.employees order by id limit 1")[0][0]
    vac = sql("select id from hr.job_vacancies order by id limit 1")[0][0]
    key = storage.put("cvs", b"%PDF-1.4 old cv")
    tid = write("insert into hr.hr_tickets (employee_id, subject, category, status, created_at, resolved_at, priority) "
                "values (:e,'Test: old ticket','policy','resolved','1990-01-01','1990-01-02','normal') returning id", e=emp).scalar()
    nid = write("insert into hr.notifications (employee_id, kind, title, body, created_at) values (:e,'test','Test: old notice','x','1990-01-01') returning id", e=emp).scalar()
    cid = write("insert into hr.candidates (full_name, email, phone, source, profile) values ('Test Old Applicant','test.old.applicant@mail.example','+88001000000999','other',cast('{}' as json)) "
                "returning id").scalar()
    aid = write("insert into hr.applications (vacancy_id, candidate_id, status, applied_on, cv_file) values (:v,:c,'rejected','1990-01-01',:f) returning id",
                v=vac, c=cid, f=f"storage:{key}.pdf").scalar()
    yield {"ticket": tid, "notice": nid, "candidate": cid, "application": aid, "key": key}
    write("delete from hr.hr_tickets where id=:i", i=tid)
    write("delete from hr.notifications where id=:i", i=nid)
    write("delete from hr.applications where id=:i", i=aid)
    write("delete from hr.candidates where id=:i", i=cid)


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as client:
        yield client


def test_the_retention_page_is_for_the_audit_roles_and_shows_what_is_due(c):
    assert c.get("/api/v1/admin/retention", headers=login(c, "employee")).status_code == 403
    view = c.get("/api/v1/admin/retention", headers=login(c, "hr_manager")).json()
    assert view["enabled"] is False and {r["rule"] for r in view["rules"]} >= {"resolved_tickets", "notifications", "grievance_notes", "rejected_candidates"}


def test_with_removal_off_the_job_only_counts(old_records):
    out = retention.run(THEN)
    assert out["enabled"] is False and out["counts"]["resolved_tickets"] == 1 and out["counts"]["rejected_candidates"] == 1
    assert sql("select count(*) from hr.hr_tickets where id=:i", i=old_records["ticket"])[0][0] == 1
    assert sql("select meta->>'resolved_tickets' from audit.events where action='retention.dry_run' order by id desc limit 1")[0][0] == "1"


def test_with_removal_on_expired_records_go_and_candidates_are_anonymised(old_records, monkeypatch):
    monkeypatch.setattr(settings, "RETENTION_ENABLED", True)
    out = retention.run(THEN)
    assert out["counts"]["notifications"] == 1 and out["counts"]["resolved_tickets"] == 1
    assert not sql("select 1 from hr.hr_tickets where id=:i", i=old_records["ticket"])
    assert not sql("select 1 from hr.notifications where id=:i", i=old_records["notice"])
    assert sql("select full_name, phone from hr.candidates where id=:i", i=old_records["candidate"])[0] == ("Removed candidate", "")
    assert sql("select cv_file from hr.applications where id=:i", i=old_records["application"])[0][0] is None
    with pytest.raises(FileNotFoundError):
        storage.get(old_records["key"])  # the CV file is gone too
