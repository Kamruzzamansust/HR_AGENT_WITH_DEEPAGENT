"""Course enrolment, certificates and training budgets.

Enrolment: an employee asks for a course from the catalogue; their manager approves through the approval engine (the HR manager when they
have no manager). The approver sees the course's cost against the department's budget for the year. Approval creates the training record,
with the cost, which then counts as spend. Certificates: the employee uploads one (PDF or image, stored encrypted) for their own record;
that marks the course completed. Their manager and HR can download it. Budgets: the HR manager sets a yearly amount per department.
"""
from datetime import timedelta

import filetype
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac, storage
from hr_agent.core.errors import Conflict, DomainError, Invalid, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications

CERT_TYPES = {"application/pdf": "pdf", "image/png": "png", "image/jpeg": "jpg"}
ENROLMENT_DUE_DAYS = 90  # an approved course is due this many days after approval


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


# ---- catalogue and enrolment ----------------------------------------------------------------------
async def catalogue(ctx: HRRequestContext) -> list[dict]:
    """Every programme with its cost and provider, and the caller's own status for each (record, or a request waiting for approval)."""
    rbac.authorize(ctx, "training.enrol")
    async with db.session() as s:
        rows = (await s.execute(text(
            "select g.id, g.name, g.category, g.mandatory, g.duration_hours, g.cost, g.provider, "
            "(select t.status from hr.training_records t where t.program_id=g.id and t.employee_id=:me order by t.id desc limit 1), "
            "exists(select 1 from approval.requests q where q.type='training_enrolment' and q.status='pending' "
            "and (q.payload->>'employee_id')::int=:me and (q.payload->>'program_id')::int=g.id) "
            "from hr.training_programs g order by g.category, g.name"), {"me": ctx.employee_id})).all()
    return [{"program_id": r[0], "name": r[1], "category": r[2], "mandatory": r[3], "duration_hours": r[4], "cost": r[5], "provider": r[6],
             "my_status": r[7] or ("requested" if r[8] else None)} for r in rows]


async def request_enrolment(ctx: HRRequestContext, program_id: int, reason: str) -> dict:
    rbac.authorize(ctx, "training.enrol")
    reason = (reason or "").strip()
    if not 3 <= len(reason) <= 200:
        raise Invalid("Say in 3 to 200 characters why this course helps your work.")
    async with db.session() as s, s.begin():
        await s.execute(text("select pg_advisory_xact_lock(hashtext('hr.training_enrolment'), :e)"), {"e": ctx.employee_id})  # one request at a time per person
        g = (await s.execute(text("select id, name, cost from hr.training_programs where id=:i"), {"i": program_id})).first()
        if not g:
            raise NotFound("Course not found")
        if (await s.execute(text("select 1 from hr.training_records where employee_id=:e and program_id=:p"), {"e": ctx.employee_id, "p": program_id})).first():
            raise Conflict("You already have this course.")
        if (await s.execute(text("select 1 from approval.requests where type='training_enrolment' and status='pending' and (payload->>'employee_id')::int=:e "
                                 "and (payload->>'program_id')::int=:p"), {"e": ctx.employee_id, "p": program_id})).first():
            raise Conflict("Your request for this course is already waiting for approval.")
        mgr = (await s.execute(text("select e.manager_id, u.role from hr.employees e left join hr.users u on u.employee_id=e.manager_id and u.is_active "
                                    "where e.id=:e"), {"e": ctx.employee_id})).first()
        mgr = mgr[0] if mgr and "approval.decide" in rbac.PERMISSIONS.get(mgr[1] or "", set()) else None  # a manager who cannot decide: the HR manager does
        payload = {"employee_id": ctx.employee_id, "program_id": program_id, "cost": g[2], "year": clock.today().year, "reason": reason}
        req = await approvals.create(s, type_="training_enrolment", payload=payload, requested_by_id=ctx.employee_id,
                                     required_role="manager" if mgr else "hr_manager", approver_id=mgr)
        s.add(_audit(ctx, "training.request_enrolment", f"programme:{program_id}", {"approval_id": req.id}))
    return {"approval_id": req.id, "status": "pending", "approver": "your manager" if mgr else "the HR manager"}


async def _budget(s: AsyncSession, department_id: int, year: int) -> dict:
    """The department's budget, committed spend (approved enrolments) and pending requests for the year."""
    amount = (await s.execute(text("select amount from hr.training_budgets where department_id=:d and year=:y"), {"d": department_id, "y": year})).scalar()
    committed = (await s.execute(text(
        "select coalesce(sum(t.cost), 0) from hr.training_records t join hr.employees e on e.id=t.employee_id join approval.requests q on q.id=t.enrolment_approval_id "
        "where e.department_id=:d and (q.payload->>'year')::int=:y"), {"d": department_id, "y": year})).scalar_one()
    pending = (await s.execute(text(
        "select coalesce(sum((q.payload->>'cost')::int), 0) from approval.requests q join hr.employees e on e.id=(q.payload->>'employee_id')::int "
        "where q.type='training_enrolment' and q.status='pending' and e.department_id=:d and (q.payload->>'year')::int=:y"), {"d": department_id, "y": year})).scalar_one()
    return {"budget": amount, "committed": committed, "pending": pending, "remaining": None if amount is None else amount - committed}


async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    if (await s.execute(text("select 1 from hr.training_records where employee_id=:e and program_id=:g"), {"e": p["employee_id"], "g": p["program_id"]})).first():
        raise DomainError("the employee already has this course")
    rid = (await s.execute(text("insert into hr.training_records (employee_id, program_id, status, due_date, assigned_by_id, cost, enrolment_approval_id) "
                                "values (:e,:g,'not_started',:d,:a,:c,:q) returning id"),
                           {"e": p["employee_id"], "g": p["program_id"], "d": clock.today() + timedelta(days=ENROLMENT_DUE_DAYS), "a": approver_id,
                            "c": p["cost"], "q": req.id})).scalar_one()
    await notifications.notify(s, p["employee_id"], "training", "Course approved", "Your course request was approved. Upload the certificate when you finish.", f"training:{rid}")


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    return None  # a request reserves nothing


async def _describe(s: AsyncSession, req) -> dict:
    p = req.payload
    r = (await s.execute(text("select e.full_name, e.code, e.department_id, d.name, g.name, g.provider, g.duration_hours from hr.employees e join hr.departments d on d.id=e.department_id "
                              "join hr.training_programs g on g.id=:g where e.id=:e"), {"e": p["employee_id"], "g": p["program_id"]})).first()
    if not r:
        return {"summary": "Employee or course missing"}
    b = await _budget(s, r[2], p["year"])
    after = None if b["budget"] is None else b["budget"] - b["committed"] - p["cost"]
    return {"employee": f"{r[0]} ({r[1]})", "course": r[4], "provider": r[5], "hours": r[6], "cost": p["cost"], "reason": p["reason"],
            "department_budget": {"department": r[3], "year": p["year"], "budget": b["budget"], "committed": b["committed"], "remaining_after_this": after},
            "note": "No budget set for this department and year." if b["budget"] is None else ("This course goes over the budget." if after is not None and after < 0 else "")}


approvals.register("training_enrolment", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))


# ---- my training and certificates ------------------------------------------------------------------
async def my_training(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "training.enrol")
    async with db.session() as s:
        rows = (await s.execute(text("select t.id, g.name, t.status, t.due_date, t.completed_on, t.certificate_file is not null, t.certificate_expires from hr.training_records t "
                                     "join hr.training_programs g on g.id=t.program_id where t.employee_id=:me order by t.due_date desc"), {"me": ctx.employee_id})).all()
    return [{"record_id": r[0], "programme": r[1], "status": r[2], "due_date": r[3].isoformat(), "completed_on": r[4].isoformat() if r[4] else None,
             "has_certificate": r[5], "certificate_expires": r[6].isoformat() if r[6] else None} for r in rows]


async def upload_certificate(ctx: HRRequestContext, record_id: int, data: bytes, expires=None) -> dict:
    """The employee's own certificate (PDF, PNG or JPEG, checked from the bytes). Completes the course; a new upload replaces the old file."""
    rbac.authorize(ctx, "training.enrol")
    if len(data) > storage.MAX_BYTES:
        raise Invalid(f"The file is larger than {storage.MAX_BYTES // (1024 * 1024)} MB.")
    kind = filetype.guess(data)
    if kind is None or kind.mime not in CERT_TYPES:
        raise Invalid("The certificate must be a PDF, PNG or JPEG file.")
    if expires is not None and expires <= clock.today():
        raise Invalid("The expiry date must be in the future.")
    key = storage.put("certificates", data)
    try:
        async with db.session() as s, s.begin():
            r = (await s.execute(text("select certificate_file, status from hr.training_records where id=:i and employee_id=:me for update"),
                                 {"i": record_id, "me": ctx.employee_id})).first()
            if not r:
                raise NotFound("Training record not found")
            await s.execute(text("update hr.training_records set certificate_file=:f, certificate_expires=:x, status='completed', completed_on=coalesce(completed_on, :t) where id=:i"),
                            {"f": f"storage:{key}.{CERT_TYPES[kind.mime]}", "x": expires, "t": clock.today(), "i": record_id})
            s.add(_audit(ctx, "training.certificate_upload", f"training:{record_id}"))
    except Exception:
        storage.delete(key)
        raise
    if r[0]:
        storage.delete(r[0].removeprefix("storage:").rsplit(".", 1)[0])
    return {"record_id": record_id, "status": "completed"}


async def certificate(ctx: HRRequestContext, record_id: int) -> tuple[bytes, str]:
    """(bytes, file name) for the record's owner, their manager or HR. Every download is audited."""
    rbac.authorize(ctx, "training.enrol")
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select t.certificate_file, t.employee_id, e.manager_id, e.code from hr.training_records t join hr.employees e on e.id=t.employee_id "
                                  "where t.id=:i"), {"i": record_id})).first()
        if not r or not r[0] or not (ctx.employee_id in (r[1], r[2]) or rbac.can(ctx, "performance.read_all")):
            raise NotFound("Certificate not found")
        s.add(_audit(ctx, "training.certificate_download", f"training:{record_id}"))
    key, ext = r[0].removeprefix("storage:").rsplit(".", 1)
    return storage.get(key), f"{r[3]}-training-{record_id}-certificate.{ext}"


# ---- budgets --------------------------------------------------------------------------------------
async def set_budget(ctx: HRRequestContext, department_code: str, year: int, amount: int) -> dict:
    rbac.authorize(ctx, "training.budget")
    if amount < 0 or not 2000 <= year <= 2100:
        raise Invalid("The amount is 0 or more, for a year between 2000 and 2100.")
    async with db.session() as s, s.begin():
        dept = (await s.execute(text("select id from hr.departments where code=:c"), {"c": department_code.strip().upper()})).scalar()
        if not dept:
            raise NotFound("Department not found")
        await s.execute(text("insert into hr.training_budgets (department_id, year, amount, set_by_id, updated_at) values (:d,:y,:a,:b,:n) "
                             "on conflict (department_id, year) do update set amount=excluded.amount, set_by_id=excluded.set_by_id, updated_at=excluded.updated_at"),
                        {"d": dept, "y": year, "a": amount, "b": ctx.employee_id, "n": clock.now()})
        s.add(_audit(ctx, "training.budget_set", department_code.upper(), {"year": year, "amount": amount}))
    return {"department_code": department_code.upper(), "year": year, "amount": amount}


async def budget_report(ctx: HRRequestContext, year: int) -> list[dict]:
    """Every department's training budget, committed spend, pending requests and remaining amount for the year (HR)."""
    if not (rbac.can(ctx, "training.budget") or rbac.can(ctx, "performance.read_all")):
        rbac.authorize(ctx, "training.budget")
    if not 2000 <= year <= 2100:
        raise Invalid("Give a year between 2000 and 2100.")
    async with db.session() as s:  # the same sums as `_budget`, for every department in one query
        rows = (await s.execute(text(
            "select d.code, d.name, b.amount, coalesce(c.total, 0), coalesce(p.total, 0) from hr.departments d "
            "left join hr.training_budgets b on b.department_id=d.id and b.year=:y "
            "left join (select e.department_id, sum(t.cost) total from hr.training_records t join hr.employees e on e.id=t.employee_id "
            "           join approval.requests q on q.id=t.enrolment_approval_id where (q.payload->>'year')::int=:y group by 1) c on c.department_id=d.id "
            "left join (select e.department_id, sum((q.payload->>'cost')::int) total from approval.requests q join hr.employees e on e.id=(q.payload->>'employee_id')::int "
            "           where q.type='training_enrolment' and q.status='pending' and (q.payload->>'year')::int=:y group by 1) p on p.department_id=d.id "
            "order by d.name"), {"y": year})).all()
    return [{"department_code": r[0], "department": r[1], "year": year, "budget": r[2], "committed": r[3], "pending": r[4],
             "remaining": None if r[2] is None else r[2] - r[3]} for r in rows]


OVERDUE_COLUMNS = ("employee_code", "full_name", "department", "program", "status", "due_date", "days_overdue")


async def mandatory_training_report(ctx: HRRequestContext) -> dict:
    """Mandatory training not completed, per person (report library, S5): current staff, for HR (`performance.read_all`). Audited."""
    rbac.authorize(ctx, "performance.read_all")
    today = clock.today()
    async with db.session() as s, s.begin():
        rows = (await s.execute(text(
            "select e.code, e.full_name, d.name, p.name, t.status, t.due_date from hr.training_records t join hr.training_programs p on p.id=t.program_id "
            "join hr.employees e on e.id=t.employee_id left join hr.departments d on d.id=e.department_id "
            "where p.mandatory and t.status <> 'completed' and e.status in ('active','probation') order by t.due_date nulls last, e.code"))).all()
        s.add(_audit(ctx, "training.mandatory_report", "training_records", {"rows": len(rows)}))
    return {"columns": list(OVERDUE_COLUMNS),
            "rows": [[*r[:5], r[5].isoformat() if r[5] else None, max((today - r[5]).days, 0) if r[5] else None] for r in rows]}
