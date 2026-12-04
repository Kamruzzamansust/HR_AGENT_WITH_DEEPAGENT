"""Who is signed in: the facts the web app needs to draw its navigation. Only the caller's own record, so no extra permission is needed."""
from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import db, rbac


async def me(ctx: HRRequestContext) -> dict:
    async with db.session() as s:
        row = (await s.execute(text("select e.code, e.full_name, d.name from hr.employees e left join hr.departments d on d.id=e.department_id where e.id=:id"),
                               {"id": ctx.employee_id})).first()
    return {"user_id": ctx.user_id, "employee_id": ctx.employee_id, "role": ctx.role, "email": ctx.email,
            "employee_code": row[0] if row else None, "full_name": row[1] if row else None, "department": row[2] if row else None,
            "permissions": rbac.permissions_for(ctx.role),
            "can_use_assistant": ctx.role in rbac.CHAT_ROLES}  # the button is hidden for roles the chat API refuses anyway
