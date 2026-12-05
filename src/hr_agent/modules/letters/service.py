"""Letter templates and letters (stage S4). People only: the assistant has no tool here (the employment-verification draft in
`knowledge/letters.py` stays as it is).

- Templates (`letter.template`, the HR manager): plain text with `{{ placeholder }}` only, no other template syntax. Placeholders are the
  fixed `SYSTEM` ones filled from the record, plus up to `MAX_FIELDS` fields the drafter types (for example an effective date). Rendered
  in a sandbox. Saving makes a new version and retires the older ones; a letter keeps the version it was drafted from.
- Letters (`letter.generate`, HR): an HR executive (or the HR manager) drafts one for a person from a template; nobody drafts a letter
  about themselves. The HR manager approves on the Approvals page (approval type `letter`; a letter about an HR manager goes to their
  reporting manager; nobody approves a letter about themselves). Approval makes the PDF (`pdf.py`), stores it encrypted (area `letters`)
  with its SHA-256, and, when the template asks for it, a signature request (`modules/signatures`). The text is hidden from the assistant
  (`letter_details`). HR executives do not see the HR managers' own letters.
"""
import contextlib
import json
import re

from jinja2 import StrictUndefined, TemplateSyntaxError
from jinja2.sandbox import SandboxedEnvironment
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac, storage
from hr_agent.core.errors import Conflict, DomainError, Invalid, NotAllowed, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.models import ApprovalRequest
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.knowledge.letters import COMPANY
from hr_agent.modules.letters import pdf
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll.compensation import _approver
from hr_agent.modules.signatures import service as signatures

SYSTEM = ("employee_name", "employee_code", "designation", "department", "join_date", "manager_name", "company_name", "today")
MAX_FIELDS = 8
_NAME = re.compile(r"^[a-z][a-z_]{1,29}$")
_PLACE = re.compile(r"{{(.*?)}}", re.S)
_ENV = SandboxedEnvironment(undefined=StrictUndefined, autoescape=False)

STARTERS = [
    {"key": "experience_certificate", "name": "Experience certificate", "requires_signature": False,
     "fields": [{"name": "last_working_day", "label": "Last working day"}],
     "body": "To whom it may concern\n\nThis is to certify that {{ employee_name }} (employee code {{ employee_code }}) worked at {{ company_name }} "
             "as {{ designation }} in the {{ department }} department from {{ join_date }} to {{ last_working_day }}.\n\n"
             "We wish {{ employee_name }} every success.\n\nHuman Resources\n{{ company_name }}"},
    {"key": "salary_certificate", "name": "Salary certificate", "requires_signature": False,
     "fields": [{"name": "monthly_gross", "label": "Monthly gross salary (BDT)"}, {"name": "purpose", "label": "Requested for"}],
     "body": "To whom it may concern\n\nThis is to certify that {{ employee_name }} (employee code {{ employee_code }}) has worked at {{ company_name }} "
             "since {{ join_date }} and is now {{ designation }} in the {{ department }} department, with a monthly gross salary of "
             "BDT {{ monthly_gross }}.\n\nThis certificate is issued on request for {{ purpose }}.\n\nHuman Resources\n{{ company_name }}"},
    {"key": "appointment_letter", "name": "Appointment letter", "requires_signature": True,
     "fields": [{"name": "start_date", "label": "Start date"}, {"name": "monthly_gross", "label": "Monthly gross salary (BDT)"},
                {"name": "probation_months", "label": "Probation (months)"}],
     "body": "Dear {{ employee_name }}\n\nWe are pleased to appoint you as {{ designation }} in the {{ department }} department of {{ company_name }} "
             "from {{ start_date }}, at a monthly gross salary of BDT {{ monthly_gross }}. You will be on probation for {{ probation_months }} "
             "months and will report to {{ manager_name }}.\n\nYour terms of employment follow the company's service rules and policies.\n\n"
             "Please sign this letter in the HR system to accept the appointment.\n\nHuman Resources\n{{ company_name }}"},
    {"key": "warning_letter", "name": "Warning letter", "requires_signature": True,
     "fields": [{"name": "incident_date", "label": "Date of the incident"}, {"name": "conduct", "label": "What happened"},
                {"name": "expected", "label": "What is expected from now on"}],
     "body": "Dear {{ employee_name }}\n\nThis letter is a written warning about the following, on {{ incident_date }}: {{ conduct }}.\n\n"
             "From now on we expect: {{ expected }}. A repeat may lead to further disciplinary action under the company's service rules.\n\n"
             "Please sign this letter in the HR system to confirm you have received it. Signing confirms receipt, not agreement.\n\n"
             "Human Resources\n{{ company_name }}"},
]


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


def _check_template(body: str, fields: list[dict]) -> tuple[str, list[dict]]:
    body = (body or "").replace("\r\n", "\n").strip()
    if not 20 <= len(body) <= 8000:
        raise Invalid("A template is 20 to 8,000 characters.")
    if "{%" in body or "{#" in body:
        raise Invalid("Templates use {{ placeholder }} only: no other template syntax.")
    clean = []
    for f in fields or []:
        name, label = str(f.get("name", "")).strip(), " ".join(str(f.get("label", "")).split())
        if not _NAME.match(name) or name in SYSTEM or not 2 <= len(label) <= 60:
            raise Invalid("Each field has a lower-case name (letters and _, not a built-in placeholder) and a label of 2 to 60 characters.")
        clean.append({"name": name, "label": label})
    if len(clean) > MAX_FIELDS or len({f["name"] for f in clean}) != len(clean):
        raise Invalid(f"At most {MAX_FIELDS} fields, each with a different name.")
    allowed = set(SYSTEM) | {f["name"] for f in clean}
    for p in _PLACE.findall(body):
        if p.strip() not in allowed:
            raise Invalid(f"Unknown placeholder {{{{{p.strip()[:40]}}}}}: use {', '.join(sorted(allowed))}.")
    try:
        _ENV.parse(body)
    except TemplateSyntaxError as e:
        raise Invalid(f"The template does not read: {e.message}") from None
    return body, clean


def _tpl(r) -> dict:
    return {"id": r[0], "key": r[1], "version": r[2], "name": r[3], "body": r[4], "fields": list(r[5] or []), "requires_signature": r[6], "active": r[7]}


_TPL = "select id, key, version, name, body, fields, requires_signature, active from hr.letter_templates "


async def templates(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "letter.generate")
    async with db.session() as s:
        return [_tpl(r) for r in (await s.execute(text(_TPL + "where active order by name"))).all()]


async def save_template(ctx: HRRequestContext, key: str, name: str, body: str, fields: list[dict], requires_signature: bool) -> dict:
    """A new template, or a new version of one (same key): older versions stop being offered; letters keep theirs."""
    rbac.authorize(ctx, "letter.template")
    key, name = (key or "").strip(), " ".join((name or "").split())
    if not _NAME.match(key) or not 3 <= len(name) <= 80:
        raise Invalid("A template key is lower-case letters and _ (2 to 30), and a name is 3 to 80 characters.")
    body, fields = _check_template(body, fields)
    async with db.session() as s, s.begin():
        await s.execute(text("select pg_advisory_xact_lock(hashtext('hr.letter_templates:' || :k))"), {"k": key})
        v = (await s.execute(text("select coalesce(max(version),0)+1 from hr.letter_templates where key=:k"), {"k": key})).scalar_one()
        await s.execute(text("update hr.letter_templates set active=false where key=:k"), {"k": key})
        tid = (await s.execute(text("insert into hr.letter_templates (key, version, name, body, fields, requires_signature, active, created_by_id, created_at) "
                                    "values (:k,:v,:n,:b,cast(:f as jsonb),:r,true,:e,:t) returning id"),
                               {"k": key, "v": v, "n": name, "b": body, "f": _json(fields), "r": requires_signature, "e": ctx.employee_id, "t": clock.now()})).scalar_one()
        s.add(_audit(ctx, "letters.template_save", f"letter_template:{tid}", {"key": key, "version": v}))
    return {"id": tid, "key": key, "version": v, "name": name, "body": body, "fields": fields, "requires_signature": requires_signature, "active": True}


def _json(v) -> str:
    return json.dumps(v)


async def retire_template(ctx: HRRequestContext, key: str) -> dict:
    rbac.authorize(ctx, "letter.template")
    async with db.session() as s, s.begin():
        if not (await s.execute(text("update hr.letter_templates set active=false where key=:k and active"), {"k": key})).rowcount:
            raise NotFound("No active template with that key")
        s.add(_audit(ctx, "letters.template_retire", f"letter_template:{key}"))
    return {"key": key, "active": False}


async def load_starters(ctx: HRRequestContext) -> dict:
    """Common templates to start from (experience, salary, appointment, warning); only keys the company does not have yet."""
    rbac.authorize(ctx, "letter.template")
    added = []
    async with db.session() as s, s.begin():
        have = set((await s.execute(text("select distinct key from hr.letter_templates"))).scalars())
        for t in STARTERS:
            if t["key"] in have:
                continue
            done = (await s.execute(text("insert into hr.letter_templates (key, version, name, body, fields, requires_signature, active, created_by_id, created_at) "
                                         "values (:k,1,:n,:b,cast(:f as jsonb),:r,true,:e,:t) on conflict do nothing"),  # two clicks at once
                                    {"k": t["key"], "n": t["name"], "b": t["body"], "f": _json(t["fields"]), "r": t["requires_signature"], "e": ctx.employee_id,
                                     "t": clock.now()})).rowcount
            if done:
                added.append(t["key"])
        s.add(_audit(ctx, "letters.template_starters", "letter_templates", {"added": added}))
    return {"added": added}


# ---- drafting ---------------------------------------------------------------------------------------------------------------------------------
async def _values(s: AsyncSession, employee_id: int) -> dict:
    r = (await s.execute(text("select e.full_name, e.code, g.title, d.name, e.join_date, m.full_name from hr.employees e "
                              "left join hr.designations g on g.id=e.designation_id left join hr.departments d on d.id=e.department_id "
                              "left join hr.employees m on m.id=e.manager_id where e.id=:i"), {"i": employee_id})).first()
    return {"employee_name": r[0], "employee_code": r[1], "designation": r[2] or "", "department": r[3] or "", "join_date": r[4].isoformat(),
            "manager_name": r[5] or "", "company_name": COMPANY, "today": clock.today().isoformat()}


def _fill(tpl: dict, given: dict) -> dict:
    given = {k: " ".join(str(v).split()) for k, v in (given or {}).items()}
    names = {f["name"] for f in tpl["fields"]}
    if set(given) - names:
        raise Invalid(f"This template has no field {sorted(set(given) - names)[0]!r}.")
    for f in tpl["fields"]:
        if not 1 <= len(given.get(f["name"], "")) <= 300:
            raise Invalid(f"Fill in {f['label']} (up to 300 characters).")
    return given


async def _render(s: AsyncSession, template_id: int, employee_code: str, fields: dict) -> tuple[dict, int, str, dict]:
    tpl = (await s.execute(text(_TPL + "where id=:i"), {"i": template_id})).first()
    if tpl is None or not tpl[7]:
        raise NotFound("No active template with that id")
    tpl = _tpl(tpl)
    eid = (await s.execute(text("select id from hr.employees where code=:c"), {"c": (employee_code or "").strip().upper()})).scalar()
    if eid is None:
        raise NotFound("Employee not found")
    given = _fill(tpl, fields)
    body = _ENV.from_string(tpl["body"]).render(**await _values(s, eid), **given)
    return tpl, eid, body, given


async def preview(ctx: HRRequestContext, template_id: int, employee_code: str, fields: dict) -> dict:
    rbac.authorize(ctx, "letter.generate")
    async with db.session() as s:
        tpl, eid, body, _ = await _render(s, template_id, employee_code, fields)
        await _visible(s, ctx, eid)
    return {"template": tpl["name"], "body": body, "requires_signature": tpl["requires_signature"]}


async def _visible(s: AsyncSession, ctx: HRRequestContext, eid: int) -> None:
    """HR executives do not work on the HR managers' own letters."""
    if ctx.role != "hr_manager" and (await s.execute(text("select 1 from hr.users where employee_id=:e and role='hr_manager'"), {"e": eid})).first():
        raise NotFound("Employee not found")


async def draft(ctx: HRRequestContext, template_id: int, employee_code: str, fields: dict) -> dict:
    rbac.authorize(ctx, "letter.generate")
    async with db.session() as s, s.begin():
        tpl, eid, body, given = await _render(s, template_id, employee_code, fields)
        await _visible(s, ctx, eid)
        if eid == ctx.employee_id:
            raise NotAllowed("You cannot draft a letter about yourself.")
        lid = (await s.execute(text("insert into hr.letters (employee_id, template_id, fields, body, status, drafted_by_id, created_at) "
                                    "values (:e,:t,cast(:f as jsonb),:b,'pending',:d,:n) returning id"),
                               {"e": eid, "t": tpl["id"], "f": _json(given), "b": body, "d": ctx.employee_id, "n": clock.now()})).scalar_one()
        try:
            approver = await _approver(s, eid)
        except Invalid:
            raise Invalid("This person is an HR manager: their letter goes to their reporting manager, and they have none who can approve. Set one first.") from None
        req = await approvals.create(s, type_="letter", payload={"letter_id": lid, "employee_id": eid, "template_id": tpl["id"]},
                                     requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=approver)
        await s.execute(text("update hr.letters set approval_id=:a where id=:i"), {"a": req.id, "i": lid})
        s.add(_audit(ctx, "letters.draft", f"letter:{lid}", {"template": tpl["key"], "version": tpl["version"]}))
    return {"id": lid, "status": "pending", "approval_id": req.id}


async def cancel(ctx: HRRequestContext, letter_id: int) -> dict:
    """The drafter withdraws a letter that is still waiting for approval."""
    rbac.authorize(ctx, "letter.generate")
    async with db.session() as s, s.begin():
        ap = (await s.execute(text("select a.id from approval.requests a join hr.letters l on l.approval_id=a.id where l.id=:i and l.drafted_by_id=:d "
                                   "and a.status='pending' for update of a"), {"i": letter_id, "d": ctx.employee_id})).scalar()
        if ap is None:
            raise Conflict("No letter of yours with that id is waiting for approval.")
        await approvals.close(s, await s.get(ApprovalRequest, ap), "cancelled")
        s.add(_audit(ctx, "letters.cancel", f"letter:{letter_id}"))
    return {"id": letter_id, "status": "cancelled"}


_LET = ("select l.id, x.code, x.full_name, t.name, t.version, l.status, l.created_at, l.issued_at, l.signature_id, l.signed_at, t.requires_signature, "
        "l.sha256, l.employee_id, (select s.status from hr.signature_requests s where s.id=l.signature_id) "
        "from hr.letters l join hr.employees x on x.id=l.employee_id join hr.letter_templates t on t.id=l.template_id ")


def _letter(r) -> dict:
    return {"id": r[0], "employee_code": r[1], "employee_name": r[2], "template": r[3], "template_version": r[4], "status": r[5],
            "created_at": r[6].isoformat(), "issued_at": r[7].isoformat() if r[7] else None, "signature_id": r[8],
            "signed_at": r[9].isoformat() if r[9] else None, "requires_signature": r[10], "sha256": r[11], "signature_status": r[13]}


async def listing(ctx: HRRequestContext, status: str | None = None) -> list[dict]:
    rbac.authorize(ctx, "letter.generate")
    hide = "" if ctx.role == "hr_manager" else "and not exists (select 1 from hr.users u where u.employee_id=l.employee_id and u.role='hr_manager') "
    async with db.session() as s:
        rows = (await s.execute(text(_LET + "where (cast(:st as text) is null or l.status=:st) " + hide + "order by l.created_at desc, l.id desc limit 300"),
                                {"st": status})).all()
    return [_letter(r) for r in rows]


async def mine(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "signature.self")
    async with db.session() as s:
        rows = (await s.execute(text(_LET + "where l.employee_id=:e and l.status='issued' order by l.issued_at desc limit 100"), {"e": ctx.employee_id})).all()
    return [_letter(r) for r in rows]


async def file(ctx: HRRequestContext, letter_id: int) -> tuple[bytes, str]:
    """An issued letter's PDF: the person's own, or HR's. Others' downloads are audited."""
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select l.employee_id, l.storage_key, l.status, x.code from hr.letters l join hr.employees x on x.id=l.employee_id where l.id=:i"),
                             {"i": letter_id})).first()
        if r is None or r[2] != "issued":
            raise NotFound("Letter not found")
        if r[0] == ctx.employee_id:
            rbac.authorize(ctx, "signature.self")  # the same right as listing one's own letters
        else:
            rbac.authorize(ctx, "letter.generate")
            await _visible(s, ctx, r[0])
            s.add(_audit(ctx, "letters.download", f"letter:{letter_id}"))
    return storage.get(r[1]), f"letter-{r[3]}-{letter_id}.pdf"


# ---- approval handler: letter --------------------------------------------------------------------------------------------------------------------
async def _lock(s: AsyncSession, req):
    r = (await s.execute(text("select l.employee_id, l.status, l.body, l.template_id, t.name, t.requires_signature from hr.letters l "
                              "join hr.letter_templates t on t.id=l.template_id where l.id=:i for update of l"), {"i": req.payload["letter_id"]})).first()
    if r is None:
        raise DomainError("letter no longer exists")
    if (r[0], r[3]) != (req.payload["employee_id"], req.payload["template_id"]):
        raise Conflict("The letter does not match the approval request")
    if r[1] != "pending":
        raise Conflict(f"The letter is already {r[1]}")
    return r


async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    eid, _, body, _, name, needs_sign = await _lock(s, req)
    if approver_id == eid:
        raise NotAllowed("You cannot approve a letter about yourself.")
    lid, today = req.payload["letter_id"], clock.today()
    data = pdf.render(COMPANY, today, body, f"L-{lid}")
    key = storage.put("letters", data)
    try:
        h = signatures.sha256(data)
        sig = await signatures.request(s, "letter", lid, eid, name, data) if needs_sign else None
        await s.execute(text("update hr.letters set status='issued', storage_key=:k, sha256=:h, signature_id=:g, issued_at=:t where id=:i"),
                        {"k": key, "h": h, "g": sig, "t": clock.now(), "i": lid})
        if not needs_sign:
            await notifications.notify(s, eid, "letter", "A letter for you", f"{name}: open My letters to read it.", f"letter:{lid}")
    except BaseException:
        with contextlib.suppress(OSError):
            storage.delete(key)  # nothing points at it
        raise


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    await _lock(s, req)
    await s.execute(text("update hr.letters set status=:st where id=:i"), {"st": status, "i": req.payload["letter_id"]})


async def _describe(s: AsyncSession, req) -> dict:
    r = (await s.execute(text("select x.code, x.full_name, t.name, t.version, t.requires_signature, l.body from hr.letters l join hr.employees x on x.id=l.employee_id "
                              "join hr.letter_templates t on t.id=l.template_id where l.id=:i"), {"i": req.payload["letter_id"]})).first()
    if r is None:
        return {"summary": "Letter (record missing)"}
    return {"employee_code": r[0], "employee_name": r[1], "letter": f"{r[2]} (version {r[3]})", "signature": "asked for" if r[4] else "not needed",
            "letter_details": {"text": r[5]}, "note": "Approving issues the PDF to the person."}


async def _signed(s: AsyncSession, sig: dict) -> None:
    await s.execute(text("update hr.letters set signed_at=:t where id=:i"), {"t": sig["signed_at"], "i": sig["subject_id"]})


async def _letter_file(s: AsyncSession, letter_id: int) -> bytes:
    key = (await s.execute(text("select storage_key from hr.letters where id=:i and status='issued'"), {"i": letter_id})).scalar()
    if key is None:
        raise NotFound("Letter not found")
    return storage.get(key)


approvals.register("letter", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
signatures.register("letter", signatures.Subject(file=_letter_file, on_signed=_signed))
