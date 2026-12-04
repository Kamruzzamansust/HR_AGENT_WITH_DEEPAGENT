"""The public careers page: open vacancies, and applications from anyone, which reach HR only after the applicant confirms their email.

Off unless CAREERS_ENABLED. Protections, because the form is open to strangers (plan section 15): a rate limit per address (router), a hidden
field that only bots fill in, the same CV checks as HR uploads (type from the bytes, size, stored encrypted), a privacy notice the applicant
must accept, and email confirmation: an unconfirmed application is held apart (`hr.career_applications`) and deleted with its CV after
CAREERS_CONFIRM_HOURS. Every answer to an apply looks the same, so the form does not reveal who has already applied.

The confirmation link is `<id>.<HMAC(secret, id, nonce)>`, like the interview link.
"""
import asyncio
import base64
import hashlib
import hmac
import logging
import secrets
from datetime import timedelta

from sqlalchemy import text

from hr_agent.core import clock, db, mail, storage
from hr_agent.core.config import settings
from hr_agent.core.errors import Conflict, Invalid, NotFound, Unavailable
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.recruitment import ats
from hr_agent.modules.recruitment.service import COMPANY, app_ref

log = logging.getLogger(__name__)
CONSENT_VERSION = "v1"
ACCEPTED = {"status": "check_email",
            "message": "Thank you. If the details are complete, we have sent you an email: open the link in it to confirm your application."}


def _enabled() -> None:
    if not settings.CAREERS_ENABLED:
        raise Unavailable("The careers page is not open.")


def _mac(row_id: int, nonce: str) -> str:
    if not settings.JWT_SECRET:
        raise Unavailable("The server has no signing secret configured.")
    digest = hmac.new(settings.JWT_SECRET.encode(), f"career:{row_id}:{nonce}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def link_for(row_id: int, nonce: str) -> str:
    return f"{settings.INTERVIEW_BASE_URL.rstrip('/')}/careers/confirm/{row_id}.{_mac(row_id, nonce)}"


async def vacancies() -> list[dict]:
    """Open vacancies, without pay or anything internal."""
    _enabled()
    async with db.session() as s:
        rows = (await s.execute(text("select v.code, v.title, d.name, v.openings, v.required_skills, v.min_experience_years, v.opened_on from hr.job_vacancies v "
                                     "join hr.departments d on d.id=v.department_id where v.status='open' order by v.opened_on desc, v.code"))).all()
    return [{"code": r[0], "title": r[1], "department": r[2], "openings": r[3], "required_skills": r[4] or [], "min_experience_years": r[5],
             "opened_on": r[6].isoformat()} for r in rows]


async def apply(data: dict, cv: bytes) -> dict:
    """Hold an application and email a confirmation link. Bots (the hidden field) and repeats get the same answer and nothing is stored."""
    _enabled()
    if data.get("website"):  # the hidden field: people never see it, form-filling bots do
        log.info("careers: hidden field filled, application dropped")
        return ACCEPTED
    if not data.get("consent"):
        raise Invalid("Please accept the privacy notice to apply.")
    ext = ats.check_cv(cv)
    email = data["email"].strip().lower()
    async with db.session() as s:
        vac = (await s.execute(text("select id from hr.job_vacancies where code=:c and status='open'"), {"c": data["vacancy_code"].upper()})).scalar()
        if vac is None:
            raise NotFound("This vacancy is not open.")
        repeat = (await s.execute(text(
            "select 1 from hr.career_applications where lower(email)=:e and vacancy_id=:v and (status='confirmed' or created_at > :cut) "
            "union all select 1 from hr.applications a join hr.candidates c on c.id=a.candidate_id where lower(c.email)=:e and a.vacancy_id=:v limit 1"),
            {"e": email, "v": vac, "cut": clock.now() - timedelta(hours=settings.CAREERS_CONFIRM_HOURS)})).first()
    if repeat:
        return ACCEPTED  # same answer: the form does not tell anyone who has applied
    key = storage.put("cvs", cv)
    try:
        async with db.session() as s, s.begin():
            rid = (await s.execute(text(
                "insert into hr.career_applications (vacancy_id, full_name, email, phone, cv_file, consent_version, link_nonce, status, created_at) "
                "values (:v,:n,:e,:p,:f,:c,:nonce,'pending',:now) returning id"),
                {"v": vac, "n": data["full_name"].strip(), "e": email, "p": data["phone"].strip(), "f": f"storage:{key}.{ext}", "c": CONSENT_VERSION,
                 "nonce": secrets.token_hex(8), "now": clock.now()})).scalar_one()
    except Exception:
        storage.delete(key)
        raise
    from hr_agent.modules.recruitment.tasks import send_career_confirmation_task  # here: tasks imports the recruitment modules
    send_career_confirmation_task.delay(rid)
    return ACCEPTED


def confirmation_text(name: str, title: str, link: str) -> tuple[str, str]:
    return (f"Please confirm your application for {title}", f"""Dear {name},

Thank you for applying for the {title} position at {COMPANY}.

Please confirm your application by opening this link within {settings.CAREERS_CONFIRM_HOURS} hours:
{link}

If you did not apply, ignore this email: the application and your CV will be deleted automatically.

{COMPANY} HR team
""")


async def send_confirmation(row_id: int) -> None:
    """Runs in the Celery worker. Only for a pending application; the address is read here, never logged."""
    async with db.session() as s:
        r = (await s.execute(text("select c.status, c.email, c.full_name, c.link_nonce, v.title from hr.career_applications c "
                                  "join hr.job_vacancies v on v.id=c.vacancy_id where c.id=:i"), {"i": row_id})).first()
    if r is None:
        raise LookupError("career application not committed yet")  # retried by the task
    if r[0] != "pending":
        return
    subject, body = confirmation_text(r[2], r[4], link_for(row_id, r[3]))
    await asyncio.to_thread(mail.send, r[1], subject, body)


async def confirm(code: str) -> dict:
    """The applicant opened their link: the application becomes a candidate and an application HR sees. Idempotent."""
    _enabled()
    try:
        rid_text, mac = code.split(".", 1)
        rid = int(rid_text)
    except ValueError:
        raise NotFound("This confirmation link is not valid.") from None
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select c.status, c.link_nonce, c.created_at, c.vacancy_id, c.full_name, c.email, c.phone, c.cv_file, v.title, v.status "
                                  "from hr.career_applications c join hr.job_vacancies v on v.id=c.vacancy_id where c.id=:i for update of c"), {"i": rid})).first()
        if not r or not hmac.compare_digest(mac, _mac(rid, r[1])):
            raise NotFound("This confirmation link is not valid.")
        if r[0] == "confirmed":
            return {"state": "confirmed", "vacancy_title": r[8]}
        if r[2] < clock.now() - timedelta(hours=settings.CAREERS_CONFIRM_HOURS):
            raise Conflict("This link has expired. Please apply again.")
        if r[9] != "open":
            raise Conflict("This vacancy has closed in the meantime.")
        try:
            aid, _ = await ats.insert_application(s, r[3], {"full_name": r[4], "email": r[5], "phone": r[6], "source": "website"}, r[7])
        except Conflict:
            return {"state": "confirmed", "vacancy_title": r[8]}  # already an applicant (e.g. added by HR meanwhile): nothing more to do
        await s.execute(text("update hr.career_applications set status='confirmed', confirmed_at=:n, application_id=:a where id=:i"),
                        {"n": clock.now(), "a": aid, "i": rid})
        s.add(AuditEvent(actor_id=None, role="candidate", action="careers.apply", target=app_ref(aid), status="ok", meta={"consent": CONSENT_VERSION}))
    return {"state": "confirmed", "vacancy_title": r[8]}


async def purge_unconfirmed() -> int:
    """Delete applications that were never confirmed, and their CV files (Celery Beat)."""
    async with db.session() as s, s.begin():
        gone = (await s.execute(text("delete from hr.career_applications where status='pending' and created_at < :cut returning cv_file"),
                                {"cut": clock.now() - timedelta(hours=settings.CAREERS_CONFIRM_HOURS)})).scalars().all()
    for f in gone:
        storage.delete(f.removeprefix("storage:").rsplit(".", 1)[0])
    return len(gone)
