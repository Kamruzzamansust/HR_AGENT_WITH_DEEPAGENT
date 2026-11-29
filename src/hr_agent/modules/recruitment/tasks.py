"""Background jobs for recruitment (run by the Celery worker)."""
import logging

from sqlalchemy.exc import OperationalError

from hr_agent.core.celery_app import celery_app
from hr_agent.modules.recruitment import parse, pipeline

log = logging.getLogger(__name__)


@celery_app.task(name="hr.screen_application", bind=True, max_retries=3)
def screen_application_task(self, application_id: int, batch_id: int | None = None) -> None:
    try:
        pipeline.screen_application(application_id)
    except OperationalError as exc:  # database blip: retry, do not count as failed yet
        raise self.retry(exc=exc, countdown=5 * (self.request.retries + 1))
    except (parse.ParseError, LookupError) as exc:
        log.warning("screening failed for application %s: %s", application_id, exc)  # message never holds CV content
        pipeline.record_result(batch_id, ok=False)
        return
    except Exception:  # a bug must not leave the batch hanging forever
        log.exception("unexpected error screening application %s", application_id)
        pipeline.record_result(batch_id, ok=False)
        return
    pipeline.record_result(batch_id, ok=True)
