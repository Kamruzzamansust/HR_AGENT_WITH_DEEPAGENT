"""Celery tasks for the invitation email, the day-before reminder and no-shows. Messages carry only ids; addresses are read from the database at send time."""
from hr_agent.core import asyncjob
from hr_agent.core.celery_app import celery_app
from hr_agent.modules.interviews import service


@celery_app.task(name="hr.send_interview_invite", autoretry_for=(Exception,), retry_backoff=60, max_retries=3)
def send_invite_task(interview_id: int) -> None:
    asyncjob.run(lambda: service.send_invite(interview_id))


@celery_app.task(name="hr.interview_reminders")
def reminders_task() -> int:
    return asyncjob.run(service.send_reminders)


@celery_app.task(name="hr.interview_no_shows")
def no_shows_task() -> int:
    return asyncjob.run(service.mark_no_shows)
