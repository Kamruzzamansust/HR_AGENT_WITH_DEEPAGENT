"""Background jobs for recruitment (run by the Celery worker)."""
import logging

from sqlalchemy.exc import OperationalError

from hr_agent.core import asyncjob
from hr_agent.core.celery_app import celery_app
from hr_agent.modules.recruitment import careers, offers, parse, pipeline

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


@celery_app.task(name="hr.send_offer", autoretry_for=(Exception,), retry_backoff=30, max_retries=5)
def send_offer_task(offer_id: int) -> None:
    """The offer email. The message carries only the offer id; the address and letter are read from the database at send time."""
    asyncjob.run(lambda: offers.send(offer_id))


@celery_app.task(name="hr.send_career_confirmation", autoretry_for=(Exception,), retry_backoff=30, max_retries=5)
def send_career_confirmation_task(row_id: int) -> None:
    """The careers-page confirmation email. The message carries only the row id."""
    asyncjob.run(lambda: careers.send_confirmation(row_id))


@celery_app.task(name="hr.purge_career_applications")
def purge_career_applications_task() -> int:
    return asyncjob.run(careers.purge_unconfirmed)

