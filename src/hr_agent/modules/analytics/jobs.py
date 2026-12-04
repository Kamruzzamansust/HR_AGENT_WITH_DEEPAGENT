"""The monthly report as a background job, so a chat turn or an HTTP call returns at once and the person is told when the files are ready.

The worker rebuilds the requester's context from `hr.users` (current role, so a demoted user gets fewer sections) and calls the same `report.generate`.
A job only runs from `queued`: a redelivered message cannot run it twice. A job that stays queued or running too long is reported as failed.
"""
import asyncio
import json
import logging
from datetime import timedelta

from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db
from hr_agent.core.config import settings
from hr_agent.core.errors import DomainError, NotFound, Unavailable
from hr_agent.modules.analytics import report
from hr_agent.modules.audit import service as audit
from hr_agent.modules.notifications import service as notifications

log = logging.getLogger(__name__)
STALE_MINUTES = 10  # task_time_limit is 3 minutes; a job older than this lost its worker


def _enqueue(job_id: int) -> None:
    from hr_agent.modules.analytics.tasks import generate_report_task
    generate_report_task.delay(job_id)


async def start(ctx: HRRequestContext, month: str | None = None) -> dict:
    report.sections_for(ctx)  # authorizes report.monthly before anything is queued
    year, mon = report.parse_month(month)
    key = f"{year}-{mon:02d}"
    now = clock.now()
    async with db.session() as s, s.begin():
        active = (await s.execute(text("select id, status from hr.report_jobs where user_id=:u and month=:m and status in ('queued','running') and created_at>:c order by id desc limit 1"),
                                  {"u": int(ctx.user_id), "m": key, "c": now - timedelta(minutes=STALE_MINUTES)})).first()
        if active:  # the same request again returns the job already in flight
            return {"job_id": active[0], "month": key, "status": active[1]}
        job_id = (await s.execute(text("insert into hr.report_jobs (user_id, month, status, created_at) values (:u,:m,'queued',:n) returning id"),
                                  {"u": int(ctx.user_id), "m": key, "n": now})).scalar_one()
    await audit.record(ctx, "report.job_start", target=f"job:{job_id}", meta={"month": key})
    try:
        await asyncio.to_thread(_enqueue, job_id)
    except Exception as exc:  # broker down: do not leave a job that can never run
        await _finish(job_id, "failed", error="Background queue unavailable.")
        raise Unavailable("The background job queue is unavailable; no report was started.") from exc
    return {"job_id": job_id, "month": key, "status": "queued"}


async def _finish(job_id: int, status: str, *, result: dict | None = None, error: str | None = None, notice: tuple[int, str] | None = None) -> None:
    async with db.session() as s, s.begin():
        await s.execute(text("update hr.report_jobs set status=:st, result=cast(:r as json), error=:e, finished_at=:n where id=:i"),
                        {"st": status, "r": None if result is None else json.dumps(result), "e": error, "n": clock.now(), "i": job_id})
        if notice:
            await notifications.notify(s, notice[0], "report", notice[1], "Ask the assistant for the report status to get the download links.", f"report_job:{job_id}")


async def run(job_id: int) -> None:
    async with db.session() as s, s.begin():
        job = (await s.execute(text("select user_id, month, status from hr.report_jobs where id=:i for update"), {"i": job_id})).first()
        if not job or job[2] != "queued":
            return  # unknown job, or a redelivered message for a job that already started
        await s.execute(text("update hr.report_jobs set status='running' where id=:i"), {"i": job_id})
        who = (await s.execute(text("select u.id, u.employee_id, e.department_id, u.email, u.role from hr.users u join hr.employees e on e.id=u.employee_id where u.id=:u"),
                               {"u": job[0]})).first()
    if not who:
        return await _finish(job_id, "failed", error="Requester no longer exists.")
    ctx = HRRequestContext(tenant_id=settings.TENANT_ID, user_id=str(who[0]), employee_id=who[1], role=who[4], department_id=who[2], email=who[3])
    month = job[1]
    try:
        out = await report.generate(ctx, month)  # audited as the requester's own report.monthly
    except DomainError as exc:  # e.g. the user lost the report permission since asking
        return await _finish(job_id, "failed", error=str(exc)[:200], notice=(who[1], f"Monthly HR report {month} could not be made"))
    except Exception:  # a bug must not leave the job running forever; the cause goes to the worker log, never to the user
        log.exception("report job %s failed", job_id)
        return await _finish(job_id, "failed", error="Report generation failed.", notice=(who[1], f"Monthly HR report {month} could not be made"))
    await _finish(job_id, "done", result=out, notice=(who[1], f"Monthly HR report {month} is ready"))


async def status(ctx: HRRequestContext, job_id: int) -> dict:
    report.sections_for(ctx)
    async with db.session() as s:
        r = (await s.execute(text("select id, month, status, result, error, created_at from hr.report_jobs where id=:i and user_id=:u"), {"i": job_id, "u": int(ctx.user_id)})).first()
    if not r:
        raise NotFound("Report job not found")  # someone else's job looks the same as a missing one
    state, error = r[2], r[4]
    if state in ("queued", "running") and r[5] < clock.now() - timedelta(minutes=STALE_MINUTES):
        state, error = "failed", "The job did not finish. Ask for the report again."
    return {"job_id": r[0], "month": r[1], "status": state, "report": r[3] if state == "done" else None, "error": error}


async def recent(ctx: HRRequestContext, limit: int = 10) -> list[dict]:
    """The caller's latest report jobs, newest first, so a page reload finds them again."""
    report.sections_for(ctx)
    async with db.session() as s:
        ids = (await s.execute(text("select id from hr.report_jobs where user_id=:u order by created_at desc, id desc limit :n"), {"u": int(ctx.user_id), "n": max(1, min(limit, 20))})).scalars().all()
    return [await status(ctx, i) for i in ids]
