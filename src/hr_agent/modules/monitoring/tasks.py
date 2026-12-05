"""Celery tasks for the proactive jobs. A failed monitor is logged and recorded in `hr.monitor_runs` and does not stop the others."""
import logging

from hr_agent.core import asyncjob
from hr_agent.core.celery_app import celery_app
from hr_agent.modules.feedback import service as feedback
from hr_agent.modules.insights import anomalies
from hr_agent.modules.monitoring import compliance, digest, service
from hr_agent.modules.surveys import service as surveys

log = logging.getLogger(__name__)


@celery_app.task(name="hr.monitor")
def run_monitor(name: str) -> dict | None:
    try:
        return asyncjob.run(lambda: service.run_monitor(name))
    except Exception:  # recorded in monitor_runs by the service; never retried blindly so a notice cannot go out twice
        log.error("scheduled monitor %s failed", name)
        return None


@celery_app.task(name="hr.compliance")
def run_compliance() -> list[dict]:
    return [r for r in (run_monitor.run(f"compliance:{n}") for n in compliance.CHECKS) if r]


@celery_app.task(name="hr.anomalies")
def run_anomalies() -> list[dict]:
    return [r for r in (run_monitor.run(f"anomaly:{n}") for n in anomalies.DETECTORS) if r]


@celery_app.task(name="hr.expire_approvals")
def expire_approvals() -> int:
    return asyncjob.run(service.expire_approvals)


@celery_app.task(name="hr.monthly_digest")
def monthly_digest() -> dict | None:
    try:
        return asyncjob.run(digest.send_monthly_digest)
    except Exception:
        log.error("monthly digest failed")
        return None


@celery_app.task(name="hr.purge_feedback")
def purge_feedback() -> int:
    return asyncjob.run(feedback.purge_comments) + asyncjob.run(surveys.purge_comments)  # survey comments 90 days after the survey closed
