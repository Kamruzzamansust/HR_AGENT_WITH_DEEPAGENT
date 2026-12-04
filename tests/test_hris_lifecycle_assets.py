"""HRIS phase H3b: document files (encrypted at rest, served only to the person and HR), assets, and the transfer proposal from the web."""
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import text

from fakes import scripted
from hr_agent.core import clock
from hr_agent.core.config import settings
from hr_agent.core.db import get_admin_engine as get_engine  # set-up and clean-up run as the owner; the API under test is hr_app
from hr_agent.main import create_app
from test_api import USERS, login, sql

PDF = b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\ntrailer << /Root 1 0 R >>\n%%EOF\n"


def write(q, **p):
    with get_engine().begin() as c:
        return c.execute(text(q), p).rowcount


def code_of(role):
    return sql("select e.code from hr.employees e join hr.users u on u.employee_id=e.id where lower(u.email)=lower(:e)", e=USERS[role])[0][0]


@pytest.fixture(scope="module")
def c():
    with TestClient(create_app(model=scripted(AIMessage("x")))) as client:
        yield client


@pytest.fixture
def files(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_DIR", str(tmp_path))
    return tmp_path


def upload(c, h, code, body=PDF, doc_type="test_contract", name="contract.pdf"):
    return c.post(f"/api/v1/employees/{code}/documents?doc_type={doc_type}&file_name={name}", headers={**h, "Content-Type": "application/octet-stream"}, content=body)


def test_document_is_encrypted_on_disk_and_only_the_person_and_hr_can_download_it(c, files):
    me = code_of("employee")
    r = upload(c, login(c, "hr_executive"), me)
    assert r.status_code == 201, r.text
    doc_id = r.json()["id"]
    try:
        stored = [p for p in Path(files).rglob("*") if p.is_file()]
        assert len(stored) == 1 and b"%PDF" not in stored[0].read_bytes()  # nothing readable at rest
        url = f"/api/v1/employees/{me}/documents/{doc_id}/file"
        own = c.get(url, headers=login(c, "employee"))
        assert own.status_code == 200 and own.content == PDF and own.headers["cache-control"] == "no-store"
        assert c.get(url, headers=login(c, "manager")).status_code == 404  # not their document, even if they are a manager
        assert c.get(url, headers=login(c, "hr_manager")).status_code == 200
        assert sql("select count(*) from audit.events where action='document.download' and target=:t", t=f"employee_document:{doc_id}")[0][0] == 1  # HR, not the owner
        docs = c.get(f"/api/v1/employees/{me}", headers=login(c, "employee")).json()["documents"]
        assert any(d["id"] == doc_id and d["file_name"] == "contract.pdf" for d in docs)
        again = upload(c, login(c, "hr_executive"), me)  # replacing keeps one record and one file
        assert again.json()["id"] == doc_id and len([p for p in Path(files).rglob("*") if p.is_file()]) == 1
    finally:
        write("delete from hr.employee_documents where id=:i", i=doc_id)


def test_only_pdf_jpeg_png_by_content_and_only_hr_uploads(c, files):
    me = code_of("employee")
    assert upload(c, login(c, "hr_executive"), me, body=b"#!/bin/sh\necho hi\n", name="contract.pdf").status_code == 422  # name says pdf, bytes do not
    assert upload(c, login(c, "hr_executive"), me, body=PDF, doc_type="Bad Type").status_code == 422
    assert upload(c, login(c, "employee"), me).status_code == 403
    assert not [p for p in Path(files).rglob("*") if p.is_file()]  # refused uploads leave no file behind


def test_asset_moves_from_stock_to_a_person_and_back(c):
    hr, me = login(c, "hr_executive"), code_of("employee")
    a = c.post("/api/v1/assets", headers=hr, json={"asset_tag": "TEST-LAP-1", "category": "laptop", "description": "Test laptop", "serial_no": "SN1"})
    assert a.status_code == 201, a.text
    aid = a.json()["id"]
    try:
        assert c.post("/api/v1/assets", headers=hr, json={"asset_tag": "test-lap-1", "category": "laptop", "description": "Again"}).status_code == 409
        assert c.post(f"/api/v1/assets/{aid}/assign", headers=hr, json={"employee_code": me}).json()["status"] == "assigned"
        assert c.post(f"/api/v1/assets/{aid}/assign", headers=hr, json={"employee_code": me}).status_code == 409  # already out
        assert c.post(f"/api/v1/assets/{aid}/retire", headers=hr).status_code == 409  # take it back first
        assert [x["asset_tag"] for x in c.get("/api/v1/assets/mine", headers=login(c, "employee")).json()] == ["TEST-LAP-1"]
        assert c.post(f"/api/v1/assets/{aid}/return", headers=hr, json={"note": "Returned in good condition"}).json()["status"] == "in_stock"
        hist = sql("select assigned_on, returned_on from hr.asset_assignments where asset_id=:i", i=aid)
        assert len(hist) == 1 and hist[0][1] is not None
        assert c.get("/api/v1/assets", headers=login(c, "employee")).status_code == 403
        assert c.post(f"/api/v1/assets/{aid}/retire", headers=hr).json()["status"] == "retired"
        assert c.post(f"/api/v1/assets/{aid}/assign", headers=hr, json={"employee_code": me}).status_code == 409  # a retired asset is not handed out
    finally:
        write("delete from hr.asset_assignments where asset_id=:i", i=aid)
        write("delete from hr.assets where id=:i", i=aid)


def test_transfer_proposal_from_the_web_waits_for_the_hr_manager(c):
    me = code_of("employee")
    to_dept = sql("select d.code from hr.departments d where d.id <> (select department_id from hr.employees where code=:c) order by d.id limit 1", c=me)[0][0]
    body = {"employee_code": me, "to_department_code": to_dept, "effective_date": (clock.today() + timedelta(days=10)).isoformat()}
    assert c.post("/api/v1/workflows/transfer/propose", headers=login(c, "employee"), json=body).status_code == 403
    r = c.post("/api/v1/workflows/transfer/propose", headers=login(c, "hr_executive"), json=body)
    assert r.status_code == 201, r.text
    ap = r.json()["approval_id"]
    try:
        assert sql("select status, type, required_role from approval.requests where id=:i", i=ap)[0] == ("pending", "transfer", "hr_manager")
        assert sql("select department_id from hr.employees where code=:c", c=me)[0][0] != sql("select id from hr.departments where code=:d", d=to_dept)[0][0]
    finally:
        write("delete from approval.requests where id=:i", i=ap)


def test_storage_keys_cannot_point_outside_the_storage_folder(files):
    from hr_agent.core import storage
    key = storage.put("employee_docs", b"x")
    assert storage.get(key) == b"x"
    for bad in ("../etc/passwd", "employee_docs/../../x", "/abs/path", "employee_docs/" + "z" * 32):
        with pytest.raises(ValueError):
            storage.get(bad)


def test_an_exit_cannot_complete_while_the_person_still_holds_assets(c):
    hr_mgr, hr = login(c, "hr_manager"), login(c, "hr_executive")
    eid, code = sql("select id, code from hr.employees where status='active' and code like 'EMP-%' order by id desc limit 1")[0]
    status = sql("select status, exit_date from hr.employees where id=:i", i=eid)[0]
    aid = c.post("/api/v1/assets", headers=hr, json={"asset_tag": "TEST-EXIT-1", "category": "laptop", "description": "Exit test"}).json()["id"]
    with get_engine().begin() as conn:
        wid = conn.execute(text("insert into hr.workflows (kind, employee_id, status, started_by_id, started_at, params) values "
                                "('offboarding', :e, 'open', :e, now(), cast(:p as json)) returning id"),
                           {"e": eid, "p": '{"last_working_day": "%s"}' % (clock.today() + timedelta(days=5)).isoformat()}).scalar_one()
        tid = conn.execute(text("insert into hr.hr_tasks (workflow, workflow_id, title, owner_department, related_employee_id, due_date, status) "
                                "values ('offboarding:test', :w, 'Return laptop and assets', 'IT', :e, :d, 'open') returning id"),
                           {"w": wid, "e": eid, "d": clock.today()}).scalar_one()
    try:
        assert c.post(f"/api/v1/assets/{aid}/assign", headers=hr, json={"employee_code": code}).status_code == 200
        preview = c.get(f"/api/v1/offboarding/preview?employee_code={code}&resignation_date={clock.today().isoformat()}", headers=hr).json()
        blocked = c.post(f"/api/v1/tasks/{tid}/complete", headers=hr_mgr, json={})
        assert blocked.status_code == 409 and "asset" in blocked.json()["detail"]
        assert sql("select status from hr.hr_tasks where id=:i", i=tid)[0][0] == "open"  # the task did not close either
        assert c.post(f"/api/v1/assets/{aid}/return", headers=hr, json={}).status_code == 200
        assert c.post(f"/api/v1/tasks/{tid}/complete", headers=hr_mgr, json={}).json()["workflow_completed"] is True
        assert preview["assets_to_return"] == 1
    finally:
        write("update hr.employees set status=:s, exit_date=:x where id=:i", s=status[0], x=status[1], i=eid)
        write("delete from hr.hr_tasks where workflow_id=:w", w=wid)
        write("delete from hr.workflows where id=:w", w=wid)
        write("delete from hr.asset_assignments where asset_id=:a", a=aid)
        write("delete from hr.assets where id=:a", a=aid)
        write("delete from hr.notifications where ref=:r", r=f"workflow:{wid}")


def test_bad_upload_headers_and_bad_phone_corrections_are_refused_cleanly(c, files):
    me, hr = code_of("employee"), login(c, "hr_executive")
    r = c.post(f"/api/v1/employees/{me}/documents?doc_type=test_contract&file_name=a.pdf", headers={**hr, "Content-Length": "lots"}, content=PDF)
    assert r.status_code < 500
    big = c.post(f"/api/v1/employees/{me}/documents?doc_type=test_contract&file_name=a.pdf", headers=hr, content=PDF + b"0" * (5 * 1024 * 1024))
    assert big.status_code == 413
    assert c.patch(f"/api/v1/employees/{me}", headers=hr, json={"phone": "call me maybe"}).status_code == 422
    write("delete from hr.employee_documents where employee_id=(select id from hr.employees where code=:c) and doc_type='test_contract'", c=me)
