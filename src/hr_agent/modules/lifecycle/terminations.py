"""Termination workflow: the line manager requests, HR reviews, the HR manager decides.

1. A manager asks to end a direct report's employment (reason, details, last working day, notice worked or paid in lieu). Status `requested`.
2. An HR colleague reviews it: forwards it to the HR manager through the approval engine (`forwarded`) or declines it with a note (`declined`).
   When the person or the requester is an HR manager, another active HR manager is named to decide, so neither sees it in their inbox
   nor decides it; with no such person, HR escalates outside the system. HR never sees a request about themselves.
3. On approval the exit date and an employment-history 'termination' row are recorded and the offboarding checklist opens with the separation type
   (misconduct gives 'dismissal', any other reason 'termination'). The employee becomes 'terminated' when the last checklist task is done.
The requester can withdraw while it is still open. The assistant has no tool here: ending someone's employment is a people decision.
"""
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotAllowed, NotFound
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.models import ApprovalRequest
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.lifecycle import service as lifecycle
from hr_agent.modules.notifications import service as notifications

REASONS = ("misconduct", "performance", "redundancy", "other")
NOTICE = ("worked", "paid")
OPEN = ("requested", "forwarded")
MAX_BACKDATE_DAYS = 30
MAX_LEAD_DAYS = 180


def separation_type(reason: str) -> str:
    return "dismissal" if reason == "misconduct" else "termination"


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


async def _hr_people(s: AsyncSession) -> list[int]:
    return list((await s.execute(text("select employee_id from hr.users where role in ('hr_executive','hr_manager') and is_active"))).scalars())


async def request(ctx: HRRequestContext, employee_code: str, reason: str, details: str, last_working_day: date, notice: str) -> dict:
    rbac.authorize(ctx, "lifecycle.request_termination")
    details = (details or "").strip()
    if reason not in REASONS:
        raise Invalid(f"The reason is one of: {', '.join(REASONS)}.")
    if notice not in NOTICE:
        raise Invalid("Notice is 'worked' or 'paid' (paid in lieu).")
    if len(details) < 20:
        raise Invalid("Describe what happened in at least 20 characters: HR needs the facts to review it.")
    today = clock.today()
    if not today - timedelta(days=MAX_BACKDATE_DAYS) <= last_working_day <= today + timedelta(days=MAX_LEAD_DAYS):
        raise Invalid(f"The last working day must be within {MAX_BACKDATE_DAYS} days before and {MAX_LEAD_DAYS} days after today.")
    async with db.session() as s, s.begin():
        emp = await lifecycle._employee(s, employee_code)
        if emp["manager_id"] != ctx.employee_id:
            raise NotFound("Employee not found")  # managers see only their direct reports
        if emp["status"] not in ("active", "probation"):
            raise Invalid(f"{emp['code']} is '{emp['status']}', not an active employee.")
        if last_working_day < emp["join_date"]:
            raise Invalid("The last working day is before the join date.")
        if (await s.execute(text("select 1 from hr.terminations where employee_id=:e and status in ('requested','forwarded')"), {"e": emp["id"]})).first():
            raise Conflict(f"{emp['code']} already has an open termination request.")
        now = clock.now()
        tid = (await s.execute(text(
            "insert into hr.terminations (employee_id, requested_by_id, reason, details, last_working_day, notice, status, created_at, updated_at) "
            "values (:e,:r,:why,:d,:l,:n,'requested',:now,:now) returning id"),
            {"e": emp["id"], "r": ctx.employee_id, "why": reason, "d": details[:2000], "l": last_working_day, "n": notice, "now": now})).scalar_one()
        await notifications.notify_many(s, [i for i in await _hr_people(s) if i != emp["id"]], "workflow", "Termination request",
                                        f"A manager asked to end the employment of {emp['code']}. Review it on the Terminations page.", f"termination:{tid}")
        s.add(_audit(ctx, "lifecycle.request_termination", emp["code"], {"termination_id": tid, "reason": reason}))
    return {"id": tid, "status": "requested", "employee_code": emp["code"]}


def _scope(ctx: HRRequestContext) -> tuple[str, dict]:
    """HR sees every request except one about themselves; a manager sees the ones they made."""
    if "lifecycle.read_all" in rbac.PERMISSIONS.get(ctx.role, set()):
        return "t.employee_id <> :me", {"me": ctx.employee_id}
    rbac.authorize(ctx, "lifecycle.request_termination")
    return "t.requested_by_id = :me", {"me": ctx.employee_id}


async def listing(ctx: HRRequestContext) -> list[dict]:
    cond, p = _scope(ctx)
    async with db.session() as s:
        rows = (await s.execute(text(
            "select t.id, e.code, e.full_name, t.reason, t.details, t.last_working_day, t.notice, t.status, t.hr_note, r.full_name, v.full_name, t.created_at, "
            "       t.requested_by_id = :self "
            "from hr.terminations t join hr.employees e on e.id=t.employee_id join hr.employees r on r.id=t.requested_by_id "
            f"left join hr.employees v on v.id=t.reviewed_by_id where {cond} order by t.status in ('requested','forwarded') desc, t.id desc limit 200"),
            {**p, "self": ctx.employee_id})).all()
    return [{"id": r[0], "employee_code": r[1], "employee_name": r[2], "reason": r[3], "details": r[4], "last_working_day": r[5].isoformat(), "notice": r[6],
             "status": r[7], "hr_note": r[8], "requested_by": r[9], "reviewed_by": r[10], "created_at": r[11].isoformat(), "mine": r[12],
             "separation_type": separation_type(r[3])} for r in rows]


async def _open(s: AsyncSession, tid: int):
    t = (await s.execute(text("select t.id, t.employee_id, t.requested_by_id, t.reason, t.status, t.approval_id, e.code, e.manager_id, u.role, ru.role requester_role "
                              "from hr.terminations t join hr.employees e on e.id=t.employee_id left join hr.users u on u.employee_id=e.id "
                              "left join hr.users ru on ru.employee_id=t.requested_by_id where t.id=:i for update of t"),
                         {"i": tid})).mappings().first()
    if not t:
        raise NotFound("Termination request not found")
    return t


async def review(ctx: HRRequestContext, tid: int, decision: str, hr_note: str) -> dict:
    """HR forwards the request to the decider, or declines it. HR never decides it alone."""
    rbac.authorize(ctx, "lifecycle.propose")
    hr_note = (hr_note or "").strip()
    if decision not in ("forward", "decline"):
        raise Invalid("The decision is 'forward' or 'decline'.")
    if len(hr_note) < 5:
        raise Invalid("Add a short HR note (at least 5 characters).")
    async with db.session() as s, s.begin():
        t = await _open(s, tid)
        if t["status"] != "requested":
            raise Conflict(f"This request is already {t['status']}.")
        if ctx.employee_id in (t["employee_id"], t["requested_by_id"]):
            raise NotFound("Termination request not found") if ctx.employee_id == t["employee_id"] else NotAllowed("Another HR colleague must review this request.")
        approval_id, status = None, "declined"
        if decision == "forward":
            approver = None
            if "hr_manager" in (t["role"], t["requester_role"]):
                # the person or the requester is an HR manager: name another one, so neither sees it in their inbox nor decides it
                approver = (await s.execute(text(
                    "select u.employee_id from hr.users u join hr.employees e on e.id=u.employee_id where u.role='hr_manager' and u.is_active "
                    "and e.status in ('active','probation') and u.employee_id <> all(:x) order by u.employee_id limit 1"),
                    {"x": [t["employee_id"], t["requested_by_id"], ctx.employee_id]})).scalar()
                if approver is None:
                    raise Invalid("No other HR manager can decide this request; escalate it outside the system.")
            req = await approvals.create(s, type_="termination", payload={"termination_id": tid, "employee_code": t["code"], "reason": t["reason"]},
                                         requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=approver)
            approval_id, status = req.id, "forwarded"
        await s.execute(text("update hr.terminations set status=:st, hr_note=:n, reviewed_by_id=:me, approval_id=:a, updated_at=:now where id=:i"),
                        {"st": status, "n": hr_note[:1000], "me": ctx.employee_id, "a": approval_id, "now": clock.now(), "i": tid})
        await notifications.notify(s, t["requested_by_id"], "workflow", f"Termination request {status}",
                                   f"Your request about {t['code']} was {'sent to the HR manager to decide' if status == 'forwarded' else 'declined by HR'}.", f"termination:{tid}")
        s.add(_audit(ctx, f"lifecycle.termination_{status}", t["code"], {"termination_id": tid, "approval_id": approval_id}))
    return {"id": tid, "status": status, "approval_id": approval_id}


async def withdraw(ctx: HRRequestContext, tid: int) -> dict:
    async with db.session() as s, s.begin():
        t = await _open(s, tid)
        if t["requested_by_id"] != ctx.employee_id:
            raise NotFound("Termination request not found")
        if t["status"] not in OPEN:
            raise Conflict(f"This request is already {t['status']}.")
        await s.execute(text("update hr.terminations set status='withdrawn', updated_at=:now where id=:i"), {"now": clock.now(), "i": tid})
        if t["approval_id"]:
            req = (await s.execute(text("select id from approval.requests where id=:a and status='pending' for update"), {"a": t["approval_id"]})).first()
            if req:  # close the pending decision too; its on_closed sees 'withdrawn' and leaves the row alone
                await approvals.close(s, await s.get(ApprovalRequest, req[0]), "cancelled", reason="Withdrawn by the requester")
        s.add(_audit(ctx, "lifecycle.termination_withdrawn", t["code"], {"termination_id": tid}))
    return {"id": tid, "status": "withdrawn"}


async def from_discipline(s: AsyncSession, ctx: HRRequestContext, employee_id: int, case_id: int, last_working_day: date) -> tuple[int, int]:
    """A dismissal decided in a disciplinary case (`modules/discipline`). The case was the review, so the request goes straight to another
    HR manager to approve (never the decider or the person). Details name only the case: the file stays in the case."""
    code = (await s.execute(text("select code from hr.employees where id=:i"), {"i": employee_id})).scalar_one()
    emp = await lifecycle._employee(s, code, lock=True)
    if emp["status"] not in ("active", "probation"):
        raise Invalid(f"{emp['code']} is '{emp['status']}', not an active employee.")
    today = clock.today()
    if not today - timedelta(days=MAX_BACKDATE_DAYS) <= last_working_day <= today + timedelta(days=MAX_LEAD_DAYS) or last_working_day < emp["join_date"]:
        raise Invalid(f"The last working day must be within {MAX_BACKDATE_DAYS} days before and {MAX_LEAD_DAYS} days after today, and after the join date.")
    if (await s.execute(text("select 1 from hr.terminations where employee_id=:e and status in ('requested','forwarded')"), {"e": emp["id"]})).first():
        raise Conflict(f"{emp['code']} already has an open termination request.")
    approver = (await s.execute(text(
        "select u.employee_id from hr.users u join hr.employees e on e.id=u.employee_id where u.role='hr_manager' and u.is_active "
        "and e.status in ('active','probation') and u.employee_id <> all(:x) order by u.employee_id limit 1"), {"x": [emp["id"], ctx.employee_id]})).scalar()
    if approver is None:
        raise Invalid("No other HR manager can approve the dismissal; escalate it outside the system.")
    now = clock.now()
    tid = (await s.execute(text(
        "insert into hr.terminations (employee_id, requested_by_id, reason, details, last_working_day, notice, status, hr_note, reviewed_by_id, created_at, updated_at) "
        "values (:e,:r,'misconduct',:d,:l,'worked','forwarded',:n,:r,:now,:now) returning id"),
        {"e": emp["id"], "r": ctx.employee_id, "d": f"Dismissal decided in disciplinary case {case_id} after the enquiry.", "l": last_working_day,
         "n": "From a disciplinary case: the file is with the HR managers.", "now": now})).scalar_one()
    req = await approvals.create(s, type_="termination", payload={"termination_id": tid, "employee_code": emp["code"], "reason": "misconduct"},
                                 requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=approver)
    await s.execute(text("update hr.terminations set approval_id=:a where id=:i"), {"a": req.id, "i": tid})
    s.add(_audit(ctx, "lifecycle.termination_forwarded", emp["code"], {"termination_id": tid, "approval_id": req.id, "case_id": case_id}))
    return tid, req.id


# ---- approval-engine handlers ---------------------------------------------------------------------------------------------------------
async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    tid = req.payload["termination_id"]
    t = (await s.execute(text("select id, employee_id, requested_by_id, reason, last_working_day, notice, status from hr.terminations where id=:i for update"),
                         {"i": tid})).mappings().one()
    if t["status"] != "forwarded":
        raise Conflict(f"This termination request is {t['status']}; nothing to approve.")
    if (await s.execute(text("select 1 from hr.disciplinary_cases where termination_id=:t and status='appealed'"), {"t": tid})).first():
        raise Conflict("The dismissal is under appeal; wait for the appeal decision.")
    if approver_id in (t["employee_id"], t["requested_by_id"]):
        raise NotAllowed("Neither the person nor the requester decides this termination.")
    emp = await lifecycle._employee(s, req.payload["employee_code"], lock=True)
    if emp["status"] not in ("active", "probation"):
        raise Conflict(f"{emp['code']} is now '{emp['status']}'.")
    if (await s.execute(text("select 1 from hr.workflows where kind='offboarding' and employee_id=:e and status='open'"), {"e": emp["id"]})).first():
        raise Conflict(f"{emp['code']} already has an exit checklist open; close it first.")
    lwd: date = t["last_working_day"]
    sep = separation_type(t["reason"])
    wid = await lifecycle._create(s, "offboarding", emp, req.requested_by_id,
                                  {"last_working_day": lwd.isoformat(), "separation_type": sep, "notice": t["notice"], "termination_id": tid}, req.id)
    await s.execute(text("update hr.employees set exit_date=:d where id=:i"), {"d": lwd, "i": emp["id"]})
    await s.execute(text("insert into hr.employment_history (employee_id, event_type, effective_date, note) values (:i,'termination',:d,:n)"),
                    {"i": emp["id"], "d": lwd, "n": f"Employment ended ({sep})"})
    await s.execute(text("update hr.terminations set status='approved', updated_at=:now where id=:i"), {"now": clock.now(), "i": tid})
    await notifications.notify_many(s, [emp["manager_id"], req.requested_by_id], "workflow", "Termination approved",
                                    f"The termination of {emp['code']} was approved; last working day {lwd.isoformat()}. The exit checklist is open.", f"workflow:{wid}")


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    tid = req.payload["termination_id"]
    row = (await s.execute(text("update hr.terminations set status='rejected', updated_at=:now where id=:i and status='forwarded' returning requested_by_id"),
                           {"now": clock.now(), "i": tid})).first()
    if row:
        await notifications.notify_many(s, [row[0], req.requested_by_id], "workflow", f"Termination {status}",
                                        f"The termination request about {req.payload['employee_code']} was {status}.", f"termination:{tid}")


async def _describe(s: AsyncSession, req) -> dict:
    """Human view for the approver (names and the facts; never sent to an LLM)."""
    t = (await s.execute(text(
        "select e.code, e.full_name, d.name, e.join_date, t.reason, t.details, t.last_working_day, t.notice, t.hr_note, r.full_name, v.full_name "
        "from hr.terminations t join hr.employees e on e.id=t.employee_id left join hr.departments d on d.id=e.department_id "
        "join hr.employees r on r.id=t.requested_by_id left join hr.employees v on v.id=t.reviewed_by_id where t.id=:i"), {"i": req.payload["termination_id"]})).first()
    if not t:
        return {"employee_code": req.payload["employee_code"]}
    return {"employee_code": t[0], "employee_name": t[1], "department": t[2], "join_date": t[3].isoformat(), "reason": t[4], "details": t[5],
            "last_working_day": t[6].isoformat(), "notice": "paid in lieu" if t[7] == "paid" else "worked", "hr_note": t[8], "requested_by": t[9], "reviewed_by": t[10],
            "separation_type": separation_type(t[4]),
            "note": "Approving records the exit date and opens the exit checklist. The final settlement is worked out separately by payroll and approved on its own."}


approvals.register("termination", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
approvals.AGENT_HIDDEN |= {"details", "hr_note", "requested_by", "reviewed_by"}
