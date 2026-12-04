"""Job offers: terms approved by the HR manager, the letter emailed to the candidate, their answer through a personal link, and the hire.

Flow: HR proposes an offer with its terms (recruitment.propose_decision) -> the HR manager approves -> `create_on_approval` writes the offer
and its letter -> a Celery task emails it -> the candidate accepts or declines on /offer/<code> -> HR turns an accepted offer into an
employee record (`hire`), in one transaction with the first salary entry.

The link is `<offer id>.<HMAC(secret, id, nonce)>` (like the interview link): nothing secret is stored, and the stored letter has no link in it.
Candidate names and addresses are read here, in code, and only handed to the mail sender; the assistant never sees them or the pay.
"""
import asyncio
import base64
import hashlib
import hmac
import logging
import secrets
from datetime import date, timedelta
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, mail, rbac
from hr_agent.core.config import settings
from hr_agent.core.errors import Conflict, Invalid, NotFound, Unavailable
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.employees import directory
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import policy, rules
from hr_agent.modules.recruitment.service import COMPANY

log = logging.getLogger(__name__)
RESPOND_DAYS = 7  # the candidate has this many days to answer
MAX_PROBATION_MONTHS = 6
LINK_PLACEHOLDER = "[your personal link, in the email]"
_env: Environment | None = None


def add_months(d: date, months: int) -> date:
    """The same day `months` later (the last day of the month when that day does not exist, e.g. 31 January + 1 month)."""
    y, m = divmod(d.month - 1 + months, 12)
    y, m = d.year + y, m + 1
    nxt = date(y + (m == 12), m % 12 + 1, 1)
    return date(y, m, min(d.day, (nxt - timedelta(days=1)).day))


def _ref(i: int) -> str:
    return f"APP-{i:04d}"


def _mac(offer_id: int, nonce: str) -> str:
    if not settings.JWT_SECRET:
        raise Unavailable("The server has no signing secret configured.")
    digest = hmac.new(settings.JWT_SECRET.encode(), f"offer:{offer_id}:{nonce}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def make_code(offer_id: int, nonce: str) -> str:
    return f"{offer_id}.{_mac(offer_id, nonce)}"


def link_for(offer_id: int, nonce: str) -> str:
    return f"{settings.INTERVIEW_BASE_URL.rstrip('/')}/offer/{make_code(offer_id, nonce)}"


def _template():
    global _env
    if _env is None:
        _env = Environment(loader=FileSystemLoader(Path(settings.COMPANY_CONTEXT_DIR) / "templates"), undefined=StrictUndefined, autoescape=False)
    return _env


def _render(**values) -> tuple[str, str]:
    """(subject, body) from company_context/templates/offer_letter.txt.j2: HR edits the wording there, not in code."""
    first, _, body = _template().get_template("offer_letter.txt.j2").render(**values).partition("\n")
    return first.removeprefix("Subject:").strip(), body.lstrip("\n")


def _subject(**values) -> str:
    """Only the template's first line (the subject), so the email can be sent without the letter's other values."""
    env = _template()
    source = env.loader.get_source(env, "offer_letter.txt.j2")[0]
    return env.from_string(source.partition("\n")[0]).render(**values).removeprefix("Subject:").strip()


# ---- proposing: the terms ------------------------------------------------------------------------
async def check_terms(s: AsyncSession, app_id: int, terms: dict | None) -> dict:
    """Validate an offer's terms before it goes to the HR manager. Returns them in the form stored in the approval payload."""
    if not terms:
        raise Invalid("An offer needs its terms (designation, monthly gross salary, start date, probation). Propose it from the application page.")
    r = (await s.execute(text("select v.department_id from hr.applications a join hr.job_vacancies v on v.id=a.vacancy_id where a.id=:i"), {"i": app_id})).first()
    d = (await s.execute(text("select title, department_id, gross_min, gross_max from hr.designations where id=:i"), {"i": terms["designation_id"]})).first()
    if not r or not d:
        raise Invalid("Unknown designation.")
    if d[1] is not None and d[1] != r[0]:
        raise Invalid("That designation belongs to another department than the vacancy.")
    gross, start, months = int(terms["monthly_gross"]), terms["start_date"], int(terms["probation_months"])
    if not d[2] <= gross <= d[3]:
        raise Invalid(f"The salary must be within the designation's band (BDT {d[2]:,} to {d[3]:,}).")
    if start <= clock.today() + timedelta(days=RESPOND_DAYS):
        raise Invalid(f"The start date must be after the {RESPOND_DAYS}-day answer period.")
    holiday = (await s.execute(text("select 1 from hr.holidays where holiday_date=:d"), {"d": start})).first()
    if start.weekday() in clock.WEEKLY_OFF or holiday:
        raise Invalid("The start date is a weekly or public holiday.")
    if not 0 <= months <= MAX_PROBATION_MONTHS:
        raise Invalid(f"Probation must be 0 to {MAX_PROBATION_MONTHS} months.")
    return {"designation_id": terms["designation_id"], "monthly_gross": gross, "start_date": start.isoformat(), "probation_months": months}


async def describe_terms(s: AsyncSession, terms: dict) -> dict:
    """The terms as the approver reads them (designation title and band)."""
    d = (await s.execute(text("select title, gross_min, gross_max from hr.designations where id=:i"), {"i": terms["designation_id"]})).first()
    return {"designation": d[0] if d else "?", "monthly_gross": terms["monthly_gross"], "band": f"{d[1]:,} to {d[2]:,}" if d else "?",
            "start_date": terms["start_date"], "probation_months": terms["probation_months"]}


# ---- approval: the offer and its letter -----------------------------------------------------------
async def create_on_approval(s: AsyncSession, app_id: int, terms: dict, approval_id: int) -> int:
    """Called by the approval handler, in its transaction: writes the offer with its letter and queues the email."""
    r = (await s.execute(text(
        "select c.full_name, v.title, d.title, dep.name, m.full_name from hr.applications a join hr.candidates c on c.id=a.candidate_id "
        "join hr.job_vacancies v on v.id=a.vacancy_id join hr.designations d on d.id=:dg join hr.departments dep on dep.id=v.department_id "
        "join hr.employees m on m.id=v.hiring_manager_id where a.id=:i"), {"i": app_id, "dg": terms["designation_id"]})).first()
    start, respond_by = date.fromisoformat(terms["start_date"]), clock.today() + timedelta(days=RESPOND_DAYS)
    _, letter = _render(company=COMPANY, name=r[0], title=r[1], designation=r[2], department=r[3], manager=r[4],
                        start_date=f"{start:%A, %d %B %Y}", monthly_gross=f"{terms['monthly_gross']:,}", probation_months=terms["probation_months"],
                        respond_by=f"{respond_by:%A, %d %B %Y}", link=LINK_PLACEHOLDER)
    oid = (await s.execute(text(
        "insert into hr.offers (application_id, designation_id, monthly_gross, start_date, probation_months, respond_by, status, letter, link_nonce, approval_id, "
        "send_attempts, created_at) values (:a,:d,:g,:s,:p,:r,'approved',:l,:n,:ap,0,:now) returning id"),
        {"a": app_id, "d": terms["designation_id"], "g": terms["monthly_gross"], "s": start, "p": terms["probation_months"], "r": respond_by,
         "l": letter, "n": secrets.token_hex(8), "ap": approval_id, "now": clock.now()})).scalar_one()
    from hr_agent.modules.recruitment.tasks import send_offer_task  # here: tasks imports this module
    send_offer_task.apply_async((oid,), countdown=5)  # after this transaction commits; the task retries if the row is not visible yet
    return oid


async def send(offer_id: int) -> None:
    """Runs in the Celery worker. Idempotent: a message delivered twice sends one email."""
    async with db.session() as s:
        r = (await s.execute(text(
            "select o.status, o.letter, o.link_nonce, c.email, v.title, d.title, c.full_name from hr.offers o join hr.applications a on a.id=o.application_id "
            "join hr.candidates c on c.id=a.candidate_id join hr.job_vacancies v on v.id=a.vacancy_id join hr.designations d on d.id=o.designation_id "
            "where o.id=:i"), {"i": offer_id})).first()
    if r is None:
        raise LookupError("offer not committed yet")  # retried by the task
    if r[0] != "approved":
        return
    subject = _subject(company=COMPANY, title=r[4], designation=r[5], name=r[6])
    try:
        await asyncio.to_thread(mail.send, r[3], subject, r[1].replace(LINK_PLACEHOLDER, link_for(offer_id, r[2])))
    except Exception:
        async with db.session() as s, s.begin():
            await s.execute(text("update hr.offers set send_attempts=send_attempts+1 where id=:i"), {"i": offer_id})
        log.warning("offer %s not sent", offer_id)  # no address, no body in the log
        raise
    async with db.session() as s, s.begin():
        await s.execute(text("update hr.offers set status='sent', sent_at=:n, send_attempts=send_attempts+1 where id=:i and status='approved'"),
                        {"n": clock.now(), "i": offer_id})


# ---- the candidate: personal link -----------------------------------------------------------------
async def _by_code(s: AsyncSession, code: str, lock: bool = False):
    try:
        oid_text, mac = code.split(".", 1)
        oid = int(oid_text)
    except ValueError:
        raise NotFound("This offer link is not valid.") from None
    r = (await s.execute(text(
        "select o.id, o.link_nonce, o.status, o.letter, o.respond_by, v.title, o.application_id, o.approval_id from hr.offers o "
        "join hr.applications a on a.id=o.application_id join hr.job_vacancies v on v.id=a.vacancy_id where o.id=:i" + (" for update of o" if lock else "")),
        {"i": oid})).first()
    if not r or not hmac.compare_digest(mac, _mac(oid, r[1])):
        raise NotFound("This offer link is not valid.")  # the same answer for an unknown id and a wrong code
    return r


def _state(status: str, respond_by: date) -> str:
    if status == "sent":
        return "open" if clock.today() <= respond_by else "expired"
    return {"accepted": "accepted", "hired": "accepted", "declined": "declined"}.get(status, "closed")  # approved (not sent yet) or withdrawn


async def info(code: str) -> dict:
    async with db.session() as s:
        r = await _by_code(s, code)
    state = _state(r[2], r[4])
    return {"state": state, "vacancy_title": r[5], "respond_by": r[4].isoformat(), "letter": r[3] if state != "closed" else ""}


async def respond(code: str, accept: bool) -> dict:
    """The candidate's answer. Final: a second answer is refused. HR (whoever proposed the offer) is told."""
    async with db.session() as s, s.begin():
        r = await _by_code(s, code, lock=True)
        state = _state(r[2], r[4])
        if state != "open":
            raise Conflict({"accepted": "You have already accepted this offer.", "declined": "You have already declined this offer.",
                            "expired": "The answer period for this offer has ended. Please reply to the offer email."}.get(state, "This offer is no longer open."))
        new = "accepted" if accept else "declined"
        await s.execute(text("update hr.offers set status=:st, responded_at=:n where id=:i"), {"st": new, "n": clock.now(), "i": r[0]})
        if not accept:
            await s.execute(text("update hr.applications set status='declined' where id=:i"), {"i": r[6]})
        hr = (await s.execute(text("select requested_by_id, approver_id from approval.requests where id=:i"), {"i": r[7]})).first()
        await notifications.notify_many(s, [hr[0], hr[1]] if hr else [], "recruitment", f"Offer {new}", f"The candidate for {_ref(r[6])} {new} the offer.", ref=_ref(r[6]))
        s.add(AuditEvent(actor_id=None, role="candidate", action=f"offer.{new}", target=_ref(r[6]), status="ok", meta={"offer_id": r[0]}))
    return {"state": new}


# ---- HR: view, withdraw, hire ------------------------------------------------------------------
async def for_application(s: AsyncSession, app_id: int) -> dict | None:
    """The latest offer of an application, for the application page (HR and the hiring manager; the caller authorises)."""
    r = (await s.execute(text(
        "select o.id, o.status, d.title, o.monthly_gross, o.start_date, o.probation_months, o.respond_by, o.sent_at, o.responded_at, e.code, o.letter "
        "from hr.offers o join hr.designations d on d.id=o.designation_id left join hr.employees e on e.id=o.employee_id where o.application_id=:i "
        "order by o.id desc limit 1"), {"i": app_id})).first()
    if not r:
        return None
    return {"offer_id": r[0], "status": r[1], "designation": r[2], "monthly_gross": r[3], "start_date": r[4].isoformat(), "probation_months": r[5],
            "respond_by": r[6].isoformat(), "sent_at": r[7].isoformat() if r[7] else None, "responded_at": r[8].isoformat() if r[8] else None,
            "employee_code": r[9], "letter": r[10]}


async def view(ctx: HRRequestContext, ref_id: int) -> dict | None:
    """The application's latest offer with its pay: HR only (like the vacancy's pay range)."""
    rbac.authorize(ctx, "recruit.manage")
    async with db.session() as s:
        return await for_application(s, ref_id)


async def withdraw(ctx: HRRequestContext, ref_id: int, reason: str) -> dict:
    """HR takes back an offer the candidate has not accepted. The application returns to where it was before the offer."""
    rbac.authorize(ctx, "recruit.manage")
    reason = (reason or "").strip()[:200]
    if len(reason) < 3:
        raise Invalid("A reason is required.")
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select o.id, o.status, q.payload->>'from_status' from hr.offers o join approval.requests q on q.id=o.approval_id "
                                  "where o.application_id=:i and o.status in ('approved','sent') for update of o"), {"i": ref_id})).first()
        if not r:
            raise Conflict("There is no open offer to withdraw.")
        await s.execute(text("update hr.offers set status='withdrawn' where id=:i"), {"i": r[0]})
        await s.execute(text("update hr.applications set status=:st where id=:i"), {"st": r[2] or "interview", "i": ref_id})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="offer.withdraw", target=_ref(ref_id), status="ok", meta={"offer_id": r[0], "reason": reason}))
    return {"application_ref": _ref(ref_id), "offer_status": "withdrawn"}


async def hire(ctx: HRRequestContext, ref_id: int, data: dict) -> dict:
    """An accepted offer becomes an employee record, in one transaction: the record (status 'onboarding'), the first salary entry
    (the approved offer amount from the start date), the probation end, and the application marked 'hired'."""
    rbac.authorize(ctx, "employee.create")
    async with db.session() as s, s.begin():
        o = (await s.execute(text(
            "select o.id, o.designation_id, o.monthly_gross, o.start_date, o.probation_months, c.full_name, c.phone, dep.code, m.code "
            "from hr.offers o join hr.applications a on a.id=o.application_id join hr.candidates c on c.id=a.candidate_id "
            "join hr.job_vacancies v on v.id=a.vacancy_id join hr.departments dep on dep.id=v.department_id join hr.employees m on m.id=v.hiring_manager_id "
            "where o.application_id=:i and o.status='accepted' for update of o"), {"i": ref_id})).first()
        if not o:
            raise Conflict("Only an accepted offer can become an employee record.")
        created = await directory.insert(s, ctx, {**data, "full_name": o[5], "phone": data.get("phone") or o[6], "department_code": o[7],
                                                  "designation_id": o[1], "manager_code": o[8], "join_date": o[3]})
        eid = created["employee_id"]
        if o[4]:
            probation_end = add_months(o[3], o[4]) - timedelta(days=1)
            await s.execute(text("update hr.employees set probation_end=:p where id=:e"), {"p": probation_end, "e": eid})
        await s.execute(text("insert into hr.salary_history (employee_id, effective_date, old_gross, new_gross, reason) values (:e,:d,null,:g,:r)"),
                        {"e": eid, "d": o[3], "g": o[2], "r": f"hired (offer {o[0]}, approved by the HR manager)"})
        basic, house, medical, conveyance = rules.split_gross(o[2], (await policy.current(s))[1].salary_structure)  # the structure promotions and compliance checks read
        await s.execute(text("insert into hr.salary_structures (employee_id, basic, house_rent, medical, conveyance, gross, effective_from) values (:e,:b,:h,:m,:c,:g,:d)"),
                        {"e": eid, "b": basic, "h": house, "m": medical, "c": conveyance, "g": o[2], "d": o[3]})
        await s.execute(text("update hr.offers set status='hired', employee_id=:e where id=:i"), {"e": eid, "i": o[0]})
        await s.execute(text("update hr.applications set status='hired' where id=:i"), {"i": ref_id})
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="offer.hire", target=_ref(ref_id), status="ok", meta={"employee_code": created["employee_code"]}))
    return {"employee_code": created["employee_code"], "status": "onboarding", "warnings": created["warnings"], "next_step": created["next_step"]}
