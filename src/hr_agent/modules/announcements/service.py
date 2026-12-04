"""Announcements: an HR executive drafts, the HR manager approves (approval engine), then it is published to its audience with a notification each.

The HR manager is the approver, so they may also publish directly (a human action, audited). Text is checked for sensitive-looking numbers before it is stored.
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, observability, rbac
from hr_agent.core.errors import Conflict, Invalid
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications

MAX_TITLE, MAX_BODY = 120, 2000


def _clean(title: str, body: str, audience: str) -> tuple[str, str, str]:
    title, body, audience = (title or "").strip(), (body or "").strip(), (audience or "all").strip()
    if not (3 <= len(title) <= MAX_TITLE and 3 <= len(body) <= MAX_BODY):
        raise Invalid(f"Title must be 3-{MAX_TITLE} characters and the text 3-{MAX_BODY}.")
    if observability.mask(title + "\n" + body) != title + "\n" + body or "[FAKE-" in body:
        raise Invalid("The text contains something that looks like a card, account, ID or phone number. Remove it; announcements are visible to a whole audience.")
    return title, body, ("all" if audience.lower() == "all" else audience.upper())


async def _audience(s: AsyncSession, audience: str) -> list[int]:
    if audience == "all":
        rows = await s.execute(text("select id from hr.employees where status in ('active','probation')"))
    else:
        rows = await s.execute(text("select e.id from hr.employees e join hr.departments d on d.id=e.department_id where d.code=:c and e.status in ('active','probation')"), {"c": audience})
    return [r[0] for r in rows]


async def _check_audience(s: AsyncSession, audience: str) -> None:
    if audience != "all" and not (await s.execute(text("select 1 from hr.departments where code=:c"), {"c": audience})).first():
        raise Invalid("Audience must be 'all' or a department code such as ENG, PRD, SAL, SUP, HR, FIN, ITA or OPS.")


async def draft(ctx: HRRequestContext, title: str, body: str, audience: str = "all") -> dict:
    rbac.authorize(ctx, "announcement.draft")
    title, body, audience = _clean(title, body, audience)
    async with db.session() as s, s.begin():
        await _check_audience(s, audience)
        aid = (await s.execute(text("insert into hr.announcements (title, body, audience, status, created_by_id, created_at) values (:t,:b,:a,'pending',:c,:n) returning id"),
                               {"t": title, "b": body, "a": audience, "c": ctx.employee_id, "n": clock.now()})).scalar_one()
        req = await approvals.create(s, type_="announcement_publish", payload={"announcement_id": aid, "title": title, "body": body, "audience": audience},
                                     requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=None)
        await s.execute(text("update hr.announcements set approval_id=:a where id=:i"), {"a": req.id, "i": aid})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="announcement.draft", target=f"announcement:{aid}", status="ok", meta={"audience": audience, "approval_id": req.id}))
    return {"submitted": True, "approval_id": req.id, "status": "pending", "approver": "HR manager", "audience": audience}


async def publish_direct(ctx: HRRequestContext, title: str, body: str, audience: str = "all") -> dict:
    """The HR manager publishes without a second approver (they are the approver). Audited."""
    rbac.authorize(ctx, "announcement.publish")
    title, body, audience = _clean(title, body, audience)
    now = clock.now()
    async with db.session() as s, s.begin():
        await _check_audience(s, audience)
        aid = (await s.execute(text("insert into hr.announcements (title, body, audience, status, created_by_id, created_at, published_at) values (:t,:b,:a,'published',:c,:n,:n) returning id"),
                               {"t": title, "b": body, "a": audience, "c": ctx.employee_id, "n": now})).scalar_one()
        await notifications.notify_many(s, await _audience(s, audience), "announcement", title, body[:280], f"announcement:{aid}")
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="announcement.publish", target=f"announcement:{aid}", status="ok", meta={"audience": audience, "direct": True}))
    return {"id": aid, "title": title, "body": body, "audience": audience, "published_at": now}


async def list_published(ctx: HRRequestContext, limit: int = 10) -> list[dict]:
    rbac.authorize(ctx, "announcement.read")
    async with db.session() as s:
        dept = (await s.execute(text("select code from hr.departments where id=:i"), {"i": ctx.department_id})).scalar() if ctx.department_id else None
        writer = rbac.can(ctx, "announcement.publish") or rbac.can(ctx, "announcement.draft")  # the people who write them see every audience
        rows = (await s.execute(text("select id, title, body, audience, published_at from hr.announcements where status='published' and (:w or audience='all' or audience=:d) "
                                     "order by published_at desc, id desc limit :n"), {"w": writer, "d": dept, "n": max(1, min(limit, 30))})).all()
    return [{"id": r[0], "title": r[1], "body": r[2], "audience": r[3], "published_at": r[4]} for r in rows]


async def list_drafts(ctx: HRRequestContext) -> list[dict]:
    """Announcements waiting for the HR manager or turned down, newest first, for the HR people who write them."""
    if not rbac.can(ctx, "announcement.publish"):
        rbac.authorize(ctx, "announcement.draft")
    async with db.session() as s:
        rows = (await s.execute(text("select a.id, a.title, a.body, a.audience, a.status, a.created_at, e.full_name, a.approval_id from hr.announcements a "
                                     "join hr.employees e on e.id=a.created_by_id where a.status in ('pending','rejected') order by a.created_at desc limit 50"))).all()
    return [{"id": r[0], "title": r[1], "body": r[2], "audience": r[3], "status": r[4], "created_at": r[5], "author": r[6], "approval_id": r[7]} for r in rows]


# ---- approval handler ------------------------------------------------------------------------------------------------------------------
async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    row = (await s.execute(text("select title, body, audience, status from hr.announcements where id=:i for update"), {"i": p["announcement_id"]})).first()
    if not row:
        raise Conflict("The announcement no longer exists.")
    if (row[0], row[1], row[2]) != (p["title"], p["body"], p["audience"]):
        raise Conflict("The announcement text changed after it was submitted; draft it again.")
    if row[3] != "pending":
        raise Conflict(f"The announcement is already {row[3]}.")
    await s.execute(text("update hr.announcements set status='published', published_at=:n where id=:i"), {"n": clock.now(), "i": p["announcement_id"]})
    await notifications.notify_many(s, await _audience(s, p["audience"]), "announcement", p["title"], p["body"][:280], f"announcement:{p['announcement_id']}")


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    await s.execute(text("update hr.announcements set status='rejected' where id=:i and status='pending'"), {"i": req.payload["announcement_id"]})
    await notifications.notify(s, req.requested_by_id, "announcement", f"Announcement {status}", f"Your announcement '{req.payload['title'][:60]}' was {status}.", f"announcement:{req.payload['announcement_id']}")


async def _describe(s: AsyncSession, req) -> dict:
    p = req.payload
    n = len(await _audience(s, p["audience"]))
    return {"title": p["title"], "body": p["body"], "audience": p["audience"], "audience_size": n, "note": "Approving publishes it and sends a notification to each person in the audience."}


approvals.register("announcement_publish", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
