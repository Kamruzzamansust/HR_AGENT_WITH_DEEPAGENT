"""Background jobs for the policy library (run by the Celery worker)."""
import logging

from sqlalchemy.exc import OperationalError

from hr_agent.core import asyncjob
from hr_agent.core.celery_app import celery_app
from hr_agent.modules.knowledge import library

log = logging.getLogger(__name__)


@celery_app.task(name="hr.index_document", bind=True, max_retries=3)
def index_document_task(self, doc_id: int) -> None:
    try:
        chunks = library.index_document(doc_id)
    except OperationalError as exc:  # database blip: retry before calling it failed
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc, countdown=5 * (self.request.retries + 1))
        library.mark_failed(doc_id)
    except Exception:  # unreadable file or a bug: never leave it queued forever
        log.exception("indexing document %s failed", doc_id)
        library.mark_failed(doc_id)
    else:
        log.info("document %s indexed: %s chunks", doc_id, chunks)


@celery_app.task(name="hr.policy_ack_reminders")
def policy_ack_reminders_task() -> int:
    """Remind people before a policy's confirm-by date and tell line managers the day after it."""
    return asyncjob.run(lambda: library.remind())


@celery_app.task(name="hr.fail_stuck_indexing")
def fail_stuck_indexing_task() -> int:
    n = library.fail_stuck()
    if n:
        log.warning("%s upload(s) stuck while indexing were marked failed", n)
    return n
