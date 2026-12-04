"""Cascading goals and check-ins.

A goal can be aligned to one of the goals of the manager who reviews the person in that cycle (their review form's reviewer, the manager
when the cycle opened), so the team's goals roll up to the manager's. A check-in is
a dated progress update with a short note, by the goal's owner or the manager who reviews them; the latest one sets the goal's progress.
"""
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications


async def check_parent(s: AsyncSession, employee_id: int, cycle_id: int, parent_id: int) -> None:
    """A goal may be aligned only to an active goal of the person's reviewer in the same cycle."""
    ok = (await s.execute(text("select 1 from hr.goals g join hr.review_forms f on f.manager_id=g.employee_id and f.cycle_id=g.cycle_id "
                               "where g.id=:p and f.employee_id=:e and g.cycle_id=:c and g.status <> 'dropped'"), {"p": parent_id, "e": employee_id, "c": cycle_id})).first()
    if not ok:
        raise Invalid("A goal can be aligned only to one of your manager's goals in the same cycle.")


async def manager_goals(ctx: HRRequestContext, cycle_code: str, employee_code: str | None = None) -> list[dict]:
    """The goals a person's goal may be aligned to: their reviewer's goals in the cycle (titles and measures only)."""
    rbac.authorize(ctx, "performance.self_review")
    async with db.session() as s:
        eid = ctx.employee_id
        if employee_code:  # the reviewer looks at a report's options
            rbac.authorize(ctx, "performance.evaluate")
            eid = (await s.execute(text("select e.id from hr.employees e join hr.review_forms f on f.employee_id=e.id join hr.review_cycles c on c.id=f.cycle_id "
                                        "where e.code=:e and c.code=:c and f.manager_id=:me"), {"e": employee_code.strip().upper(), "c": cycle_code, "me": ctx.employee_id})).scalar()
            if not eid:
                raise NotFound("Employee not found")
        rows = (await s.execute(text("select g.id, g.title, g.measure from hr.goals g join hr.review_cycles c on c.id=g.cycle_id "
                                     "join hr.review_forms f on f.cycle_id=c.id and f.manager_id=g.employee_id "
                                     "where f.employee_id=:e and c.code=:c and g.status <> 'dropped' order by g.id"), {"e": eid, "c": cycle_code})).mappings().all()
    return [dict(r) for r in rows]


async def _goal_access(s: AsyncSession, ctx: HRRequestContext, goal_id: int, *, write: bool):
    """(goal row, owner's manager id) if the caller owns the goal, reviews its owner in that cycle, or (read only) is HR."""
    g = (await s.execute(text("select g.id, g.employee_id, g.cycle_id, g.title, g.status, c.status as cycle_status, f.manager_id from hr.goals g "
                              "join hr.review_cycles c on c.id=g.cycle_id left join hr.review_forms f on f.cycle_id=g.cycle_id and f.employee_id=g.employee_id "
                              "where g.id=:g" + (" for update of g" if write else "")), {"g": goal_id})).mappings().first()
    if not g:
        raise NotFound("Goal not found")
    mine, reviewer = g["employee_id"] == ctx.employee_id, g["manager_id"] == ctx.employee_id
    if not (mine or reviewer or (not write and rbac.can(ctx, "performance.read_all"))):
        raise NotFound("Goal not found")
    return g


async def checkin(ctx: HRRequestContext, goal_id: int, progress: int, note: str) -> dict:
    """Record progress on an active goal while its cycle is open. The other party (owner or reviewer) is told."""
    rbac.authorize(ctx, "performance.self_review")
    note = (note or "").strip()
    if not 0 <= progress <= 100 or not 3 <= len(note) <= 500:
        raise Invalid("Progress is 0 to 100, with a note of 3 to 500 characters.")
    async with db.session() as s, s.begin():
        g = await _goal_access(s, ctx, goal_id, write=True)
        if g["cycle_status"] != "open" or g["status"] != "active":
            raise Conflict("Check-ins are for active goals while the cycle is open.")
        await s.execute(text("insert into hr.goal_checkins (goal_id, progress, note, by_id, created_at) values (:g,:p,:n,:b,:t)"),
                        {"g": goal_id, "p": progress, "n": note, "b": ctx.employee_id, "t": clock.now()})
        await s.execute(text("update hr.goals set progress=:p, updated_at=:t where id=:g"), {"p": progress, "t": clock.now(), "g": goal_id})
        other = g["manager_id"] if g["employee_id"] == ctx.employee_id else g["employee_id"]
        await notifications.notify(s, other, "performance", "Goal check-in", f"Progress on '{g['title'][:60]}' is now {progress}%.", f"goal:{goal_id}")
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="performance.goal_checkin", target=f"goal:{goal_id}", status="ok", meta={"progress": progress}))
    return {"goal_id": goal_id, "progress": progress}


async def checkins(ctx: HRRequestContext, goal_id: int) -> list[dict]:
    """A goal's check-ins, newest first: for its owner, their reviewer and HR."""
    rbac.authorize(ctx, "performance.self_review")
    async with db.session() as s:
        await _goal_access(s, ctx, goal_id, write=False)
        rows = (await s.execute(text("select k.progress, k.note, k.created_at, e.full_name from hr.goal_checkins k join hr.employees e on e.id=k.by_id "
                                     "where k.goal_id=:g order by k.created_at desc"), {"g": goal_id})).all()
    return [{"progress": r[0], "note": r[1], "at": r[2].isoformat(), "by": r[3]} for r in rows]
