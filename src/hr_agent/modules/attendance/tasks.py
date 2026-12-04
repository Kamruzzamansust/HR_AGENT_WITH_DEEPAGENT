"""Daily job (Celery Beat): mark work days with no attendance and no leave as absent (`absences.py`)."""
from hr_agent.core import asyncjob
from hr_agent.core.celery_app import celery_app
from hr_agent.modules.attendance import absences


@celery_app.task(name="hr.mark_absences")
def mark_absences_task() -> int:
    return asyncjob.run(lambda: absences.mark())
