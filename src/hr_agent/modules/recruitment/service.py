"""Recruitment service: candidate search, screening runs, shortlist, interview booking, decision proposals.

Privacy: everything returned to the assistant uses references (APP-0008, CAND-008) and closed-vocabulary screening facts. Candidate names, emails
and phones are shown only to humans (approver view, rendered emails). The assistant never decides: it can read, run screening, book an
interview after the user confirms, and *propose* a rejection or offer that an HR manager must approve.
"""
import asyncio
import json
import re
from datetime import datetime, time, timedelta
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.config import settings
from hr_agent.core.errors import Conflict, DomainError, Invalid, NotFound, Unavailable
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.approvals.service import Handler
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.recruitment.screen import RUBRIC_VERSION

COMPANY = "Meghna Digital Ltd."
INTERVIEW_MINUTES = 60
INTERVIEW_HOURS = (time(9, 0), time(17, 0))  # earliest and latest start
STALE_BATCH_MINUTES = 30
MAX_RESULTS = 25
EMAIL_KINDS = {"reject": ("rejection", "candidate_rejection.md.j2"), "offer": ("offer_next_steps", "candidate_offer_next_steps.md.j2")}
_REF = re.compile(r"^APP-(\d{1,7})$")


def app_ref(i: int) -> str:
    return f"APP-{i:04d}"


def cand_ref(i: int) -> str:
    return f"CAND-{i:03d}"


def parse_ref(ref: str) -> int:
    m = _REF.match((ref or "").strip().upper())
    if not m:
        raise Invalid("Application reference must look like APP-0008.")
    return int(m.group(1))


def _scope(ctx: HRRequestContext) -> tuple[str, dict]:
    """SQL condition limiting which vacancies the caller may see: HR sees all, a hiring manager only their own."""
    if "recruit.read_all" in rbac.PERMISSIONS.get(ctx.role, set()):
        return "true", {}
    rbac.authorize(ctx, "recruit.read_assigned")
    return "v.hiring_manager_id = :me", {"me": ctx.employee_id}


def _row(r) -> dict:
    ex = r["extracted"] or {}
    flags = r["screening_flags"] or []
    return {"application_ref": app_ref(r["id"]), "candidate_ref": cand_ref(r["candidate_id"]), "vacancy": r["code"], "status": r["status"],
            "score": r["match_score"], "screened": r["screened_at"] is not None, "skills": ex.get("skills", []), "years": ex.get("years"), "degree": ex.get("degree"),
            "missing_skills": r["missing_skills"] or [], "flags": flags, "needs_human_review": bool(flags)}


_COLS = ("a.id, a.candidate_id, v.code, a.status, a.match_score, a.screened_at, a.extracted, a.missing_skills, a.screening_flags")


async def list_vacancies(ctx: HRRequestContext) -> list[dict]:
    cond, p = _scope(ctx)
    async with db.session() as s:
        rows = (await s.execute(text(
            f"select v.code, v.title, v.status, v.openings, v.required_skills, v.min_experience_years, count(a.id) n, count(a.screened_at) screened "
            f"from hr.job_vacancies v left join hr.applications a on a.vacancy_id=v.id where {cond} group by v.id order by v.code"), p)).mappings().all()
    return [{"code": r["code"], "title": r["title"], "status": r["status"], "openings": r["openings"], "required_skills": r["required_skills"],
             "min_experience_years": r["min_experience_years"], "applications": r["n"], "screened": r["screened"]} for r in rows]


async def get_vacancy(ctx: HRRequestContext, code: str) -> dict:
    cond, p = _scope(ctx)
    async with db.session() as s:
        r = (await s.execute(text(
            f"select v.code, v.title, v.status, v.openings, v.required_skills, v.min_experience_years, d.name dept from hr.job_vacancies v "
            f"join hr.departments d on d.id=v.department_id where {cond} and v.code=:c"), {**p, "c": code.strip().upper()})).mappings().first()
    if not r:
        raise NotFound("Vacancy not found")
    return {k: r[k] for k in ("code", "title", "status", "openings", "required_skills", "min_experience_years")} | {"department": r["dept"]}


async def search(ctx: HRRequestContext, *, vacancy: str | None = None, min_score: int | None = None, status: str | None = None,
                 skill: str | None = None, limit: int = 10) -> list[dict]:
    cond, p = _scope(ctx)
    where, params = [cond], dict(p)
    if vacancy:
        where.append("v.code=:vac"); params["vac"] = vacancy.strip().upper()
    if min_score is not None:
        where.append("a.match_score >= :ms"); params["ms"] = int(min_score)
    if status:
        where.append("a.status=:st"); params["st"] = status
    if skill:
        where.append("(a.extracted::jsonb -> 'skills') @> cast(:sk as jsonb)"); params["sk"] = json.dumps([skill])
    params["n"] = max(1, min(int(limit), MAX_RESULTS))
    async with db.session() as s:
        rows = (await s.execute(text(f"select {_COLS} from hr.applications a join hr.job_vacancies v on v.id=a.vacancy_id where {' and '.join(where)} "
                                     f"order by a.match_score desc nulls last, a.id limit :n"), params)).mappings().all()
    return [_row(r) for r in rows]


async def get_application(ctx: HRRequestContext, ref: str) -> dict:
    cond, p = _scope(ctx)
    async with db.session() as s:
        r = (await s.execute(text(f"select {_COLS}, a.screening_summary, a.rubric_version, v.title from hr.applications a join hr.job_vacancies v on v.id=a.vacancy_id "
                                  f"where {cond} and a.id=:i"), {**p, "i": parse_ref(ref)})).mappings().first()
    if not r:
        raise NotFound("Application not found")
    return _row(r) | {"vacancy_title": r["title"], "summary": r["screening_summary"], "rubric_version": r["rubric_version"],
                      "advisory": "The score is advisory. Only humans shortlist, reject or hire."}


# ---- screening runs (Celery) ---------------------------------------------------------------
def _enqueue(ids: list[int], batch_id: int) -> None:
    from hr_agent.modules.recruitment.tasks import screen_application_task
    for i in ids:
        screen_application_task.delay(i, batch_id)


async def start_screening(ctx: HRRequestContext, vacancy_code: str) -> dict:
    rbac.authorize(ctx, "recruit.screen")
    async with db.session() as s, s.begin():
        v = (await s.execute(text("select id, status from hr.job_vacancies where code=:c"), {"c": vacancy_code.strip().upper()})).first()
        if not v:
            raise NotFound("Vacancy not found")
        if v[1] == "closed":
            raise Invalid("Vacancy is closed.")
        ids = [r[0] for r in await s.execute(text("select id from hr.applications where vacancy_id=:v order by id"), {"v": v[0]})]
        if not ids:
            raise Invalid("Vacancy has no applications.")
        await s.execute(text("update hr.screening_batches set status='failed', finished_at=:n where vacancy_id=:v and status in ('queued','running') and created_at < :old"),
                        {"v": v[0], "n": clock.now(), "old": clock.now() - timedelta(minutes=STALE_BATCH_MINUTES)})
        try:
            batch_id = (await s.execute(text(
                "insert into hr.screening_batches (vacancy_id, requested_by_id, status, total, rubric_version, created_at) values (:v,:e,'queued',:t,:r,:n) returning id"),
                {"v": v[0], "e": ctx.employee_id, "t": len(ids), "r": RUBRIC_VERSION, "n": clock.now()})).scalar_one()
        except IntegrityError:
            raise Conflict("A screening run for this vacancy is already in progress.")
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="recruit.screening_start", target=f"batch:{batch_id}", status="ok", meta={"vacancy": vacancy_code, "total": len(ids)}))
    try:
        await asyncio.to_thread(_enqueue, ids, batch_id)
    except Exception as exc:  # broker down: do not leave a batch that can never finish
        async with db.session() as s, s.begin():
            await s.execute(text("update hr.screening_batches set status='failed', finished_at=:n where id=:b"), {"n": clock.now(), "b": batch_id})
        raise Unavailable("The background job queue is unavailable; nothing was screened.") from exc
    return {"batch_id": batch_id, "total": len(ids), "status": "queued"}


async def batch_status(ctx: HRRequestContext, batch_id: int) -> dict:
    rbac.authorize(ctx, "recruit.screen")
    async with db.session() as s:
        r = (await s.execute(text("select b.id, v.code, b.status, b.total, b.done, b.failed, b.rubric_version from hr.screening_batches b join hr.job_vacancies v on v.id=b.vacancy_id "
                                  "where b.id=:i"), {"i": batch_id})).mappings().first()
    if not r:
        raise NotFound("Screening batch not found")
    return {"batch_id": r["id"], "vacancy": r["code"], "status": r["status"], "total": r["total"], "done": r["done"], "failed": r["failed"], "rubric_version": r["rubric_version"]}


# ---- human shortlist ---------------------------------------------------------------------------
async def shortlist(ctx: HRRequestContext, ref: str, shortlisted: bool) -> dict:
    """Human action (dashboard). HR, or the vacancy's own hiring manager, marks an applicant shortlisted or back to applied."""
    rbac.authorize(ctx, "recruit.shortlist")
    cond, p = _scope(ctx)
    i = parse_ref(ref)
    async with db.session() as s, s.begin():
        r = (await s.execute(text(f"select a.status from hr.applications a join hr.job_vacancies v on v.id=a.vacancy_id where {cond} and a.id=:i for update of a"), {**p, "i": i})).first()
        if not r:
            raise NotFound("Application not found")
        want, allowed = ("shortlisted", "applied") if shortlisted else ("applied", "shortlisted")
        if r[0] != allowed:
            raise Conflict(f"Application is '{r[0]}'; only '{allowed}' can change to '{want}'.")
        await s.execute(text("update hr.applications set status=:w where id=:i"), {"w": want, "i": i})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="recruit.shortlist" if shortlisted else "recruit.unshortlist", target=app_ref(i), status="ok", meta=None))
    return {"application_ref": app_ref(i), "status": want}


# ---- interview booking -------------------------------------------------------------------------
async def schedule_interview(ctx: HRRequestContext, ref: str, start: datetime, mode: str) -> dict:
    rbac.authorize(ctx, "recruit.schedule")
    if mode not in ("onsite", "online"):
        raise Invalid("Mode must be 'onsite' or 'online'.")
    start = clock.local(start).replace(second=0, microsecond=0)  # a typed time is company time
    i = parse_ref(ref)
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select a.status, v.hiring_manager_id from hr.applications a join hr.job_vacancies v on v.id=a.vacancy_id where a.id=:i for update of a"), {"i": i})).first()
        if not r:
            raise NotFound("Application not found")
        if r[0] not in ("shortlisted", "interview"):
            raise Invalid(f"Only shortlisted applicants can be scheduled (this one is '{r[0]}').")
        interviewer = r[1]
        if start.date() <= clock.today():
            raise Invalid("Interview must be on a future date.")
        hol = {x[0] for x in await s.execute(text("select holiday_date from hr.holidays where holiday_date=:d"), {"d": start.date()})}
        if start.weekday() in clock.WEEKLY_OFF or start.date() in hol:
            raise Invalid("That day is a weekly or public holiday.")
        if not INTERVIEW_HOURS[0] <= start.time() <= INTERVIEW_HOURS[1]:
            raise Invalid("Interviews start between 09:00 and 17:00.")
        await s.execute(text("select id from hr.employees where id=:e for update"), {"e": interviewer})  # serialise bookings for this interviewer
        w = timedelta(minutes=INTERVIEW_MINUTES)
        clash = (await s.execute(text("select 1 from hr.interviews where status='scheduled' and (interviewer_id=:iv or application_id=:a) and scheduled_at > :lo and scheduled_at < :hi limit 1"),
                                 {"iv": interviewer, "a": i, "lo": start - w, "hi": start + w})).first()
        if clash:
            raise Conflict("The interviewer or the candidate already has an interview within an hour of that time.")
        iid = (await s.execute(text("insert into hr.interviews (application_id, interviewer_id, scheduled_at, mode, status) values (:a,:iv,:t,:m,'scheduled') returning id"),
                               {"a": i, "iv": interviewer, "t": start, "m": mode})).scalar_one()
        await s.execute(text("update hr.applications set status='interview' where id=:i"), {"i": i})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="recruit.schedule_interview", target=app_ref(i), status="ok", meta={"interview_id": iid, "at": start.isoformat()}))
    return {"interview_id": iid, "application_ref": app_ref(i), "scheduled_at": start.isoformat(), "mode": mode, "minutes": INTERVIEW_MINUTES,
            "note": "Booked in the HR system. No calendar invitation is sent yet."}


# ---- decisions (approval engine) ------------------------------------------------------------------
_env = None


def _render(kind_key: str, name: str, title: str) -> tuple[str, str]:
    global _env
    if _env is None:
        _env = Environment(loader=FileSystemLoader(Path(settings.COMPANY_CONTEXT_DIR) / "templates"), undefined=StrictUndefined, autoescape=False)
    kind, tpl = EMAIL_KINDS[kind_key]
    return kind, _env.get_template(tpl).render(company=COMPANY, name=name, title=title)


async def draft_email(ctx: HRRequestContext, ref: str, decision: str) -> dict:
    """Template with a [CANDIDATE NAME] placeholder: the candidate's name is never sent to the assistant."""
    rbac.authorize(ctx, "recruit.draft_email")
    if decision not in EMAIL_KINDS:
        raise Invalid("Draft kind must be 'reject' or 'offer'.")
    cond, p = _scope(ctx)
    async with db.session() as s:
        r = (await s.execute(text(f"select v.title from hr.applications a join hr.job_vacancies v on v.id=a.vacancy_id where {cond} and a.id=:i"), {**p, "i": parse_ref(ref)})).first()
    if not r:
        raise NotFound("Application not found")
    return {"application_ref": ref.upper(), "draft": _render(decision, "[CANDIDATE NAME]", r[0])[1], "status": "DRAFT - not sent; HR sends it after the decision is approved"}


async def propose_decision(ctx: HRRequestContext, ref: str, decision: str, reason: str, terms: dict | None = None) -> dict:
    """Create an approval request for the HR manager. Nothing changes until a human approves it. An offer carries its terms (pay, start date),
    which only HR enters on the application page: the assistant's tool passes none, so it can propose rejections only."""
    rbac.authorize(ctx, "recruit.propose_decision")
    if decision not in EMAIL_KINDS:
        raise Invalid("Decision must be 'reject' or 'offer'.")
    reason = (reason or "").strip()[:200]
    if not reason:
        raise Invalid("A job-related reason is required.")
    i = parse_ref(ref)
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select a.status from hr.applications a where a.id=:i for update of a"), {"i": i})).first()
        if not r:
            raise NotFound("Application not found")
        ok_from = ("applied", "shortlisted", "interview") if decision == "reject" else ("shortlisted", "interview")
        if r[0] not in ok_from:
            raise Invalid(f"A '{decision}' cannot be proposed for an application that is '{r[0]}'.")
        dup = (await s.execute(text("select id from approval.requests where type='application_decision' and status='pending' and (payload->>'application_id')::int=:i"), {"i": i})).first()
        if dup:
            raise Conflict(f"A decision for this application is already waiting for approval (APR-{dup[0]}).")
        payload = {"application_id": i, "decision": decision, "from_status": r[0], "reason": reason}
        if decision == "offer":
            from hr_agent.modules.recruitment import offers  # here: offers imports this module
            payload["terms"] = await offers.check_terms(s, i, terms)
        req = await approvals.create(s, type_="application_decision", payload=payload,
                                     requested_by_id=ctx.employee_id, required_role="hr_manager", approver_id=None)
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="recruit.propose_decision", target=app_ref(i), status="ok", meta={"approval_id": req.id, "decision": decision}))
    return {"submitted": True, "approval_id": req.id, "status": "pending", "approver": "HR manager", "application_ref": app_ref(i), "decision": decision}


async def _lock_app(s: AsyncSession, payload: dict):
    r = (await s.execute(text("select a.status, c.full_name, v.title from hr.applications a join hr.candidates c on c.id=a.candidate_id join hr.job_vacancies v on v.id=a.vacancy_id "
                              "where a.id=:i for update of a"), {"i": payload["application_id"]})).first()
    if not r:
        raise DomainError("application no longer exists")
    if r[0] != payload["from_status"]:
        raise Conflict(f"Application changed from '{payload['from_status']}' to '{r[0]}' since this was proposed; propose again.")
    return r


async def _on_approved(s: AsyncSession, req, approver_id: int) -> None:
    p = req.payload
    status, name, title = await _lock_app(s, p)
    new = "rejected" if p["decision"] == "reject" else "offered"
    await s.execute(text("update hr.applications set status=:n where id=:i"), {"n": new, "i": p["application_id"]})
    if new == "offered":  # the offer letter is written and emailed with a personal accept/decline link
        from hr_agent.modules.recruitment import offers  # here: offers imports this module
        await offers.create_on_approval(s, p["application_id"], p["terms"], req.id)
        return
    kind, body = _render(p["decision"], name, title)
    await s.execute(text("update hr.interviews set status='cancelled' where application_id=:i and status='scheduled'"), {"i": p["application_id"]})
    await s.execute(text("insert into hr.candidate_messages (application_id, kind, body, status, approval_id, created_at) values (:a,:k,:b,'ready_to_send',:ap,:n)"),
                    {"a": p["application_id"], "k": kind, "b": body, "ap": req.id, "n": clock.now()})


async def _on_closed(s: AsyncSession, req, status: str) -> None:
    return None  # a proposal reserves nothing, so there is nothing to release


async def _describe(s: AsyncSession, req) -> dict:
    """Human view for the approver, including the candidate's name and the exact email that will be prepared. Never sent to an LLM."""
    p = req.payload
    r = (await s.execute(text("select a.status, a.match_score, a.screening_flags, a.screening_summary, c.full_name, v.title, v.code from hr.applications a "
                              "join hr.candidates c on c.id=a.candidate_id join hr.job_vacancies v on v.id=a.vacancy_id where a.id=:i"), {"i": p["application_id"]})).first()
    if not r:
        return {"summary": "Application record missing"}
    out = {"application_ref": app_ref(p["application_id"]), "candidate_name": r[4], "vacancy": f"{r[6]} {r[5]}", "decision": p["decision"], "reason": p["reason"],
           "current_status": r[0], "score": r[1], "flags": r[2] or [], "screening_summary": r[3]}
    if p["decision"] == "offer" and p.get("terms"):
        from hr_agent.modules.recruitment import offers  # here: offers imports this module
        return out | {"offer_terms": await offers.describe_terms(s, p["terms"]),
                      "note": "Screening score is advisory. Approving writes the offer letter and emails it to the candidate with a personal accept/decline link."}
    return out | {"email_draft": _render(p["decision"], r[4], r[5])[1],
                  "note": "Screening score is advisory. Approving changes the status and prepares the email; it does not send it."}


approvals.register("application_decision", Handler(on_approved=_on_approved, on_closed=_on_closed, describe=_describe))
