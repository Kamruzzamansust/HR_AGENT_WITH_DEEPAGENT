"""HR support tickets. (Grievances, lifecycle tasks, announcements and notifications have their own modules.)"""
from datetime import datetime

from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import db, rbac
from hr_agent.modules.relations.models import HrTicket


async def create_ticket(ctx: HRRequestContext, subject: str, details: str) -> dict:
    rbac.authorize(ctx, "ticket.create_self")
    async with db.session() as s, s.begin():
        t = HrTicket(employee_id=ctx.employee_id, subject=subject[:120], category="policy", status="open", created_at=datetime.now())
        s.add(t)
        await s.flush()
        tid = t.id
    return {"ticket_id": tid, "status": "open", "note": details[:200]}


async def list_my_tickets(ctx: HRRequestContext, limit: int = 10) -> list[dict]:
    rbac.authorize(ctx, "ticket.read_self")
    async with db.session() as s:
        rows = (await s.execute(text("select id, subject, category, status, created_at, resolved_at from hr.hr_tickets where employee_id=:e order by created_at desc, id desc limit :n"),
                                {"e": ctx.employee_id, "n": max(1, min(limit, 25))})).all()
    return [{"ticket_id": r[0], "subject": r[1], "category": r[2], "status": r[3], "opened": r[4].date().isoformat(), "resolved": r[5].date().isoformat() if r[5] else None} for r in rows]
