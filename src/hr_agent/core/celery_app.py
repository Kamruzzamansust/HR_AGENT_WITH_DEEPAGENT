"""Celery application (broker = Redis database 1). Tasks live in each module's tasks.py and are imported by hr_agent/worker.py."""
from celery import Celery

from hr_agent.core.config import settings

celery_app = Celery("hr_agent", broker=settings.celery_broker or "memory://")
celery_app.conf.update(task_serializer="json", accept_content=["json"], task_acks_late=True, worker_prefetch_multiplier=1,
                       task_time_limit=180, task_soft_time_limit=150, broker_connection_retry_on_startup=True, task_ignore_result=True)
celery_app.conf.timezone = "Asia/Dhaka"  # Beat schedules run in company time
