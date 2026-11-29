from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from sqlalchemy import text

from hr_agent.core import db
from hr_agent.core.config import settings

COMPANY = "Meghna Digital Ltd."


async def employment_verification(employee_id: int) -> str:
    """Render the approved template for one employee. Contains no salary data. Always a draft until HR signs."""
    async with db.session() as s:
        row = (await s.execute(text(
            "select e.code, e.full_name, d.name department, g.title designation, e.join_date, e.status from hr.employees e "
            "left join hr.departments d on d.id=e.department_id join hr.designations g on g.id=e.designation_id where e.id=:id"), {"id": employee_id})).mappings().one()
    env = Environment(loader=FileSystemLoader(Path(settings.COMPANY_CONTEXT_DIR) / "templates"), undefined=StrictUndefined, autoescape=False)
    return env.get_template("employment_verification.md.j2").render(company=COMPANY, today=date.today().isoformat(), **{**row, "join_date": row["join_date"].isoformat()})
