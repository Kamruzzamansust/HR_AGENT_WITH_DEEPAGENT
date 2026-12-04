"""The applicant-tracking screens: vacancies, adding candidates with a CV, the pipeline board, the candidate's identity and CV, interviews
and their feedback. The assistant keeps using `service.py`, which shows references only; this file serves people.

Fairness: the pipeline board is blind (reference, score, skills, status). The candidate's name and contact details appear only on the
application page, to HR and the vacancy's hiring manager. Scores are advisory; people shortlist, interview and decide (decisions go
through the approval engine in `service.propose_decision`).
"""
import json
import re
from datetime import timedelta

import filetype
from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac, storage
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.recruitment.service import _scope, app_ref, cand_ref, parse_ref

CV_TYPES = {"application/pdf": "pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx"}
STORED_CV = re.compile(r"^storage:(cvs/[0-9a-f]{32})\.(pdf|docx)$")  # an uploaded CV; seed CVs are plain basenames in CV_DIR
STAGES = ("applied", "shortlisted", "interview", "offered", "hired", "declined", "rejected")
VACANCY_STATUSES = ("open", "on_hold", "closed")
HIRING_ROLES = sorted(r for r, p in rbac.PERMISSIONS.items() if p & {"recruit.read_assigned", "recruit.read_all"})  # who can open their vacancy


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


# ---- vacancies -------------------------------------------------------------------------------------------------------------
async def save_vacancy(ctx: HRRequestContext, data: dict, code: str | None = None) -> dict:
    """Open a vacancy, or change one. The hiring manager must be a current employee; the pay range is shown to HR only."""
    rbac.authorize(ctx, "recruit.manage")
    if data["salary_min"] > data["salary_max"]:
        raise Invalid("The minimum salary must not exceed the maximum.")
    if data["status"] not in VACANCY_STATUSES:
        raise Invalid(f"Status must be one of {', '.join(VACANCY_STATUSES)}.")
    async with db.session() as s, s.begin():
        known = {n.lower(): n for n in (await s.execute(text("select name from hr.skills"))).scalars()}  # screening matches these exact names
        unknown = sorted({x.strip() for x in data["required_skills"] if x.strip() and x.strip().lower() not in known})
        if unknown:
            raise Invalid(f"Unknown skill(s): {', '.join(unknown)}. Add them to the skills list first.")
        skills = sorted({known[x.strip().lower()] for x in data["required_skills"] if x.strip()})
        dept = (await s.execute(text("select id from hr.departments where code=:c"), {"c": data["department_code"]})).scalar()
        mgr = (await s.execute(text("select e.id from hr.employees e join hr.users u on u.employee_id=e.id where e.code=:c and e.status in ('active','probation') "
                                    "and u.role = any(:roles)"), {"c": data["hiring_manager_code"], "roles": HIRING_ROLES})).scalar()
        if dept is None or mgr is None:
            raise Invalid("Unknown department, or the hiring manager is not a current employee whose role can see their vacancies (a manager or HR).")
        p = {"t": data["title"].strip(), "d": dept, "m": mgr, "o": data["openings"], "st": data["status"], "sk": json.dumps(skills),
             "y": data["min_experience_years"], "a": data["salary_min"], "b": data["salary_max"]}
        if code is None:
            await s.execute(text("select pg_advisory_xact_lock(hashtext('hr.job_vacancies.code'))"))
            n = (await s.execute(text("select coalesce(max(substring(code from 'VAC-([0-9]+)')::int), 0) from hr.job_vacancies"))).scalar_one()
            code = f"VAC-{n + 1:03d}"
            await s.execute(text("insert into hr.job_vacancies (code, title, department_id, hiring_manager_id, openings, status, required_skills, min_experience_years, "
                                 "salary_min, salary_max, opened_on) values (:c,:t,:d,:m,:o,:st,cast(:sk as json),:y,:a,:b,:today)"), {**p, "c": code, "today": clock.today()})
        elif not (await s.execute(text("update hr.job_vacancies set title=:t, department_id=:d, hiring_manager_id=:m, openings=:o, status=:st, "
                                       "required_skills=cast(:sk as json), min_experience_years=:y, salary_min=:a, salary_max=:b where code=:c"), {**p, "c": code})).rowcount:
            raise NotFound("Vacancy not found")
        s.add(_audit(ctx, "recruit.save_vacancy", code, {"status": data["status"]}))
    return {"code": code, "status": data["status"]}


async def vacancy_detail(ctx: HRRequestContext, code: str) -> dict:
    """The vacancy with its pay range for HR, and the pipeline board (blind: references and facts, no names)."""
    cond, p = _scope(ctx)
    async with db.session() as s:
        v = (await s.execute(text(f"select v.id, v.code, v.title, v.status, v.openings, v.required_skills, v.min_experience_years, v.salary_min, v.salary_max, "
                                  f"v.opened_on, d.code, d.name, m.code, m.full_name from hr.job_vacancies v join hr.departments d on d.id=v.department_id "
                                  f"join hr.employees m on m.id=v.hiring_manager_id where {cond} and v.code=:c"), {**p, "c": code.upper()})).first()
        if not v:
            raise NotFound("Vacancy not found")
        apps = (await s.execute(text("select a.id, a.candidate_id, a.status, a.match_score, a.applied_on, a.extracted, a.screening_flags, a.screened_at "
                                     "from hr.applications a where a.vacancy_id=:v order by a.match_score desc nulls last, a.id limit 500"), {"v": v[0]})).all()
    hr = rbac.can(ctx, "recruit.read_all")
    board = {stage: [] for stage in STAGES}
    for a in apps:
        board.setdefault(a[2], []).append({"application_ref": app_ref(a[0]), "candidate_ref": cand_ref(a[1]), "score": a[3], "applied_on": a[4].isoformat(),
                                           "skills": (a[5] or {}).get("skills", []), "needs_human_review": bool(a[6]), "screened": a[7] is not None})
    return {"code": v[1], "title": v[2], "status": v[3], "openings": v[4], "required_skills": v[5], "min_experience_years": v[6],
            **({"salary_min": v[7], "salary_max": v[8]} if hr else {}), "opened_on": v[9].isoformat(), "department_code": v[10], "department": v[11],
            "hiring_manager_code": v[12], "hiring_manager": v[13], "board": board}


# ---- candidates and CVs ----------------------------------------------------------------------------------------------------
def check_cv(cv: bytes) -> str:
    """The CV's extension if it is a PDF or Word file within the size limit (checked from the bytes, not the name)."""
    if len(cv) > storage.MAX_BYTES:
        raise Invalid(f"The CV is larger than {storage.MAX_BYTES // (1024 * 1024)} MB.")
    kind = filetype.guess(cv)
    if kind is None or kind.mime not in CV_TYPES:
        raise Invalid("The CV must be a PDF or a Word (.docx) file.")
    return CV_TYPES[kind.mime]


async def insert_application(s, vacancy_id: int, person: dict, cv_file: str) -> tuple[int, int]:
    """(application id, candidate id) for a new application, in the caller's transaction. A known email reuses the candidate; a second
    application to the same vacancy is refused. Used by HR's "Add a candidate" and by a confirmed careers-page application."""
    email = person["email"].strip().lower()
    cand = (await s.execute(text("select id from hr.candidates where lower(email)=:e"), {"e": email})).scalar()
    if cand and (await s.execute(text("select 1 from hr.applications where candidate_id=:c and vacancy_id=:v"), {"c": cand, "v": vacancy_id})).first():
        raise Conflict("This candidate has already applied to this vacancy.")
    if not cand:
        cand = (await s.execute(text("insert into hr.candidates (full_name, email, phone, source, profile) values (:n,:e,:p,:src,cast('{}' as json)) returning id"),
                                {"n": person["full_name"].strip(), "e": email, "p": person["phone"].strip(), "src": person["source"]})).scalar_one()
    # the CV belongs to this application: an earlier application keeps the CV it was screened and decided on
    aid = (await s.execute(text("insert into hr.applications (vacancy_id, candidate_id, status, applied_on, cv_file) values (:v,:c,'applied',:d,:f) returning id"),
                           {"v": vacancy_id, "c": cand, "d": clock.today(), "f": cv_file})).scalar_one()
    return aid, cand


async def add_candidate(ctx: HRRequestContext, vacancy_code: str, person: dict, cv: bytes) -> dict:
    """A new application with its CV (PDF or Word), stored encrypted. Screening is started separately for the vacancy."""
    rbac.authorize(ctx, "recruit.manage")
    ext = check_cv(cv)
    key = storage.put("cvs", cv)
    try:
        async with db.session() as s, s.begin():
            vac = (await s.execute(text("select id, status from hr.job_vacancies where code=:c for update"), {"c": vacancy_code.upper()})).first()
            if vac is None:
                raise NotFound("Vacancy not found")
            if vac[1] != "open":
                raise Invalid("Applications can be added only to an open vacancy.")
            aid, cand = await insert_application(s, vac[0], person, f"storage:{key}.{ext}")
            s.add(_audit(ctx, "recruit.add_candidate", app_ref(aid), {"vacancy": vacancy_code.upper()}))
    except Exception:
        storage.delete(key)
        raise
    return {"application_ref": app_ref(aid), "candidate_ref": cand_ref(cand), "status": "applied"}


async def candidate(ctx: HRRequestContext, ref: str) -> dict:
    """Who the applicant is, for the people who interview and decide. Each view is audited."""
    cond, p = _scope(ctx)
    i = parse_ref(ref)
    async with db.session() as s, s.begin():
        r = (await s.execute(text(f"select c.id, c.full_name, c.email, c.phone, c.source, coalesce(a.cv_file, c.cv_file) is not null from hr.applications a join hr.candidates c on c.id=a.candidate_id "
                                  f"join hr.job_vacancies v on v.id=a.vacancy_id where {cond} and a.id=:i"), {**p, "i": i})).first()
        if not r:
            raise NotFound("Application not found")
        human = (await s.execute(text("select i.id, i.scheduled_at, i.mode, i.status, i.rating, i.feedback, e.full_name from hr.interviews i "
                                      "join hr.employees e on e.id=i.interviewer_id where i.application_id=:a order by i.scheduled_at"), {"a": i})).all()
        ai = (await s.execute(text("select id, scheduled_at, status, end_reason, invite_status from hr.ai_interviews where application_id=:a order by scheduled_at"), {"a": i})).all()
        s.add(_audit(ctx, "recruit.view_candidate", app_ref(i)))
    return {"candidate_ref": cand_ref(r[0]), "full_name": r[1], "email": r[2], "phone": r[3], "source": r[4], "has_cv": r[5],
            "interviews": [{"id": x[0], "scheduled_at": x[1].isoformat(), "mode": x[2], "status": x[3], "rating": x[4], "feedback": x[5], "interviewer": x[6]} for x in human],
            "ai_interviews": [{"id": x[0], "scheduled_at": x[1].isoformat(), "status": x[2], "end_reason": x[3], "invite_status": x[4]} for x in ai]}


def stored_cv_key(cv_file: str | None) -> str | None:
    m = STORED_CV.match(cv_file or "")
    return m.group(1) if m else None


async def cv_file(ctx: HRRequestContext, ref: str) -> tuple[bytes, str, str]:
    """The CV for download: (bytes, content type, file name). Uploaded CVs come from encrypted storage, seed CVs from CV_DIR."""
    from hr_agent.modules.recruitment.pipeline import cv_path  # the same basename-only rule the screening worker uses
    cond, p = _scope(ctx)
    i = parse_ref(ref)
    async with db.session() as s, s.begin():
        f = (await s.execute(text(f"select coalesce(a.cv_file, c.cv_file) from hr.applications a join hr.candidates c on c.id=a.candidate_id join hr.job_vacancies v on v.id=a.vacancy_id "
                                  f"where {cond} and a.id=:i"), {**p, "i": i})).scalar()
        if not f:
            raise NotFound("No CV on file")
        s.add(_audit(ctx, "recruit.download_cv", app_ref(i)))
    ext = f.rsplit(".", 1)[-1].lower()
    mime = next((m for m, e in CV_TYPES.items() if e == ext), "application/octet-stream")
    key = stored_cv_key(f)
    data = storage.get(key) if key else cv_path(f).read_bytes()
    return data, mime, f"{app_ref(i)}-cv.{ext}"


# ---- interviews ------------------------------------------------------------------------------------------------------------
async def record_feedback(ctx: HRRequestContext, interview_id: int, rating: int, feedback: str) -> dict:
    """The interviewer (or HR) records a 1 to 5 rating and job-related notes after the interview. This is input for people, not a decision."""
    if not 1 <= rating <= 5:
        raise Invalid("The rating is 1 to 5.")
    feedback = feedback.strip()
    if not feedback:
        raise Invalid("Write a short job-related note with the rating.")
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select i.interviewer_id, i.scheduled_at, i.status, i.application_id from hr.interviews i where i.id=:i for update"), {"i": interview_id})).first()
        if not r or not (r[0] == ctx.employee_id or rbac.can(ctx, "recruit.schedule")):
            raise NotFound("Interview not found")
        if r[2] != "scheduled":
            raise Conflict(f"This interview is {r[2]}; feedback can be recorded once, for a scheduled interview.")
        if r[1] > clock.now():
            raise Invalid("Feedback can be recorded after the interview has taken place.")
        await s.execute(text("update hr.interviews set rating=:r, feedback=:f, status='completed' where id=:i"), {"r": rating, "f": feedback[:300], "i": interview_id})
        s.add(_audit(ctx, "recruit.interview_feedback", app_ref(r[3]), {"interview_id": interview_id, "rating": rating}))
    return {"interview_id": interview_id, "status": "completed", "rating": rating}


async def my_interviews(ctx: HRRequestContext) -> list[dict]:
    """Interviews the caller conducts, upcoming and needing feedback. References only: the application page shows the candidate."""
    _scope(ctx)  # HR or a hiring manager; other roles conduct no interviews
    now = clock.now()  # the same clock interviews are booked and checked with, not the database's or the browser's
    async with db.session() as s:
        rows = (await s.execute(text("select i.id, i.application_id, v.code, v.title, i.scheduled_at, i.mode, i.status from hr.interviews i "
                                     "join hr.applications a on a.id=i.application_id join hr.job_vacancies v on v.id=a.vacancy_id "
                                     "where i.interviewer_id=:me and (i.status='scheduled' or i.scheduled_at > :since) "
                                     "order by i.scheduled_at"), {"me": ctx.employee_id, "since": now - timedelta(days=30)})).all()
    return [{"id": r[0], "application_ref": app_ref(r[1]), "vacancy": r[2], "vacancy_title": r[3], "scheduled_at": r[4].isoformat(), "mode": r[5], "status": r[6],
             "feedback_due": r[6] == "scheduled" and r[4] <= now} for r in rows]
