"""In-app notifications. Producers call `notify` inside their own transaction so the notice and the event commit together."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac


async def notify(s: AsyncSession, employee_id: int | None, kind: str, title: str, body: str, ref: str | None = None) -> None:
    """Add one notification in the caller's transaction. Keep text short and free of sensitive detail."""
    if employee_id is None:
        return
    await s.execute(text("insert into hr.notifications (employee_id, kind, title, body, ref, created_at) values (:e,:k,:t,:b,:r,:n)"),
                    {"e": employee_id, "k": kind, "t": title[:120], "b": body[:300], "r": ref, "n": clock.now()})


async def notify_many(s: AsyncSession, employee_ids: list[int], kind: str, title: str, body: str, ref: str | None = None) -> None:
    ids = [i for i in dict.fromkeys(employee_ids) if i is not None]
    if ids:
        await s.execute(text("insert into hr.notifications (employee_id, kind, title, body, ref, created_at) values (:e,:k,:t,:b,:r,:n)"),
                        [{"e": i, "k": kind, "t": title[:120], "b": body[:300], "r": ref, "n": clock.now()} for i in ids])


async def list_mine(ctx: HRRequestContext, *, unread_only: bool = False, limit: int = 20) -> list[dict]:
    rbac.authorize(ctx, "notification.read_self")
    async with db.session() as s:
        rows = (await s.execute(text("select id, kind, title, body, ref, created_at, read_at from hr.notifications where employee_id=:e "
                                     + ("and read_at is null " if unread_only else "") + "order by created_at desc, id desc limit :n"),
                                {"e": ctx.employee_id, "n": max(1, min(limit, 50))})).all()
    return [{"id": r[0], "kind": r[1], "title": r[2], "body": r[3], "ref": r[4], "created_at": r[5], "read": r[6] is not None} for r in rows]


async def unread_count(ctx: HRRequestContext) -> int:
    rbac.authorize(ctx, "notification.read_self")
    async with db.session() as s:
        return (await s.execute(text("select count(*) from hr.notifications where employee_id=:e and read_at is null"), {"e": ctx.employee_id})).scalar_one()


async def mark_read(ctx: HRRequestContext, ids: list[int] | None = None) -> int:
    """Mark the caller's own notifications as read. Another person's ids are simply ignored."""
    rbac.authorize(ctx, "notification.read_self")
    async with db.session() as s, s.begin():
        if ids is None:
            res = await s.execute(text("update hr.notifications set read_at=:n where employee_id=:e and read_at is null"), {"n": clock.now(), "e": ctx.employee_id})
        else:
            res = await s.execute(text("update hr.notifications set read_at=:n where employee_id=:e and read_at is null and id = any(:ids)"), {"n": clock.now(), "e": ctx.employee_id, "ids": ids})
    return res.rowcount
