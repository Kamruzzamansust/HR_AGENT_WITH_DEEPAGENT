"""HR support tickets: the person's own tickets, and the HR help desk queue. (Grievances, lifecycle tasks, announcements and notifications
have their own modules.)

A ticket is due a set number of working days after it was opened, by priority (`SLA_DAYS`; weekly off days and holidays do not count); the queue shows what is overdue and when HR first
replied. Replies are comments: HR may add internal notes the person never sees. The ticket text and replies are for people only: the
assistant's tools return subject and status, never the details or the thread.
"""
from datetime import datetime

from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.employees import masterdata
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.relations.models import HrTicket

MAX_DETAILS = 2000
CATEGORIES = ("policy", "leave", "attendance", "payroll", "documents", "it_access", "other")
PRIORITIES = ("low", "normal", "high")
STATUSES = ("open", "in_progress", "resolved")
SLA_DAYS = {"high": 1, "normal": 3, "low": 5}  # working days from opening; set with HR operations


def _audit(ctx: HRRequestContext, action: str, ticket_id: int, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=f"ticket:{ticket_id}", status="ok", meta=meta)


async def _due(s, opened: datetime, priority: str) -> datetime:
    """The SLA: the same time of day, `SLA_DAYS[priority]` working days after opening."""
    return datetime.combine(await masterdata.add_working_days(s, opened.date(), SLA_DAYS[priority]), opened.time())


async def create_ticket(ctx: HRRequestContext, subject: str, details: str, category: str = "policy") -> dict:
    rbac.authorize(ctx, "ticket.create_self")
    subject = subject.strip()
    if len(subject) < 3:
        raise Invalid("Write a short subject.")
    if category not in CATEGORIES:
        raise Invalid(f"Category must be one of {', '.join(CATEGORIES)}.")
    now = clock.now()
    async with db.session() as s, s.begin():
        t = HrTicket(employee_id=ctx.employee_id, subject=subject[:120], details=details.strip()[:MAX_DETAILS] or None, category=category, status="open",
                     created_at=now, priority="normal", due_at=await _due(s, now, "normal"))
        s.add(t)
        await s.flush()
        tid = t.id
        s.add(_audit(ctx, "ticket.create", tid))
    return {"ticket_id": tid, "status": "open", "note": details[:200]}


async def list_my_tickets(ctx: HRRequestContext, limit: int = 10) -> list[dict]:
    rbac.authorize(ctx, "ticket.read_self")
    async with db.session() as s:
        rows = (await s.execute(text("select id, subject, category, status, created_at, resolved_at from hr.hr_tickets where employee_id=:e order by created_at desc, id desc limit :n"),
                                {"e": ctx.employee_id, "n": max(1, min(limit, 25))})).all()
    return [{"ticket_id": r[0], "subject": r[1], "category": r[2], "status": r[3], "opened": r[4].date().isoformat(), "resolved": r[5].date().isoformat() if r[5] else None} for r in rows]


# ---- one ticket: the person who raised it, or HR ----------------------------------------------------------------------------
async def _ticket(s, ctx: HRRequestContext, ticket_id: int, *, lock: bool = False):
    """The ticket if the caller raised it or works the HR queue; anyone else gets 'not found'. Returns (row, is_hr)."""
    t = (await s.execute(text("select t.*, e.code emp_code, e.full_name emp_name, a.full_name assignee, a.code assignee_code from hr.hr_tickets t join hr.employees e on e.id=t.employee_id "
                              "left join hr.employees a on a.id=t.assignee_id where t.id=:i" + (" for update of t" if lock else "")), {"i": ticket_id})).mappings().first()
    hr = rbac.can(ctx, "ticket.manage")
    if not t or not (hr or (t["employee_id"] == ctx.employee_id and rbac.can(ctx, "ticket.read_self"))):
        raise NotFound("Ticket not found")
    return t, hr and t["employee_id"] != ctx.employee_id


async def ticket(ctx: HRRequestContext, ticket_id: int) -> dict:
    """The ticket and its thread. Internal notes only for HR; HR reads of someone's ticket are audited."""
    async with db.session() as s, s.begin():
        t, hr = await _ticket(s, ctx, ticket_id)
        rows = (await s.execute(text("select c.id, c.body, c.internal, c.created_at, e.full_name, c.author_id from hr.ticket_comments c join hr.employees e on e.id=c.author_id "
                                     "where c.ticket_id=:i and (:hr or not c.internal) order by c.created_at, c.id"), {"i": ticket_id, "hr": hr})).all()
        if hr:
            s.add(_audit(ctx, "ticket.read", ticket_id))
    return {"ticket_id": t["id"], "subject": t["subject"], "details": t["details"], "category": t["category"], "status": t["status"], "priority": t["priority"],
            "opened": t["created_at"].isoformat(), "due_at": t["due_at"].isoformat() if t["due_at"] else None,
            "resolved": t["resolved_at"].isoformat() if t["resolved_at"] else None, "assignee": t["assignee"], "assignee_code": t["assignee_code"] if hr else None,
            **({"employee_code": t["emp_code"], "employee_name": t["emp_name"]} if hr else {}),
            "comments": [{"id": c[0], "body": c[1], "internal": c[2], "at": c[3].isoformat(), "author": c[4], "from_hr": c[5] != t["employee_id"]} for c in rows]}


async def comment(ctx: HRRequestContext, ticket_id: int, body: str, internal: bool = False) -> dict:
    """A reply. The person's reply on a resolved ticket reopens it; HR's first public reply stops the first-response clock."""
    body = body.strip()
    if not body:
        raise Invalid("Write a reply.")
    now = clock.now()
    async with db.session() as s, s.begin():
        t, hr = await _ticket(s, ctx, ticket_id, lock=True)
        if internal and not hr:
            raise Invalid("Only HR can add internal notes.")
        await s.execute(text("insert into hr.ticket_comments (ticket_id, author_id, body, internal, created_at) values (:t,:a,:b,:i,:n)"),
                        {"t": ticket_id, "a": ctx.employee_id, "b": body[:MAX_DETAILS], "i": internal, "n": now})
        if hr and not internal:
            await s.execute(text("update hr.hr_tickets set first_response_at=coalesce(first_response_at, :n), status=case when status='open' then 'in_progress' else status end "
                                 "where id=:t"), {"n": now, "t": ticket_id})
            await notifications.notify(s, t["employee_id"], "ticket", f"Reply on ticket #{ticket_id}", "HR replied to your help desk ticket.", f"ticket:{ticket_id}")
        elif not hr:
            await s.execute(text("update hr.hr_tickets set status='open', resolved_at=null where id=:t and status='resolved'"), {"t": ticket_id})
            await notifications.notify(s, t["assignee_id"], "ticket", f"Reply on ticket #{ticket_id}", "The employee replied to a ticket you handle.", f"ticket:{ticket_id}")
        s.add(_audit(ctx, "ticket.comment", ticket_id, {"internal": internal}))
    return {"ticket_id": ticket_id, "commented": True}


# ---- the HR queue -----------------------------------------------------------------------------------------------------------
async def queue(ctx: HRRequestContext, status: str | None = None, mine: bool = False, overdue: bool = False) -> list[dict]:
    """Tickets for HR, oldest due first. No details here: open a ticket to read it (that read is audited)."""
    rbac.authorize(ctx, "ticket.manage")
    if status and status not in STATUSES:
        raise Invalid(f"Status must be one of {', '.join(STATUSES)}.")
    now = clock.now()
    async with db.session() as s:
        rows = (await s.execute(text(
            "select t.id, t.subject, t.category, t.status, t.priority, t.created_at, t.due_at, t.first_response_at, t.resolved_at, e.code, e.full_name, a.full_name "
            "from hr.hr_tickets t join hr.employees e on e.id=t.employee_id left join hr.employees a on a.id=t.assignee_id "
            "where (cast(:st as text) is null and t.status <> 'resolved' or t.status = :st) and (not :mine or t.assignee_id = :me) "
            "and (not :od or (t.status <> 'resolved' and t.due_at < :now)) order by t.due_at nulls last, t.id limit 200"),
            {"st": status, "mine": mine, "me": ctx.employee_id, "od": overdue, "now": now})).all()
    return [{"ticket_id": r[0], "subject": r[1], "category": r[2], "status": r[3], "priority": r[4], "opened": r[5].isoformat(),
             "due_at": r[6].isoformat() if r[6] else None, "overdue": r[3] != "resolved" and r[6] is not None and r[6] < now,
             "first_response_at": r[7].isoformat() if r[7] else None, "resolved": r[8].isoformat() if r[8] else None,
             "employee_code": r[9], "employee_name": r[10], "assignee": r[11]} for r in rows]


async def update(ctx: HRRequestContext, ticket_id: int, *, status: str | None = None, priority: str | None = None, assignee_code: str | None = None) -> dict:
    """Assign, prioritise (the due time follows the priority) and move a ticket. Resolving tells the person."""
    rbac.authorize(ctx, "ticket.manage")
    if status and status not in STATUSES or priority and priority not in PRIORITIES:
        raise Invalid(f"Status is one of {', '.join(STATUSES)}; priority one of {', '.join(PRIORITIES)}.")
    async with db.session() as s, s.begin():
        t, hr = await _ticket(s, ctx, ticket_id, lock=True)
        if not hr:
            raise Conflict("Someone else in HR handles your own ticket.")
        sets, p = [], {"t": ticket_id}
        if assignee_code is not None:
            roles = [r for r, perms in rbac.PERMISSIONS.items() if "ticket.manage" in perms]
            a = (await s.execute(text("select e.id from hr.employees e join hr.users u on u.employee_id=e.id where e.code=:c and u.role = any(:r) and e.status in ('active','probation')"),
                                 {"c": assignee_code.strip().upper(), "r": roles})).scalar() if assignee_code.strip() else None
            if assignee_code.strip() and a is None:
                raise Invalid("Assign to a current member of the HR team.")
            if a == t["employee_id"]:
                raise Invalid("A ticket cannot be assigned to the person who raised it.")
            sets.append("assignee_id=:a")
            p["a"] = a
        if priority:
            sets += ["priority=:p", "due_at=:d"]
            p |= {"p": priority, "d": await _due(s, t["created_at"], priority)}
        if status:
            sets += ["status=:s", "resolved_at=:r"]
            p |= {"s": status, "r": clock.now() if status == "resolved" else None}
        if not sets:
            raise Invalid("Nothing to change.")
        await s.execute(text(f"update hr.hr_tickets set {', '.join(sets)} where id=:t"), p)
        if status == "resolved" and t["status"] != "resolved":
            await notifications.notify(s, t["employee_id"], "ticket", f"Ticket #{ticket_id} resolved", "Reply on the ticket if it is not solved; that reopens it.", f"ticket:{ticket_id}")
        if p.get("a") and p["a"] not in (t["assignee_id"], ctx.employee_id):
            await notifications.notify(s, p["a"], "ticket", f"Ticket #{ticket_id} assigned to you", t["subject"][:120], f"ticket:{ticket_id}")
        s.add(_audit(ctx, "ticket.update", ticket_id, {k: v for k, v in (("status", status), ("priority", priority), ("assignee", assignee_code)) if v is not None}))
    return {"ticket_id": ticket_id, "updated": True}


async def help_desk_team(ctx: HRRequestContext) -> list[dict]:
    """The people a ticket can be assigned to."""
    rbac.authorize(ctx, "ticket.manage")
    roles = [r for r, perms in rbac.PERMISSIONS.items() if "ticket.manage" in perms]
    async with db.session() as s:
        rows = (await s.execute(text("select e.code, e.full_name from hr.employees e join hr.users u on u.employee_id=e.id where u.role = any(:r) "
                                     "and e.status in ('active','probation') order by e.full_name"), {"r": roles})).all()
    return [{"employee_code": r[0], "full_name": r[1]} for r in rows]
