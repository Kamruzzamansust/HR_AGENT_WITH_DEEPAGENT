"""The monthly retention job (Celery Beat). Removes nothing unless RETENTION_ENABLED is set; always records the counts."""
from hr_agent.core.celery_app import celery_app
from hr_agent.modules.retention import service


@celery_app.task(name="hr.retention")
def retention_task() -> dict:
    return service.run()
