"""AI voice interviews: invitation (HR), the personal link and join (candidate, no login), transcript (HR).

The link is `<interview id>.<HMAC(secret, id, nonce)>`: unguessable, nothing secret is stored, and the reminder or a resend can rebuild it.
The candidate's email address is read here, in code, and only handed to the mail sender. The assistant and its model never see it.
"""
import asyncio
import base64
import hashlib
import hmac
import json
import logging
import secrets
from datetime import datetime, timedelta

from livekit import api
from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, mail, rbac
from hr_agent.core.config import settings
from hr_agent.core.errors import Conflict, Invalid, NotFound, Unavailable
from hr_agent.modules.audit import service as audit
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.recruitment import service as recruitment

log = logging.getLogger(__name__)
AGENT_NAME = "ai-interviewer"  # the interview worker; the HR voice worker has another name, so a candidate room never reaches HR tools
CONSENT_VERSION = "v1"
OPENS_BEFORE = timedelta(minutes=10)
CLOSES_AFTER = timedelta(minutes=15)
BUSY_STATUSES = ("invited", "in_progress")
REMIND_BEFORE = timedelta(hours=24)  # the reminder goes out once, about a day before the start


def _mac(interview_id: int, nonce: str) -> str:
    if not settings.JWT_SECRET:
        raise Unavailable("The server has no signing secret configured.")
    digest = hmac.new(settings.JWT_SECRET.encode(), f"ai-interview:{interview_id}:{nonce}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def make_code(interview_id: int, nonce: str) -> str:
    return f"{interview_id}.{_mac(interview_id, nonce)}"


def link_for(interview_id: int, nonce: str) -> str:
    return f"{settings.INTERVIEW_BASE_URL.rstrip('/')}/interview/{make_code(interview_id, nonce)}"


# The same fixed questions in Bangla, word for word what the interviewer reads in a Bangla interview. Skill names stay as the vacancy spells them.
# shortcut: drafted with the English templates, not yet checked by a Bangla-speaking HR person; have HR review and correct them before real candidates.
_BN = {
    "experience": "{s} নিয়ে আপনার অভিজ্ঞতা এবং কাজে আপনি এটি কীভাবে ব্যবহার করেছেন, তা বলুন।",
    "problem": "এমন একটি সময়ের কথা বলুন, যখন {s} ব্যবহার করে আপনাকে একটি কঠিন সমস্যার সমাধান করতে হয়েছিল। আপনি কী করেছিলেন, আর ফলাফল কী হয়েছিল?",
    "relevant": "এই পদের সঙ্গে সবচেয়ে বেশি সম্পর্কিত যে কাজগুলো আপনি করেছেন, সেগুলো সম্পর্কে বলুন।",
    "problem_any": "কাজের সময় আপনি একটি কঠিন সমস্যার সমাধান করেছিলেন, এমন একটি ঘটনার কথা বলুন। আপনি কী করেছিলেন, আর ফলাফল কী হয়েছিল?",
}


def build_questions(skills: list[str]) -> list[dict]:
    """Fixed, job-related questions from the vacancy's required skills: the same for every candidate of the vacancy, no model involved.
    Each has its English `text` and Bangla `text_bn`.
    shortcut: no hiring-manager approval screen yet; HR sees the questions in the transcript. Add the approval step before real candidates."""
    skills = [str(s).strip() for s in skills if str(s).strip()]
    qs = [(f"Please describe your experience with {s} and how you have used it in your work.", _BN["experience"].format(s=s)) for s in skills[:3]]
    qs += [(f"Tell me about a time when you had to solve a difficult problem using {s}. What did you do, and what was the result?", _BN["problem"].format(s=s))
           for s in skills[:2]]
    if not qs:
        qs = [("Please describe the work you have done that is most relevant to this role.", _BN["relevant"]),
              ("Tell me about a time you solved a difficult problem at work. What did you do, and what was the result?", _BN["problem_any"])]
    return [{"id": f"Q{i + 1}", "text": en, "text_bn": bn} for i, (en, bn) in enumerate(qs[:5])]


def languages(questions: list[dict]) -> list[str]:
    """The languages this interview can run in: Bangla needs the Bangla speech servers and a Bangla text for every question."""
    return [x for x in settings.interview_languages if x == "en" or all(q.get("text_bn") for q in questions)]


def _window(scheduled_at: datetime) -> tuple[datetime, datetime]:
    return scheduled_at - OPENS_BEFORE, scheduled_at + CLOSES_AFTER


# ---- HR: invitation ------------------------------------------------------------------------
def _enqueue(interview_id: int) -> None:
    from hr_agent.modules.interviews.tasks import send_invite_task
    send_invite_task.delay(interview_id)


async def invite(ctx: HRRequestContext, application_ref: str, start: datetime) -> dict:
    rbac.authorize(ctx, "recruit.schedule")
    start = clock.local(start).replace(second=0, microsecond=0)  # a typed time is company time
    app_id = recruitment.parse_ref(application_ref)
    minutes = settings.AI_INTERVIEW_MINUTES
    span = timedelta(minutes=max(minutes, 60))
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select a.status, v.required_skills, c.email from hr.applications a join hr.job_vacancies v on v.id=a.vacancy_id "
                                  "join hr.candidates c on c.id=a.candidate_id where a.id=:i for update of a"), {"i": app_id})).first()
        if not r:
            raise NotFound("Application not found")
        if r[0] not in ("shortlisted", "interview"):
            raise Invalid(f"Only shortlisted applicants can be invited (this one is '{r[0]}').")
        if not r[2]:
            raise Invalid("This candidate has no email address on file.")
        if not mail.configured():
            raise Unavailable("Outgoing mail is not configured, so no invitation can be sent.")
        if start.date() <= clock.today():
            raise Invalid("The interview must be on a future date.")
        holiday = (await s.execute(text("select 1 from hr.holidays where holiday_date=:d"), {"d": start.date()})).first()
        if start.weekday() in clock.WEEKLY_OFF or holiday:
            raise Invalid("That day is a weekly or public holiday.")
        if not recruitment.INTERVIEW_HOURS[0] <= start.time() <= recruitment.INTERVIEW_HOURS[1]:
            raise Invalid("Interviews start between 09:00 and 17:00.")
        busy = (await s.execute(text("select application_id, count(*) over () from hr.ai_interviews where status in ('invited','in_progress') "
                                     "and scheduled_at > :lo and scheduled_at < :hi"), {"lo": start - span, "hi": start + span})).all()
        if any(b[0] == app_id for b in busy):
            raise Conflict("This candidate already has an AI interview within an hour of that time.")
        if len(busy) >= settings.AI_INTERVIEW_MAX_CONCURRENT:
            raise Conflict("Too many AI interviews are booked around that time. Pick another slot.")
        nonce = secrets.token_hex(8)
        iid = (await s.execute(text(
            "insert into hr.ai_interviews (application_id, scheduled_at, duration_minutes, status, link_nonce, questions, invite_status, invite_attempts, created_by_id, created_at) "
            "values (:a,:t,:m,'invited',:n,cast(:q as json),'queued',0,:c,:now) returning id"),
            {"a": app_id, "t": start, "m": minutes, "n": nonce, "q": json.dumps(build_questions(r[1] or [])), "c": ctx.employee_id, "now": clock.now()})).scalar_one()
        await s.execute(text("update hr.applications set status='interview' where id=:i and status='shortlisted'"), {"i": app_id})
    await audit.record(ctx, "interview.invite", target=recruitment.app_ref(app_id), meta={"interview_id": iid, "at": start.isoformat()})
    try:
        await asyncio.to_thread(_enqueue, iid)
    except Exception as exc:  # broker down: do not leave an invitation that will never be sent
        async with db.session() as s, s.begin():
            await s.execute(text("update hr.ai_interviews set invite_status='failed' where id=:i"), {"i": iid})
        raise Unavailable("The mail queue is unavailable; the invitation was not sent.") from exc
    return {"interview_id": iid, "application_ref": recruitment.app_ref(app_id), "scheduled_at": start.isoformat(), "minutes": minutes,
            "note": "Invitation email queued. The personal link goes only to the candidate."}


def invitation_text(title: str, name: str, when: datetime, link: str, minutes: int) -> tuple[str, str]:
    subject = f"Your AI interview for {title}"
    body = f"""Dear {name},

Thank you for applying for the {title} position at Meghna Digital Ltd. We would like to invite you to a short interview.

When: {when:%A, %d %B %Y} at {when:%H:%M} (Bangladesh time, Asia/Dhaka)
How long: {minutes} minutes
Where: your personal link, open it a few minutes before the start:
{link}

How it works
- You speak with an AI interviewer, using the microphone of your laptop or phone. No camera is needed. You choose English or Bangla when you join.
- You need a quiet place and a recent browser (Chrome, Edge, Firefox or Safari). Allow the microphone when the browser asks.
- The interviewer asks a fixed set of questions about the role. It does not make any decision: a person from our HR team reviews the interview and contacts you about next steps.

Your data
- Your voice is converted to text while you speak. We store that text (the transcript) for HR review. We do not store audio.
- You can ask us to delete the transcript, or ask for a person to interview you instead, by replying to this email.
- Please do not share your personal link with anyone. Please do not say card numbers, passwords or ID numbers during the interview.

If you need to change the time, or need any adjustment to take part, reply to this email.

Meghna Digital Ltd. HR team
"""
    return subject, body


async def send_invite(interview_id: int) -> None:
    """Runs in the Celery worker. Idempotent: a message delivered twice sends one email."""
    async with db.session() as s:
        r = (await s.execute(text(
            "select i.invite_status, i.scheduled_at, i.duration_minutes, i.link_nonce, c.email, c.full_name, v.title, i.status from hr.ai_interviews i "
            "join hr.applications a on a.id=i.application_id join hr.candidates c on c.id=a.candidate_id join hr.job_vacancies v on v.id=a.vacancy_id where i.id=:i"),
            {"i": interview_id})).first()
    if not r or r[0] == "sent" or r[7] != "invited":
        return
    subject, body = invitation_text(r[6], r[5], r[1], link_for(interview_id, r[3]), r[2])
    try:
        await asyncio.to_thread(mail.send, r[4], subject, body)
    except Exception as exc:
        async with db.session() as s, s.begin():
            await s.execute(text("update hr.ai_interviews set invite_status='failed', invite_attempts=invite_attempts+1 where id=:i"), {"i": interview_id})
        log.warning("interview invitation %s not sent: %s", interview_id, type(exc).__name__)  # no address, no body in the log
        raise
    async with db.session() as s, s.begin():
        await s.execute(text("update hr.ai_interviews set invite_status='sent', invite_attempts=invite_attempts+1 where id=:i"), {"i": interview_id})


# ---- reminders and no-shows (Celery Beat) ---------------------------------------------------------
def reminder_text(title: str, name: str, when: datetime, link: str, minutes: int) -> tuple[str, str]:
    return (f"Reminder: your AI interview for {title}", f"""Dear {name},

This is a reminder of your AI interview for the {title} position at Meghna Digital Ltd.

When: {when:%A, %d %B %Y} at {when:%H:%M} (Bangladesh time, Asia/Dhaka)
How long: {minutes} minutes
Your personal link (it opens 10 minutes before the start):
{link}

If you can no longer take part, or need another time, reply to this email.

Meghna Digital Ltd. HR team
""")


async def send_reminders() -> int:
    """Email every invited candidate whose interview starts within REMIND_BEFORE, once. Returns how many were sent."""
    now = clock.now()
    async with db.session() as s:
        due = (await s.execute(text(
            "select i.id, i.scheduled_at, i.duration_minutes, i.link_nonce, c.email, c.full_name, v.title from hr.ai_interviews i "
            "join hr.applications a on a.id=i.application_id join hr.candidates c on c.id=a.candidate_id join hr.job_vacancies v on v.id=a.vacancy_id "
            "where i.status='invited' and i.invite_status='sent' and i.reminder_sent_at is null and i.scheduled_at > :now and i.scheduled_at <= :soon"),
            {"now": now, "soon": now + REMIND_BEFORE})).all()
    sent = 0
    for iid, when, minutes, nonce, email, name, title in due:
        async with db.session() as s, s.begin():  # claim first: two beat runs never send the same reminder twice
            if not (await s.execute(text("update hr.ai_interviews set reminder_sent_at=:n where id=:i and reminder_sent_at is null"), {"n": clock.now(), "i": iid})).rowcount:
                continue
        subject, body = reminder_text(title, name, clock.local(when), link_for(iid, nonce), minutes)
        try:
            await asyncio.to_thread(mail.send, email, subject, body)
            sent += 1
        except Exception as exc:  # give it back to the next run
            async with db.session() as s, s.begin():
                await s.execute(text("update hr.ai_interviews set reminder_sent_at=null where id=:i"), {"i": iid})
            log.warning("interview reminder %s not sent: %s", iid, type(exc).__name__)
    return sent


async def mark_no_shows() -> int:
    """An invitation whose link window has closed without the candidate joining becomes a no-show; the HR person who sent it is told."""
    async with db.session() as s, s.begin():
        gone = (await s.execute(text(
            "update hr.ai_interviews set status='no_show', end_reason='no_show', ended_at=:now where status='invited' and scheduled_at < :cut "
            "returning id, application_id, created_by_id"), {"now": clock.now(), "cut": clock.now() - CLOSES_AFTER})).all()
        for iid, app_id, hr_id in gone:
            await notifications.notify(s, hr_id, "interview", "AI interview: no-show", f"The candidate for {recruitment.app_ref(app_id)} did not join the AI interview.",
                                       ref=recruitment.app_ref(app_id))
    return len(gone)


# ---- candidate: the personal link ------------------------------------------------------------
async def _by_code(code: str):
    try:
        iid_text, mac = code.split(".", 1)
        iid = int(iid_text)
    except ValueError:
        raise NotFound("This interview link is not valid.") from None
    async with db.session() as s:
        r = (await s.execute(text("select i.id, i.scheduled_at, i.duration_minutes, i.status, i.link_nonce, i.room_name, i.started_at, v.title, i.questions, i.language from hr.ai_interviews i "
                                  "join hr.applications a on a.id=i.application_id join hr.job_vacancies v on v.id=a.vacancy_id where i.id=:i"), {"i": iid})).first()
    if not r or not hmac.compare_digest(mac, _mac(iid, r[4])):
        raise NotFound("This interview link is not valid.")  # the same answer for an unknown id and a wrong code
    return r


def _state(r, now: datetime) -> str:
    opens, closes = _window(r[1])
    if r[3] in ("completed", "no_show", "cancelled", "failed"):
        return "done"
    if r[3] == "in_progress" and r[6]:
        return "open" if now <= r[6] + timedelta(minutes=r[2] + 2) else "closed"  # a running interview can be rejoined only while it lasts
    if now < opens:
        return "early"
    return "open" if now <= closes else "closed"


async def info(code: str) -> dict:
    r = await _by_code(code)
    langs = [r[9]] if r[9] else languages(r[8])  # once chosen, the language stays for the interview
    return {"state": _state(r, clock.now()), "vacancy_title": r[7], "scheduled_at": r[1].isoformat(), "opens_at": _window(r[1])[0].isoformat(), "minutes": r[2],
            "languages": langs}


async def join(code: str, consent: bool, language: str = "en") -> dict:
    if not consent:
        raise Invalid("Please accept the notice before joining.")
    r = await _by_code(code)
    if not r[9] and language not in languages(r[8]):
        raise Invalid("This interview is not available in that language.")
    now = clock.now()
    if _state(r, now) != "open":
        raise Conflict("This interview is not open right now.")
    iid = r[0]
    async with db.session() as s, s.begin():
        row = (await s.execute(text("select status, room_name, started_at, language from hr.ai_interviews where id=:i for update"), {"i": iid})).first()
        if row[0] == "invited":
            active = (await s.execute(text("select count(*) from hr.ai_interviews where status='in_progress' and started_at > :t"),
                                      {"t": now - timedelta(minutes=settings.AI_INTERVIEW_MINUTES + 3)})).scalar_one()
            if active >= settings.AI_INTERVIEW_MAX_CONCURRENT:
                raise Unavailable("The interviewer is busy right now. Please try again in a few minutes.")
            room = f"ai-interview-{iid}-{secrets.token_hex(4)}"
            await s.execute(text("update hr.ai_interviews set status='in_progress', room_name=:r, started_at=:n, consent_at=:n, consent_version=:v, language=:l where id=:i"),
                            {"r": room, "n": now, "v": CONSENT_VERSION, "l": language, "i": iid})
            started = now
        else:
            room, started, language = row[1], row[2], row[3] or "en"  # a reconnect keeps the language chosen on the first join
    left = max(int((started + timedelta(minutes=r[2]) - now).total_seconds()), 0)
    if not (settings.LIVEKIT_API_KEY and settings.LIVEKIT_API_SECRET):
        raise Unavailable("Interviews are not available right now.")
    token = (api.AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
             .with_identity(f"cand-{iid}")  # not a name or an email; the HR voice worker never accepts this form
             .with_ttl(timedelta(minutes=r[2] + 5))
             .with_grants(api.VideoGrants(room_join=True, room=room, can_publish=True, can_subscribe=True, can_publish_data=False, can_publish_sources=["microphone"]))
             .with_room_config(api.RoomConfiguration(agents=[api.RoomAgentDispatch(agent_name=AGENT_NAME, metadata=json.dumps({"interview_id": iid}))]))
             .to_jwt())
    return {"url": settings.LIVEKIT_URL, "token": token, "room": room, "minutes": r[2], "seconds_left": left, "language": language}


# ---- the interview worker --------------------------------------------------------------------
async def load_for_agent(interview_id: int) -> dict | None:
    async with db.session() as s:
        r = (await s.execute(text("select i.status, i.duration_minutes, i.questions, i.started_at, v.title, i.language from hr.ai_interviews i "
                                  "join hr.applications a on a.id=i.application_id join hr.job_vacancies v on v.id=a.vacancy_id where i.id=:i"), {"i": interview_id})).first()
    return {"status": r[0], "minutes": r[1], "questions": r[2], "started_at": r[3], "title": r[4], "language": r[5] or "en"} if r else None


async def add_turn(interview_id: int, seq: int, speaker: str, text_: str, question_id: str | None, offset_ms: int) -> None:
    async with db.session() as s, s.begin():
        await s.execute(text("insert into hr.ai_interview_turns (interview_id, seq, speaker, question_id, text, offset_ms) values (:i,:s,:p,:q,:t,:o)"),
                        {"i": interview_id, "s": seq, "p": speaker, "q": question_id, "t": text_[:4000], "o": offset_ms})


async def finish(interview_id: int, reason: str, had_answers: bool) -> None:
    status = "completed" if had_answers else "failed"
    async with db.session() as s, s.begin():
        await s.execute(text("update hr.ai_interviews set status=:st, end_reason=:r, ended_at=:n where id=:i and status='in_progress'"),
                        {"st": status, "r": reason, "n": clock.now(), "i": interview_id})


# ---- HR: read the transcript ---------------------------------------------------------------
async def transcript(ctx: HRRequestContext, interview_id: int) -> dict:
    rbac.authorize(ctx, "recruit.read_all")
    async with db.session() as s:
        r = (await s.execute(text("select application_id, status, end_reason, scheduled_at, consent_at from hr.ai_interviews where id=:i"), {"i": interview_id})).first()
        if not r:
            raise NotFound("Interview not found")
        turns = (await s.execute(text("select seq, speaker, question_id, text, offset_ms from hr.ai_interview_turns where interview_id=:i order by seq"), {"i": interview_id})).all()
    await audit.record(ctx, "interview.transcript_view", target=f"interview:{interview_id}")
    return {"interview_id": interview_id, "application_ref": recruitment.app_ref(r[0]), "status": r[1], "end_reason": r[2], "scheduled_at": r[3].isoformat(),
            "consent_at": r[4].isoformat() if r[4] else None,
            "turns": [{"seq": t[0], "speaker": t[1], "question_id": t[2], "text": t[3], "offset_ms": t[4]} for t in turns]}

