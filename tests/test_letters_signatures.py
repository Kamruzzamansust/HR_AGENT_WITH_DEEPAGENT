"""Stage S4 part 1: letter templates, letters through approval, internal e-signature, policy confirm-by dates and signature-required policies.
All names and text are made up."""
import json
import re
from datetime import date, timedelta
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
from hr_agent.modules.knowledge import library
from hr_agent.modules.letters import service as letters
from hr_agent.modules.signatures import service as signatures

TODAY = date(2026, 11, 27)
USERS = json.loads(Path("data/seed_truth.json").read_text())["test_users"]
EMPLOYEE, HR_MANAGER, HR_EXEC = USERS["employee"], USERS["hr_manager"], USERS["hr_executive"]
TABLES = ("hr.signature_requests", "hr.letters", "hr.letter_templates", "hr.policy_acks", "hr.notifications", "approval.requests")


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


def name_of(email):
    return q("select full_name from hr.employees e join hr.users u on u.employee_id=e.id where lower(u.email)=:e", e=email.lower())[0][0]


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    mx = {t: q(f"select coalesce(max(id),0) from {t}")[0][0] for t in TABLES}
    yield
    for (k,) in q("select storage_key from hr.letters where id > :i and storage_key is not null", i=mx["hr.letters"]):
        storage.delete(k)
    with get_engine().begin() as c:
        c.execute(text("set local session_replication_role = replica"))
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


def latest_code(rid):
    body = q("select body from hr.notifications where ref=:r and title='Your signing code' order by id desc limit 1", r=f"signature:{rid}")[0][0]
    return re.search(r"\b(\d{6})\b", body).group(1)


def warning_template(c):
    call(c, letters.load_starters, ctx_of(HR_MANAGER))
    return next(t for t in call(c, letters.templates, ctx_of(HR_EXEC)) if t["key"] == "warning_letter")


WARNING = {"incident_date": "2026-11-20", "conduct": "Left the client site without notice", "expected": "Tell your manager before leaving"}


def issue_warning(c):
    tpl = warning_template(c)
    sent = call(c, letters.draft, ctx_of(HR_EXEC), tpl["id"], code_of(EMPLOYEE), WARNING)
    assert call(c, approvals.decide, ctx_of(HR_MANAGER), sent["approval_id"], "approve") == "approved"
    return sent["id"]


# ---- templates -------------------------------------------------------------------------------------------------------------------------------------
def test_templates_allow_only_known_placeholders_and_are_versioned(c):
    hrm = ctx_of(HR_MANAGER)
    body = "Dear {{ employee_name }}, your new shift starts on {{ start_on }}. Regards, {{ company_name }}"
    with pytest.raises(Forbidden):
        call(c, letters.save_template, ctx_of(HR_EXEC), "shift_notice", "Shift notice", body, [{"name": "start_on", "label": "Start date"}], False)
    for bad, fields in [("Dear {{ employee_name }} {{ salary_secret }} goodbye now", []),  # unknown placeholder
                        ("Dear {% for x in y %}{{ x }}{% endfor %} goodbye now", []),  # no logic
                        ("Dear {{ employee_name.__class__ }} goodbye now", []),  # no attribute access
                        (body, [{"name": "employee_name", "label": "Name"}])]:  # a built-in placeholder is not a field
        with pytest.raises(Invalid):
            call(c, letters.save_template, hrm, "shift_notice", "Shift notice", bad, fields, False)
    v1 = call(c, letters.save_template, hrm, "shift_notice", "Shift notice", body, [{"name": "start_on", "label": "Start date"}], False)
    v2 = call(c, letters.save_template, hrm, "shift_notice", "Shift notice", body + ".", [{"name": "start_on", "label": "Start date"}], True)
    assert (v1["version"], v2["version"]) == (1, 2)
    active = [t for t in call(c, letters.templates, ctx_of(HR_EXEC)) if t["key"] == "shift_notice"]
    assert [t["version"] for t in active] == [2]
    out = call(c, letters.preview, ctx_of(HR_EXEC), v2["id"], code_of(EMPLOYEE), {"start_on": "2026-12-01"})
    assert name_of(EMPLOYEE) in out["body"] and "2026-12-01" in out["body"] and out["requires_signature"]
    with pytest.raises(Invalid):  # every field filled, and no unknown ones
        call(c, letters.preview, ctx_of(HR_EXEC), v2["id"], code_of(EMPLOYEE), {})
    with pytest.raises(Invalid):
        call(c, letters.preview, ctx_of(HR_EXEC), v2["id"], code_of(EMPLOYEE), {"start_on": "x", "bonus": "1"})
    with pytest.raises(NotFound):  # an old version cannot be drafted from
        call(c, letters.preview, ctx_of(HR_EXEC), v1["id"], code_of(EMPLOYEE), {"start_on": "2026-12-01"})
    assert "shift_notice" not in call(c, letters.load_starters, hrm)["added"]  # starters never overwrite


# ---- letters: four-eyes, visibility, issue, sign --------------------------------------------------------------------------------------------------
def test_nobody_drafts_or_approves_a_letter_about_themselves_and_hr_execs_do_not_see_hr_managers(c):
    tpl = warning_template(c)
    with pytest.raises(NotAllowed):
        call(c, letters.draft, ctx_of(HR_EXEC), tpl["id"], code_of(HR_EXEC), WARNING)
    with pytest.raises(NotFound):
        call(c, letters.draft, ctx_of(HR_EXEC), tpl["id"], code_of(HR_MANAGER), WARNING)
    with pytest.raises(Forbidden):
        call(c, letters.draft, ctx_of(EMPLOYEE), tpl["id"], code_of(HR_EXEC), WARNING)
    sent = call(c, letters.draft, ctx_of(HR_MANAGER), tpl["id"], code_of(EMPLOYEE), WARNING)
    with pytest.raises(NotAllowed):  # the drafter cannot approve it
        call(c, approvals.decide, ctx_of(HR_MANAGER), sent["approval_id"], "approve")
    call(c, letters.cancel, ctx_of(HR_MANAGER), sent["id"])
    assert q("select status from hr.letters where id=:i", i=sent["id"])[0][0] == "cancelled"
    with pytest.raises(Conflict):
        call(c, letters.cancel, ctx_of(HR_MANAGER), sent["id"])


def test_an_approved_letter_is_issued_as_a_pdf_and_signed_with_name_and_code(c):
    emp, hre = hdr(c, EMPLOYEE), hdr(c, HR_EXEC)
    tpl = warning_template(c)
    r = c.post("/api/v1/letters", headers=hre, json={"template_id": tpl["id"], "employee_code": code_of(EMPLOYEE), "fields": WARNING})
    assert r.status_code == 201, r.text
    lid, aid = r.json()["id"], r.json()["approval_id"]
    assert c.get("/api/v1/letters/me", headers=emp).json() == []  # nothing until it is approved
    assert c.post(f"/api/v1/approvals/{aid}/decide", headers=hre, json={"decision": "approve"}).status_code in (403, 404)
    assert c.post(f"/api/v1/approvals/{aid}/decide", headers=hdr(c, HR_MANAGER), json={"decision": "approve"}).status_code == 200
    mine = c.get("/api/v1/letters/me", headers=emp).json()
    assert [m["id"] for m in mine] == [lid] and mine[0]["signature_status"] == "pending"
    pdf = c.get(f"/api/v1/letters/{lid}/file", headers=emp)
    assert pdf.content[:4] == b"%PDF" and signatures.sha256(pdf.content) == mine[0]["sha256"]
    assert c.get(f"/api/v1/letters/{lid}/file", headers=hdr(c, USERS["manager"])).status_code in (403, 404)  # the line manager does not get it

    sig = next(s for s in c.get("/api/v1/signatures/me", headers=emp).json() if s["kind"] == "letter" and s["subject_id"] == lid)
    rid = sig["id"]
    assert c.get(f"/api/v1/signatures/{rid}/file", headers=emp).content == pdf.content
    assert c.get(f"/api/v1/signatures/{rid}/file", headers=hre).status_code == 404  # only the signer opens it here
    assert c.post(f"/api/v1/signatures/{rid}/sign", headers=emp, json={"full_name": name_of(EMPLOYEE), "code": "123456"}).status_code == 422  # no code yet
    assert c.post(f"/api/v1/signatures/{rid}/code", headers=emp).status_code == 200
    code = latest_code(rid)
    wrong = f"{(int(code) + 1) % 10**6:06d}"
    assert c.post(f"/api/v1/signatures/{rid}/sign", headers=emp, json={"full_name": name_of(EMPLOYEE), "code": wrong}).status_code == 422
    assert q("select code_attempts from hr.signature_requests where id=:i", i=rid)[0][0] == 1  # the failed try was kept
    assert c.post(f"/api/v1/signatures/{rid}/sign", headers=emp, json={"full_name": "Someone Else", "code": code}).status_code == 422
    ok = c.post(f"/api/v1/signatures/{rid}/sign", headers=emp, json={"full_name": "  " + name_of(EMPLOYEE).upper() + " ", "code": code})
    assert ok.status_code == 200 and ok.json()["document_sha256"] == mine[0]["sha256"]
    assert c.post(f"/api/v1/signatures/{rid}/sign", headers=emp, json={"full_name": name_of(EMPLOYEE), "code": code}).status_code == 409
    row = q("select status, signed_name, signed_user_id, code_hash from hr.signature_requests where id=:i", i=rid)[0]
    assert row[0] == "signed" and row[1] == name_of(EMPLOYEE).upper() and row[2] == int(ctx_of(EMPLOYEE).user_id) and row[3] is None
    assert q("select signed_at is not null from hr.letters where id=:i", i=lid)[0][0]
    assert code not in q("select body from hr.notifications where ref=:r and title='Your signing code'", r=f"signature:{rid}")[0][0]  # the code is blanked
    ev = c.get(f"/api/v1/signatures/{rid}/evidence", headers=hre)
    assert ev.status_code == 200 and ev.json()["file_intact"] and ev.json()["signed_from"] is None  # the address is for the signer and the HR manager
    assert c.get(f"/api/v1/signatures/{rid}/evidence", headers=hdr(c, USERS["manager"])).status_code == 404
    assert q("select count(*) from audit.events where action='signature.sign' and target=:t", t=f"signature:{rid}")[0][0] == 1


def test_the_assistant_never_sees_the_letter_text(c):
    tpl = warning_template(c)
    sent = call(c, letters.draft, ctx_of(HR_EXEC), tpl["id"], code_of(EMPLOYEE), WARNING)
    assert "letter_details" in approvals.AGENT_HIDDEN
    seen = json.dumps(call(c, approvals.list_pending, ctx_of(HR_MANAGER), for_agent=True))
    assert str(sent["approval_id"]) in seen and "letter_details" not in seen and WARNING["conduct"] not in seen
    human = json.dumps(call(c, approvals.get, ctx_of(HR_MANAGER), sent["approval_id"]))
    assert WARNING["conduct"] in human  # the HR manager reads what they approve


def test_codes_expire_are_limited_and_a_changed_file_cannot_be_signed(c, monkeypatch):
    lid = issue_warning(c)
    emp = ctx_of(EMPLOYEE)
    rid = q("select signature_id from hr.letters where id=:i", i=lid)[0][0]
    for _ in range(signatures.CODES_PER_HOUR):
        call(c, signatures.send_code, emp, rid)
    with pytest.raises(Conflict):
        call(c, signatures.send_code, emp, rid)
    replaced = q("select count(*) from hr.notifications where ref=:r and body='Signing code replaced.'", r=f"signature:{rid}")[0][0]
    assert replaced == signatures.CODES_PER_HOUR - 1  # only the newest code is readable
    code = latest_code(rid)
    for _ in range(signatures.MAX_ATTEMPTS):
        with pytest.raises(Invalid):
            call(c, signatures.sign, emp, rid, name_of(EMPLOYEE), "000000" if code != "000000" else "111111")
    with pytest.raises(Invalid):  # locked: the right code no longer works either
        call(c, signatures.sign, emp, rid, name_of(EMPLOYEE), code)

    x("update hr.signature_requests set codes_sent=0, codes_window_at=null where id=:i", i=rid)
    call(c, signatures.send_code, emp, rid)
    later = clock.now() + timedelta(minutes=signatures.CODE_MINUTES + 1)
    monkeypatch.setattr(clock, "now", lambda: later)
    with pytest.raises(Invalid):
        call(c, signatures.sign, emp, rid, name_of(EMPLOYEE), latest_code(rid))
    monkeypatch.undo()
    monkeypatch.setattr(clock, "today", lambda: TODAY)

    call(c, signatures.send_code, emp, rid)
    key = q("select storage_key from hr.letters where id=:i", i=lid)[0][0]
    original = storage.get(key)
    x("update hr.letters set storage_key=:k where id=:i", k=storage.put("letters", original + b"\n% changed"), i=lid)
    try:
        with pytest.raises(Conflict):
            call(c, signatures.sign, emp, rid, name_of(EMPLOYEE), latest_code(rid))
        assert not call(c, signatures.evidence, emp, rid)["file_intact"]
    finally:
        storage.delete(q("select storage_key from hr.letters where id=:i", i=lid)[0][0])
        x("update hr.letters set storage_key=:k where id=:i", k=key, i=lid)
    assert q("select status from hr.signature_requests where id=:i", i=rid)[0][0] == "pending"


# ---- policies: confirm-by date, reminders, e-signature ------------------------------------------------------------------------------------------
@pytest.fixture
def policy():
    doc = q("select id from rag.documents where owner_employee_id is null and is_active and not requires_ack and 'employee' = any(allowed_roles) "
            "and file not like 'storage:%' order by id limit 1")[0][0]
    yield doc
    x("update rag.documents set requires_ack=false, ack_due_on=null, ack_signature=false where id=:d", d=doc)


def test_a_signature_required_policy_is_confirmed_only_by_signing(c, policy):
    hrm, emp = ctx_of(HR_MANAGER), ctx_of(EMPLOYEE)
    with pytest.raises(Invalid):
        call(c, library.set_requires_ack, hrm, policy, True, TODAY - timedelta(days=1))
    call(c, library.set_requires_ack, hrm, policy, True, TODAY + timedelta(days=10), True)
    with pytest.raises(Conflict):  # nothing changed
        call(c, library.set_requires_ack, hrm, policy, True, TODAY + timedelta(days=10), True)
    with pytest.raises(Invalid):
        call(c, library.acknowledge, emp, policy)
    rid = call(c, library.sign_request, emp, policy)["signature_id"]
    assert call(c, library.sign_request, emp, policy)["signature_id"] == rid  # the same request again
    call(c, signatures.send_code, emp, rid)
    call(c, signatures.sign, emp, rid, name_of(EMPLOYEE), latest_code(rid))
    assert q("select count(*) from hr.policy_acks where document_id=:d and employee_id=:e", d=policy, e=emp.employee_id)[0][0] == 1
    with pytest.raises(Conflict):
        call(c, library.sign_request, emp, policy)
    st = call(c, library.ack_status, hrm, policy)
    assert st["ack_signature"] and st["ack_due_on"] == "2026-12-07" and not st["overdue"]
    assert code_of(EMPLOYEE) not in {p["employee_code"] for p in st["pending"]}


def test_turning_the_signature_off_withdraws_open_requests(c, policy):
    hrm, hre = ctx_of(HR_MANAGER), ctx_of(HR_EXEC)
    x("update rag.documents set allowed_roles = allowed_roles || '{hr_executive}'::text[] where id=:d and not 'hr_executive' = any(allowed_roles)", d=policy)
    call(c, library.set_requires_ack, hrm, policy, True, None, True)
    rid = call(c, library.sign_request, hre, policy)["signature_id"]
    call(c, library.set_requires_ack, hrm, policy, True, None, False)
    assert q("select status from hr.signature_requests where id=:i", i=rid)[0][0] == "cancelled"
    assert call(c, library.acknowledge, hre, policy)["acknowledged"]
    with pytest.raises(Conflict, match="new version"):  # a click already counted: signing cannot be asked for afterwards
        call(c, library.set_requires_ack, hrm, policy, True, None, True)


def test_reminders_before_and_on_the_due_date_then_the_line_manager(c, policy, monkeypatch):
    due = TODAY + timedelta(days=3)
    call(c, library.set_requires_ack, ctx_of(HR_MANAGER), policy, True, due)
    emp = ctx_of(EMPLOYEE)
    mgr = q("select manager_id from hr.employees where id=:i", i=emp.employee_id)[0][0]

    def run_on(day):
        monkeypatch.setattr(clock, "today", lambda: day)
        return call(c, library.remind)

    assert run_on(TODAY - timedelta(days=1)) == 0  # not yet
    assert run_on(TODAY) > 0 and run_on(TODAY) == 0  # 3 days before, once
    assert run_on(TODAY + timedelta(days=1)) == 0  # already reminded
    assert q("select count(*) from hr.notifications where ref=:r and employee_id=:e", r=f"policy:{policy}:{due}:soon", e=emp.employee_id)[0][0] == 1
    assert run_on(due) > 0
    assert q("select count(*) from hr.notifications where ref=:r and employee_id=:e", r=f"policy:{policy}:{due}:due", e=emp.employee_id)[0][0] == 1
    assert run_on(due + timedelta(days=3)) > 0 and run_on(due + timedelta(days=3)) == 0  # the run after the due date was missed: it catches up
    note = q("select body from hr.notifications where ref=:r and employee_id=:m", r=f"policy:{policy}:{due}:overdue", m=mgr)[0][0]
    assert name_of(EMPLOYEE) in note
    assert run_on(due + timedelta(days=4)) == 0  # told once
    assert call(c, library.ack_status, ctx_of(HR_MANAGER), policy)["overdue"]
    later = due + timedelta(days=14)  # HR gives more time: readers are told, and reminded again for the new date
    n = q("select count(*) from hr.notifications where ref=:r and employee_id=:e", r=f"policy:{policy}", e=emp.employee_id)[0][0]
    call(c, library.set_requires_ack, ctx_of(HR_MANAGER), policy, True, later)
    assert q("select count(*) from hr.notifications where ref=:r and employee_id=:e", r=f"policy:{policy}", e=emp.employee_id)[0][0] == n + 1
    assert run_on(later) > 0
