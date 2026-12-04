"""HRIS phase H6a: the help desk queue, the policy library, HR letters and announcement drafts."""
import base64

import pymupdf
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.core.config import settings
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.main import create_app
from hr_agent.modules.knowledge import library
from test_api import USERS, login, sql


def write(q, **p):
    with get_engine().begin() as c:
        return c.execute(text(q), p).rowcount


def emp(role):
    return sql("select e.id, e.code from hr.employees e join hr.users u on u.employee_id=e.id where lower(u.email)=lower(:e)", e=USERS[role])[0]


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as client:
        yield client


@pytest.fixture
def ticket(c):
    r = c.post("/api/v1/tickets", headers=login(c, "employee"), json={"subject": "Test: payslip question", "details": "My October slip shows two absences.", "category": "payroll"})
    assert r.status_code == 201
    tid = r.json()["ticket_id"]
    yield tid
    write("delete from hr.hr_tickets where id=:i", i=tid)  # comments cascade
    write("delete from hr.notifications where ref=:r", r=f"ticket:{tid}")


def test_the_queue_is_for_hr_and_shows_no_details(c, ticket):
    assert c.get("/api/v1/tickets/queue", headers=login(c, "employee")).status_code == 403
    row = next(r for r in c.get("/api/v1/tickets/queue", headers=login(c, "hr_executive")).json() if r["ticket_id"] == ticket)
    assert row["category"] == "payroll" and row["priority"] == "normal" and row["due_at"] and not row["overdue"] and "details" not in row
    assert c.get(f"/api/v1/tickets/{ticket}", headers=login(c, "manager")).status_code == 404  # not theirs, not HR


def test_a_ticket_thread_with_internal_notes_sla_and_reopening(c, ticket):
    hr, me = login(c, "hr_executive"), login(c, "employee")
    assert c.post(f"/api/v1/tickets/{ticket}/comments", headers=hr, json={"body": "Check the attendance import for 12 Oct.", "internal": True}).status_code == 201
    assert c.post(f"/api/v1/tickets/{ticket}/comments", headers=me, json={"body": "sneaky", "internal": True}).status_code == 422
    assert c.post(f"/api/v1/tickets/{ticket}/comments", headers=hr, json={"body": "We are checking your attendance for October."}).status_code == 201
    mine = c.get(f"/api/v1/tickets/{ticket}", headers=me).json()
    assert [x["body"] for x in mine["comments"]] == ["We are checking your attendance for October."] and mine["status"] == "in_progress" and mine["employee_code"] is None
    assert sql("select first_response_at is not null from hr.hr_tickets where id=:i", i=ticket)[0][0]
    before = sql("select due_at from hr.hr_tickets where id=:i", i=ticket)[0][0]
    assert c.patch(f"/api/v1/tickets/{ticket}", headers=hr, json={"priority": "high", "assignee_code": emp("hr_executive")[1]}).status_code == 200
    assert sql("select due_at from hr.hr_tickets where id=:i", i=ticket)[0][0] < before  # a shorter allowance
    assert c.patch(f"/api/v1/tickets/{ticket}", headers=hr, json={"assignee_code": emp("manager")[1]}).status_code == 422  # not on the HR team
    assert c.patch(f"/api/v1/tickets/{ticket}", headers=hr, json={"status": "resolved"}).status_code == 200
    assert c.post(f"/api/v1/tickets/{ticket}/comments", headers=me, json={"body": "Still wrong, sorry."}).status_code == 201
    assert sql("select status, resolved_at from hr.hr_tickets where id=:i", i=ticket)[0] == ("open", None)  # the person's reply reopens it
    assert sql("select count(*) from audit.events where action='ticket.read' and target=:t", t=f"ticket:{ticket}")[0][0] == 0
    c.get(f"/api/v1/tickets/{ticket}", headers=hr)
    assert sql("select count(*) from audit.events where action='ticket.read' and target=:t", t=f"ticket:{ticket}")[0][0] == 1


def test_letters_are_your_own_or_hrs_to_generate(c):
    own = c.get("/api/v1/letters/employment-verification", headers=login(c, "employee")).json()
    assert own["status"].startswith("DRAFT") and emp("employee")[1] in own["letter"]
    other = emp("manager")[1]
    assert c.get(f"/api/v1/letters/employment-verification?employee_code={other}", headers=login(c, "employee")).status_code == 403
    before = sql("select count(*) from audit.events where action='letter.generate'")[0][0]
    hr = c.get(f"/api/v1/letters/employment-verification?employee_code={other}", headers=login(c, "hr_executive"))
    assert hr.status_code == 200 and other in hr.json()["letter"]
    assert sql("select count(*) from audit.events where action='letter.generate'")[0][0] == before + 1


def test_announcement_drafts_wait_for_the_hr_manager(c):
    body = {"title": "Test announcement", "body": "The office closes early on Thursday.", "audience": "all"}
    assert c.post("/api/v1/announcements/drafts", headers=login(c, "employee"), json=body).status_code == 403
    r = c.post("/api/v1/announcements/drafts", headers=login(c, "hr_executive"), json=body)
    try:
        assert r.status_code == 201 and r.json()["status"] == "pending"
        assert any(d["title"] == "Test announcement" for d in c.get("/api/v1/announcements/drafts", headers=login(c, "hr_manager")).json())
        assert all(a["title"] != "Test announcement" for a in c.get("/api/v1/announcements", headers=login(c, "employee")).json())
    finally:
        write("delete from approval.requests where id=:i", i=r.json()["approval_id"])
        write("delete from hr.announcements where title='Test announcement'")


# ---- policy library -------------------------------------------------------------------------------------------------------
def a_policy() -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Test Company\nTest Remote Work Policy\n1. Eligibility\n1.1 Staff may work remotely two days a week with approval.\n"
                                         "2. Equipment\n2.1 The company provides a laptop for remote work.", fontsize=11)
    return doc.tobytes()


def test_employees_see_only_active_documents_their_role_may_read(c):
    mine = c.get("/api/v1/library/documents", headers=login(c, "employee")).json()
    assert mine and all(d["is_active"] and "employee" in d["allowed_roles"] for d in mine)
    everything = c.get("/api/v1/library/documents", headers=login(c, "hr_manager")).json()
    assert len(everything) >= len(mine) and any(not d["is_active"] for d in everything)
    hidden = sql("select id from rag.documents where owner_employee_id is null and is_active and not ('employee' = any(allowed_roles)) limit 1")
    if hidden:
        assert c.get(f"/api/v1/library/documents/{hidden[0][0]}/file", headers=login(c, "employee")).status_code == 404


def test_an_uploaded_version_is_indexed_then_replaces_the_old_one(c, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_DIR", str(tmp_path))
    queued = []

    async def fake_enqueue(doc_id):  # the Celery worker is not running in tests: run the job body below instead
        queued.append(doc_id)
    monkeypatch.setattr(library, "_enqueue", fake_enqueue)
    old = sql("select id from rag.documents where owner_employee_id is null and is_active and 'employee' = any(allowed_roles) order by id limit 1")[0][0]
    body = {"title": "Test Remote Work Policy", "category": "test", "version": "9.0", "effective_date": "2026-12-01", "classification": "internal",
            "allowed_roles": ["employee", "manager", "hr_executive", "hr_manager"], "supersedes_id": old, "file": base64.b64encode(a_policy()).decode()}
    assert c.post("/api/v1/library/documents", headers=login(c, "hr_executive"), json=body).status_code == 403
    r = c.post("/api/v1/library/documents", headers=login(c, "hr_manager"), json=body)
    new = r.json()["id"] if r.status_code == 201 else None
    try:
        assert r.status_code == 201 and queued == [new]
        assert sql("select is_active, index_status from rag.documents where id=:i", i=new)[0] == (False, "queued")
        assert library.index_document(new) == 2  # two numbered clauses
        assert sql("select is_active, index_status from rag.documents where id=:i", i=new)[0] == (True, "indexed")
        assert sql("select is_active from rag.documents where id=:i", i=old)[0][0] is False  # retired by the new version
        f = c.get(f"/api/v1/library/documents/{new}/file", headers=login(c, "employee"))
        assert f.status_code == 200 and f.content.startswith(b"%PDF") and f.headers["cache-control"] == "no-store"
        assert library.index_document(new) == 0  # already done: the job is idempotent
    finally:
        if new:
            write("delete from rag.documents where id=:i", i=new)
        write("update rag.documents set is_active=true where id=:i", i=old)


def test_a_policy_can_ask_readers_to_confirm_and_hr_sees_who_has_not(c):
    doc = sql("select id from rag.documents where owner_employee_id is null and is_active and not requires_ack and 'employee' = any(allowed_roles) order by id limit 1")[0][0]
    me, hrm = login(c, "employee"), login(c, "hr_manager")
    try:
        assert c.post(f"/api/v1/library/documents/{doc}/ack", headers=me).status_code == 422  # it does not ask yet
        assert c.patch(f"/api/v1/library/documents/{doc}", headers=login(c, "hr_executive"), json={"requires_ack": True}).status_code == 403
        assert c.patch(f"/api/v1/library/documents/{doc}", headers=hrm, json={"requires_ack": True}).status_code == 200
        assert sql("select count(*) from hr.notifications where ref=:r", r=f"policy:{doc}")[0][0] > 0
        row = next(d for d in c.get("/api/v1/library/documents", headers=me).json() if d["id"] == doc)
        assert row["requires_ack"] and not row["acknowledged"]
        cards = {x["key"]: x["value"] for x in c.get("/api/v1/dashboard", headers=me).json()}
        assert cards["policies_to_read"] >= 1
        assert c.post(f"/api/v1/library/documents/{doc}/ack", headers=me).status_code == 200
        assert c.post(f"/api/v1/library/documents/{doc}/ack", headers=me).status_code == 200  # once is enough; repeating is harmless
        assert next(d for d in c.get("/api/v1/library/documents", headers=me).json() if d["id"] == doc)["acknowledged"]
        assert c.get(f"/api/v1/library/documents/{doc}/acks", headers=me).status_code == 403
        status = c.get(f"/api/v1/library/documents/{doc}/acks", headers=hrm).json()
        assert status["acknowledged"] == 1 and status["expected"] > 1 and emp("employee")[1] not in {p["employee_code"] for p in status["pending"]}
    finally:
        write("delete from hr.policy_acks where document_id=:d", d=doc)
        write("update rag.documents set requires_ack=false where id=:d", d=doc)
        write("delete from hr.notifications where ref=:r", r=f"policy:{doc}")


def test_ticket_rules_hr_cannot_handle_own_and_due_dates_skip_days_off(c):
    from hr_agent.core import clock
    r = c.post("/api/v1/tickets", headers=login(c, "hr_executive"), json={"subject": "   ", "details": ""})
    assert r.status_code == 422  # a blank subject
    tid = c.post("/api/v1/tickets", headers=login(c, "hr_executive"), json={"subject": "Test: my own question", "details": ""}).json()["ticket_id"]
    try:
        assert c.patch(f"/api/v1/tickets/{tid}", headers=login(c, "hr_executive"), json={"status": "resolved"}).status_code == 409
        due = sql("select due_at from hr.hr_tickets where id=:i", i=tid)[0][0].date()
        holidays = {r[0] for r in sql("select holiday_date from hr.holidays")}
        assert clock.is_work_day(due, holidays)  # working days, never a Friday, Saturday or holiday
        assert c.get(f"/api/v1/tickets/{tid}", headers=login(c, "hr_manager")).headers["cache-control"] == "no-store"
    finally:
        write("delete from hr.hr_tickets where id=:i", i=tid)


def test_hr_sees_announcements_for_every_audience(c):
    dept = sql("select code from hr.departments order by id desc limit 1")[0][0]
    r = c.post("/api/v1/announcements", headers=login(c, "hr_manager"), json={"title": "Test dept announcement", "body": "Team lunch on Thursday.", "audience": dept})
    try:
        assert r.status_code == 201
        assert any(a["title"] == "Test dept announcement" for a in c.get("/api/v1/announcements", headers=login(c, "hr_executive")).json())
    finally:
        write("delete from hr.notifications where ref=:r", r=f"announcement:{r.json()['id']}")
        write("delete from hr.announcements where title='Test dept announcement'")


def test_upload_guards_retire_reindex_and_confirmation_on_index(c, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_DIR", str(tmp_path))

    async def fake_enqueue(doc_id):
        return None
    monkeypatch.setattr(library, "_enqueue", fake_enqueue)
    hrm = login(c, "hr_manager")
    old = sql("select id from rag.documents where owner_employee_id is null and is_active and 'employee' = any(allowed_roles) order by id desc limit 1")[0][0]
    body = {"title": "Test Conduct Policy", "category": "test", "version": "2.0", "effective_date": "2026-12-01", "classification": "internal",
            "allowed_roles": ["employee", "hr_manager"], "supersedes_id": old, "requires_ack": True, "file": base64.b64encode(a_policy()).decode()}
    assert c.post("/api/v1/library/documents", headers=hrm, json={**body, "version": 'x" evil'}).status_code == 422  # header-unsafe version
    new = c.post("/api/v1/library/documents", headers=hrm, json=body).json()["id"]
    try:
        write("update rag.documents set index_status='failed' where id=:i", i=new)
        assert c.post(f"/api/v1/library/documents/{new}/reindex", headers=hrm).json()["index_status"] == "queued"
        assert library.index_document(new) == 2
        assert sql("select count(*) from hr.notifications where ref=:r", r=f"policy:{new}")[0][0] > 0  # readers asked to confirm the new version
        assert c.post(f"/api/v1/library/documents/{new}/retire", headers=hrm).status_code == 200
        assert sql("select is_active from rag.documents where id=:i", i=new)[0][0] is False
        write("update rag.documents set index_status='failed' where id=:i", i=new)
        assert c.post(f"/api/v1/library/documents/{new}/reindex", headers=hrm).status_code == 409  # the version it replaced is no longer active
    finally:
        write("delete from hr.notifications where ref=:r", r=f"policy:{new}")
        write("delete from rag.documents where id=:i", i=new)
        write("update rag.documents set is_active=true where id=:i", i=old)


def test_every_programme_can_be_assigned(c):
    names = {p["name"]: p["mandatory"] for p in c.get("/api/v1/training/programmes", headers=login(c, "hr_executive")).json()}
    assert names and set(names.values()) == {True, False}  # skill-gap courses too, not only the mandatory ones
    assert c.get("/api/v1/training/programmes", headers=login(c, "employee")).status_code == 403
