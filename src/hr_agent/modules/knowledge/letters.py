from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.config import settings
from hr_agent.core.errors import NotFound
from hr_agent.modules.audit.models import AuditEvent

COMPANY = "Meghna Digital Ltd."


async def employment_verification(employee_id: int) -> str:
    """Render the approved template for one employee. Contains no salary data. Always a draft until HR signs."""
    async with db.session() as s:
        row = (await s.execute(text(
            "select e.code, e.full_name, d.name department, g.title designation, e.join_date, e.status from hr.employees e "
            "left join hr.departments d on d.id=e.department_id join hr.designations g on g.id=e.designation_id where e.id=:id"), {"id": employee_id})).mappings().one()
    env = Environment(loader=FileSystemLoader(Path(settings.COMPANY_CONTEXT_DIR) / "templates"), undefined=StrictUndefined, autoescape=False)
    return env.get_template("employment_verification.md.j2").render(company=COMPANY, today=clock.today().isoformat(), **{**row, "join_date": row["join_date"].isoformat()})


async def verification_letter(ctx: HRRequestContext, employee_code: str | None = None) -> dict:
    """The employment-verification letter for the caller, or (HR, `letter.generate`) for any employee; HR letters are audited.
    A draft until HR signs it; it never contains pay."""
    async with db.session() as s, s.begin():
        me = (await s.execute(text("select code from hr.employees where id=:i"), {"i": ctx.employee_id})).scalar()
        if not employee_code or employee_code.strip().upper() == me:
            rbac.authorize(ctx, "letter.verification_self")
            if me is None:
                raise NotFound("Your sign-in has no employee record.")
            target = ctx.employee_id
        else:
            rbac.authorize(ctx, "letter.generate")
            target = (await s.execute(text("select id from hr.employees where code=:c"), {"c": employee_code.strip().upper()})).scalar()
            if target is None:
                raise NotFound("Employee not found")
            s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="letter.generate", target=f"employee:{target}", status="ok", meta={"kind": "employment_verification"}))
    return {"letter": await employment_verification(target), "status": "DRAFT - requires HR signature"}
