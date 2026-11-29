from hr_agent.agents.context import HRRequestContext
from hr_agent.core import db
from hr_agent.modules.audit.models import AuditEvent


async def record(ctx: HRRequestContext, action: str, *, target: str | None = None, status: str = "ok", meta: dict | None = None) -> None:
    async with db.session() as s, s.begin():
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status=status, meta=meta))
