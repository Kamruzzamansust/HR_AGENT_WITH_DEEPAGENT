"""Background jobs for reports (run by the Celery worker)."""
from hr_agent.core import asyncjob
from hr_agent.core.celery_app import celery_app
from hr_agent.modules.reports import service


@celery_app.task(name="hr.report_schedules")
def report_schedules_task() -> dict:
    """Export the saved reports whose schedule is due (as each owner), then remove files older than 30 days."""
    return asyncjob.run(lambda: service.run_due())
