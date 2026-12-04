"""Grievance intake and routing. The assistant records a CATEGORY and routes it to a human officer; it never takes the story, investigates or judges.

Access: the employee sees their own cases, an assigned HR executive sees theirs, the HR manager sees all. Reads run under the no-login role
`hr_grievance_reader` with row-level security (migration 0005), so the database enforces it as well as this code. Every read is audited.
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, crypto, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.employees import masterdata
from hr_agent.modules.notifications import service as notifications

SEVERITY = {"Workplace harassment": "high", "Discrimination": "high", "Workplace safety": "high", "Manager-related issues": "medium", "Workplace conflict": "medium",
            "Unfair treatment": "medium", "Salary dispute": "low", "Other": "low"}
DIRECT_TO_MANAGER = {"Workplace harassment", "Discrimination"}  # Conduct policy: routed directly to designated HR officers
ACK_WORKING_DAYS = 2
GENERIC_SUMMARY = "Employee raised a concern in category '{c}'. Details are taken by the assigned HR officer in confidence."


async def _pick_officer(s: AsyncSession, category: str, complainant_id: int) -> int:
    """Harassment and discrimination go to the HR manager; everything else to the HR executive with the fewest unresolved cases. Never the complainant."""
    manager = "select e.id from hr.users u join hr.employees e on e.id=u.employee_id where u.role='hr_manager' and e.status in ('active','probation') and e.id <> :me order by e.id limit 1"
    execs = ("select e.id from hr.users u join hr.employees e on e.id=u.employee_id left join hr.grievances g on g.assigned_officer_id=e.id and g.status <> 'resolved' "
             "where u.role='hr_executive' and e.status in ('active','probation') and e.id <> :me group by e.id order by count(g.id), e.id limit 1")
    order = (manager, execs) if category in DIRECT_TO_MANAGER else (execs, manager)
    for sql in order:
        oid = (await s.execute(text(sql), {"me": complainant_id})).scalar()
        if oid:
            return oid
    raise Invalid("No HR officer is available to receive this. Please contact HR directly.")


async def register(ctx: HRRequestContext, category: str) -> dict:
    rbac.authorize(ctx, "grievance.register_self")
    if category not in SEVERITY:
        raise Invalid(f"Category must be one of: {', '.join(SEVERITY)}.")
    sev = SEVERITY[category]
    async with db.session() as s, s.begin():
        officer = await _pick_officer(s, category, ctx.employee_id)
        gid = (await s.execute(text("select nextval(pg_get_serial_sequence('hr.grievances','id'))"))).scalar_one()
        code = f"GRV-{gid:03d}"
        ack_by = await masterdata.add_working_days(s, clock.today(), ACK_WORKING_DAYS)
        await s.execute(text("insert into hr.grievances (id, case_code, employee_id, category, severity, status, assigned_officer_id, summary, created_at, acknowledge_by) "
                             "values (:i,:c,:e,:cat,:sev,'open',:o,:sum,:n,:a)"),
                        {"i": gid, "c": code, "e": ctx.employee_id, "cat": category, "sev": sev, "o": officer, "sum": GENERIC_SUMMARY.format(c=category), "n": clock.now(), "a": ack_by})
        await notifications.notify(s, ctx.employee_id, "grievance", "Your concern was recorded", f"Case {code} ({category}) was recorded and sent to an HR officer, who will acknowledge it by {ack_by.isoformat()}.", code)
        await notifications.notify(s, officer, "grievance", "New grievance assigned", f"Case {code} ({sev} severity) is assigned to you. Acknowledge it by {ack_by.isoformat()}.", code)
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="grievance.register", target=code, status="ok", meta={"category": category, "severity": sev}))
    return {"case_code": code, "category": category, "severity": sev, "status": "open", "acknowledge_by": ack_by,
            "message": "Your concern is recorded and routed to an HR officer. Do not put details in chat; the officer will take them from you in confidence."}


async def _read(ctx: HRRequestContext, where: str, params: dict) -> list[dict]:
    """Read cases under the row-level-security role: the database filters to what this caller may see, whatever the query says."""
    async with db.session() as s, s.begin():
        await s.execute(text("select set_config('app.role', :r, true)"), {"r": ctx.role})
        await s.execute(text("select set_config('app.employee_id', :e, true)"), {"e": str(ctx.employee_id)})
        await s.execute(text("SET LOCAL ROLE hr_grievance_reader"))
        rows = (await s.execute(text("select case_code, category, severity, status, created_at, acknowledged_at, acknowledge_by, resolved_at, assigned_officer_id, employee_id "
                                     f"from hr.grievances where {where} order by created_at desc, id desc limit 100"), params)).all()
    today = clock.today()
    return [{"case_code": r[0], "category": r[1], "severity": r[2], "status": r[3], "created_at": r[4], "acknowledged": r[5] is not None, "acknowledge_by": r[6],
             "acknowledge_overdue": r[5] is None and r[6] is not None and today > r[6], "resolved_at": r[7], "assigned_to_me": r[8] == ctx.employee_id, "_employee_id": r[9]} for r in rows]


async def _audit(ctx: HRRequestContext, action: str, target: str, n: int) -> None:
    async with db.session() as s, s.begin():
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta={"cases": n}))


async def my_cases(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "grievance.read_self")
    rows = await _read(ctx, "employee_id = :me", {"me": ctx.employee_id})
    await _audit(ctx, "grievance.read_own", "own cases", len(rows))
    return [{k: v for k, v in r.items() if k != "_employee_id"} for r in rows]


async def list_cases(ctx: HRRequestContext, *, status: str | None = None, for_agent: bool = False) -> list[dict]:
    """Cases an officer may work on. `for_agent` removes who raised them: the assistant sees case, category, severity and timing only."""
    perms = rbac.PERMISSIONS.get(ctx.role, set())
    if "grievance.read_all" not in perms:
        rbac.authorize(ctx, "grievance.read_assigned")
    where, params = ("true", {}) if "grievance.read_all" in perms else ("assigned_officer_id = :me", {"me": ctx.employee_id})
    where += " and employee_id <> :self"  # your own cases are under "my cases"; you never handle them
    params["self"] = ctx.employee_id
    if status:
        where += " and status = :st"; params["st"] = status
    rows = await _read(ctx, where, params)
    if not for_agent and rows:
        async with db.session() as s:
            codes = dict((await s.execute(text("select id, code from hr.employees where id = any(:ids)"), {"ids": [r["_employee_id"] for r in rows]})).all())
        for r in rows:
            r["employee_code"] = codes.get(r["_employee_id"])
    await _audit(ctx, "grievance.read", "case list", len(rows))
    return [{k: v for k, v in r.items() if k != "_employee_id"} for r in rows]


async def _officer_case(ctx: HRRequestContext, code: str) -> dict:
    """Read a case the caller may handle, through row-level security (for read-only views)."""
    rbac.authorize(ctx, "grievance.acknowledge")
    rows = await _read(ctx, "case_code = :c", {"c": (code or "").strip().upper()})
    if not rows:
        raise NotFound("Case not found")
    r = rows[0]
    if r["_employee_id"] == ctx.employee_id:
        raise NotAllowed("You cannot handle a case you raised yourself.")  # conflict of interest
    if ctx.role != "hr_manager" and not r["assigned_to_me"]:
        raise NotFound("Case not found")
    return r


async def _locked_case(s: AsyncSession, ctx: HRRequestContext, code: str):
    """The case row locked for a change, with the same checks as `_officer_case` made inside the writing transaction, so a reassignment or
    status change in between cannot slip past them."""
    rbac.authorize(ctx, "grievance.acknowledge")
    g = (await s.execute(text("select id, case_code, employee_id, assigned_officer_id, status, acknowledged_at, severity from hr.grievances where case_code=:c for update"),
                         {"c": (code or "").strip().upper()})).mappings().first()
    if not g:
        raise NotFound("Case not found")
    if g["employee_id"] == ctx.employee_id:
        raise NotAllowed("You cannot handle a case you raised yourself.")
    if ctx.role != "hr_manager" and g["assigned_officer_id"] != ctx.employee_id:
        raise NotFound("Case not found")
    return g


async def acknowledge(ctx: HRRequestContext, code: str) -> dict:
    async with db.session() as s, s.begin():
        g = await _locked_case(s, ctx, code)
        if g["acknowledged_at"] is not None:
            raise Conflict("Already acknowledged.")
        await s.execute(text("update hr.grievances set acknowledged_at=:n, status = case when status='open' then 'in_review' else status end where id=:i"), {"n": clock.now(), "i": g["id"]})
        await notifications.notify(s, g["employee_id"], "grievance", "Your concern was acknowledged", f"HR acknowledged case {g['case_code']} and will be in touch.", g["case_code"])
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="grievance.acknowledge", target=g["case_code"], status="ok", meta=None))
    return {"case_code": g["case_code"], "status": "in_review", "acknowledged": True}


async def set_status(ctx: HRRequestContext, code: str, status: str) -> dict:
    """Officers move a case along. Resolution is a human decision; the assistant has no tool for it."""
    if status not in ("in_review", "resolved"):
        raise Invalid("Status must be 'in_review' or 'resolved'.")
    async with db.session() as s, s.begin():
        g = await _locked_case(s, ctx, code)
        if g["status"] == "resolved":
            raise Conflict("The case is already resolved.")
        await s.execute(text("update hr.grievances set status=cast(:st as varchar), resolved_at = case when cast(:st as varchar)='resolved' then cast(:n as timestamptz) else resolved_at end, "
                             "acknowledged_at = coalesce(acknowledged_at, cast(:n as timestamptz)) where id=:i"), {"st": status, "n": clock.now(), "i": g["id"]})
        await notifications.notify(s, g["employee_id"], "grievance", f"Case {status.replace('_', ' ')}", f"Case {g['case_code']} is now {status.replace('_', ' ')}.", g["case_code"])
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=f"grievance.{status}", target=g["case_code"], status="ok", meta=None))
    return {"case_code": g["case_code"], "status": status}


# ---- the officer's case file (the console) ------------------------------------------------------------------------------------
async def case_file(ctx: HRRequestContext, code: str) -> dict:
    """One case for its officer or the HR manager: who raised it, and the confidential notes (decrypted here, never logged). Audited.
    The notes are read under the row-level-security role, so the database also limits them to the officer and the HR manager."""
    case = await _officer_case(ctx, code)
    async with db.session() as s, s.begin():
        who = (await s.execute(text("select e.code, e.full_name, d.name, o.full_name, g.id, o.code from hr.grievances g join hr.employees e on e.id=g.employee_id "
                                    "left join hr.departments d on d.id=e.department_id join hr.employees o on o.id=g.assigned_officer_id where g.case_code=:c"),
                               {"c": case["case_code"]})).first()
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="grievance.read_case", target=case["case_code"], status="ok", meta=None))
    async with db.session() as s, s.begin():
        await s.execute(text("select set_config('app.role', :r, true), set_config('app.employee_id', :e, true)"), {"r": ctx.role, "e": str(ctx.employee_id)})
        await s.execute(text("SET LOCAL ROLE hr_grievance_reader"))
        notes = (await s.execute(text("select n.body, n.created_at, n.author_id from hr.grievance_notes n where n.grievance_id=:g order by n.created_at, n.id"), {"g": who[4]})).all()
    async with db.session() as s:
        authors = dict((await s.execute(text("select id, full_name from hr.employees where id = any(:i)"), {"i": list({n[2] for n in notes})})).all()) if notes else {}
    return {**{k: v for k, v in case.items() if k != "_employee_id"}, "employee_code": who[0], "employee_name": who[1], "department": who[2], "officer": who[3],
            "officer_code": who[5], "notes": [{"body": crypto.decrypt(n[0]), "at": n[1], "author": authors.get(n[2], "")} for n in notes]}


async def add_note(ctx: HRRequestContext, code: str, body: str) -> dict:
    """A confidential note on the case file. Stored encrypted; the audit records that a note was added, not what it says.
    Notes may be added after resolution too (follow-up, appeal); they can never be edited or deleted."""
    body = body.strip()
    if len(body) < 3:
        raise Invalid("Write the note.")
    async with db.session() as s, s.begin():
        g = await _locked_case(s, ctx, code)
        await s.execute(text("insert into hr.grievance_notes (grievance_id, author_id, body, created_at) values (:g,:a,:b,:n)"),
                        {"g": g["id"], "a": ctx.employee_id, "b": crypto.encrypt(body[:4000]), "n": clock.now()})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="grievance.note", target=g["case_code"], status="ok", meta=None))
    return {"case_code": g["case_code"], "noted": True}


def _officer_roles() -> list[str]:
    return [r for r, perms in rbac.PERMISSIONS.items() if "grievance.read_assigned" in perms or "grievance.read_all" in perms]


async def reassign(ctx: HRRequestContext, code: str, officer_code: str) -> dict:
    """The HR manager moves an unresolved case to another officer (workload, conflict of interest). The new officer is told."""
    rbac.authorize(ctx, "grievance.read_all")
    async with db.session() as s, s.begin():
        g = await _locked_case(s, ctx, code)
        if g["status"] == "resolved":
            raise Conflict("A resolved case is not reassigned.")
        officer = (await s.execute(text("select e.id from hr.employees e join hr.users u on u.employee_id=e.id where e.code=:c and u.role = any(:r) "
                                        "and e.status in ('active','probation')"), {"c": officer_code.strip().upper(), "r": _officer_roles()})).scalar()
        if officer is None:
            raise Invalid("Assign the case to a current HR officer.")
        if officer == g["employee_id"]:
            raise Invalid("A case cannot be assigned to the person who raised it.")
        if officer == g["assigned_officer_id"]:
            raise Conflict("The case is already with that officer.")
        await s.execute(text("update hr.grievances set assigned_officer_id=:o where id=:i"), {"o": officer, "i": g["id"]})
        await notifications.notify(s, officer, "grievance", "Grievance assigned to you", f"Case {g['case_code']} ({g['severity']} severity) is now yours.", g["case_code"])
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="grievance.reassign", target=g["case_code"], status="ok", meta={"officer": officer_code.strip().upper()}))
    return {"case_code": g["case_code"], "reassigned": True}


async def officers(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "grievance.read_all")
    async with db.session() as s:
        rows = (await s.execute(text("select e.code, e.full_name from hr.employees e join hr.users u on u.employee_id=e.id where u.role = any(:r) "
                                     "and e.status in ('active','probation') order by e.full_name"), {"r": _officer_roles()})).all()
    return [{"employee_code": r[0], "full_name": r[1]} for r in rows]
