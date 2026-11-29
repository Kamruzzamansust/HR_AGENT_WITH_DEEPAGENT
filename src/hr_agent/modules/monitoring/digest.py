"""Monthly HR digest: generate last month's report with the existing report builder and tell the HR manager where it is. The report holds aggregates only; the LLM is not involved."""
from datetime import timedelta

from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db
from hr_agent.modules.analytics import report
from hr_agent.modules.monitoring.detectors import hr_ids
from hr_agent.modules.notifications import service as notifications


async def send_monthly_digest() -> dict | None:
    async with db.session() as s:
        row = (await s.execute(text("select u.id, u.employee_id, e.department_id, u.email from hr.users u join hr.employees e on e.id=u.employee_id where u.role='hr_manager' order by u.id limit 1"))).first()
    if not row:
        return None
    ctx = HRRequestContext(tenant_id="meghna", user_id=str(row[0]), employee_id=row[1], role="hr_manager", department_id=row[2], email=row[3])
    last_month = (clock.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    out = await report.generate(ctx, last_month)  # audited as the HR manager's own report.monthly
    async with db.session() as s, s.begin():
        await notifications.notify_many(s, await hr_ids(s, ("hr_manager",)), "report", f"Monthly HR report {out['month']} is ready", "Open the reports page to read or download it.", f"report:{out['month']}")
    return {"month": out["month"], "files": out["files"]}
