"""Daily job (Celery Beat): future-dated job changes (transfer, promotion, shift) take effect on their day."""
from sqlalchemy.orm import Session

from hr_agent.core import clock
from hr_agent.core.celery_app import celery_app
from hr_agent.core.db import get_engine
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.employees.history import APPLY_DUE


def run(today=None) -> int:
    with Session(get_engine()) as s, s.begin():
        n = len(s.execute(APPLY_DUE, {"t": today or clock.today()}).all())
        s.add(AuditEvent(actor_id=None, role="system", action="employee.apply_job_changes", target="assignments", status="ok", meta={"applied": n}))
    return n


@celery_app.task(name="hr.apply_job_changes")
def apply_job_changes_task() -> int:
    return run()
