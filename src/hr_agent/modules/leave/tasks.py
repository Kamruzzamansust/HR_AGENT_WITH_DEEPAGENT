"""Daily job (Celery Beat): warn people a week before unused compensatory leave days lapse."""
from hr_agent.core import asyncjob
from hr_agent.core.celery_app import celery_app
from hr_agent.modules.leave import credits


@celery_app.task(name="hr.remind_comp_leave")
def remind_comp_leave_task() -> int:
    return asyncjob.run(lambda: credits.remind())
