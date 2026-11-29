"""Celery task for the monthly report. The job row holds who asked and for which month; the task takes only the job id."""
from hr_agent.core import asyncjob
from hr_agent.core.celery_app import celery_app
from hr_agent.modules.analytics import jobs


@celery_app.task(name="hr.generate_report")
def generate_report_task(job_id: int) -> None:
    asyncjob.run(lambda: jobs.run(job_id))  # run() records its own failures on the job row
