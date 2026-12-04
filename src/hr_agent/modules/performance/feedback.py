"""Continuous feedback and 360 feedback (people only: the assistant has no tool that gives, requests or answers feedback).

Continuous: a short, attributed note from one colleague to another, recognition or a suggestion, seen by the receiver and their manager.
This is not the anonymous pulse feedback (`modules/feedback`, table hr.feedback), which never holds an employee id.

360: in an open review cycle, the manager who reviews a person asks up to MAX_360 colleagues about them. Each answers once (or declines):
strengths, what to improve, an optional 1-5 rating. The manager and HR read the answers with names. The person reads them without names,
only once the cycle has left 'open' (no more answers can arrive, so a new card can never be matched to the colleague who just answered)
and only from MIN_360_ANSWERS answers, so no single answer can be traced back.
"""
import random

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications

KINDS = ("recognition", "suggestion")
MAX_360 = 5
MIN_360_ANSWERS = 3


def _audit(ctx: HRRequestContext, action: str, target: str, meta: dict | None = None) -> AuditEvent:
    return AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=action, target=target, status="ok", meta=meta)


async def _current(s: AsyncSession, code: str) -> int:
    eid = (await s.execute(text("select id from hr.employees where code=:c and status in ('active','probation')"), {"c": (code or "").strip().upper()})).scalar()
    if not eid:
        raise NotFound("No current employee with that code.")
    return eid


# ---- continuous feedback -------------------------------------------------------------------------
async def give(ctx: HRRequestContext, receiver_code: str, kind: str, body: str) -> dict:
    rbac.authorize(ctx, "feedback.give")
    body = (body or "").strip()
    if kind not in KINDS or not 3 <= len(body) <= 500:
        raise Invalid("Choose recognition or suggestion, and write 3 to 500 characters.")
    async with db.session() as s, s.begin():
        rid = await _current(s, receiver_code)
        if rid == ctx.employee_id:
            raise Invalid("Feedback is for a colleague, not yourself.")
        fid = (await s.execute(text("insert into hr.continuous_feedback (giver_id, receiver_id, kind, text, created_at) values (:g,:r,:k,:t,:n) returning id"),
                               {"g": ctx.employee_id, "r": rid, "k": kind, "t": body, "n": clock.now()})).scalar_one()
        await notifications.notify(s, rid, "feedback", "New feedback" if kind == "suggestion" else "You were recognised", "A colleague left you feedback.", f"feedback:{fid}")
        s.add(_audit(ctx, "feedback.give", f"feedback:{fid}", {"kind": kind}))
    return {"feedback_id": fid}


async def received(ctx: HRRequestContext, employee_code: str | None = None) -> list[dict]:
    """Feedback a person received: their own, or (for their manager and HR) a report's."""
    rbac.authorize(ctx, "feedback.give")
    async with db.session() as s:
        eid = ctx.employee_id
        if employee_code:
            eid = (await s.execute(text("select id from hr.employees where code=:c"), {"c": employee_code.strip().upper()})).scalar()
            allowed = eid and (eid == ctx.employee_id or rbac.can(ctx, "performance.read_all") or (await s.execute(text("select 1 from hr.employees where id=:e and manager_id=:me"),
                                                                                           {"e": eid, "me": ctx.employee_id})).first())
            if not allowed:
                raise NotFound("Employee not found")
        rows = (await s.execute(text("select f.kind, f.text, f.created_at, g.full_name from hr.continuous_feedback f join hr.employees g on g.id=f.giver_id "
                                     "where f.receiver_id=:e order by f.created_at desc limit 100"), {"e": eid})).all()
    return [{"kind": r[0], "text": r[1], "at": r[2].isoformat(), "from": r[3]} for r in rows]


async def given(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "feedback.give")
    async with db.session() as s:
        rows = (await s.execute(text("select f.kind, f.text, f.created_at, r.full_name from hr.continuous_feedback f join hr.employees r on r.id=f.receiver_id "
                                     "where f.giver_id=:e order by f.created_at desc limit 100"), {"e": ctx.employee_id})).all()
    return [{"kind": r[0], "text": r[1], "at": r[2].isoformat(), "to": r[3]} for r in rows]


# ---- 360 feedback --------------------------------------------------------------------------------
async def _form(s: AsyncSession, cycle_code: str, subject_code: str):
    r = (await s.execute(text("select c.id, c.status, f.manager_id, e.id, e.full_name from hr.review_cycles c join hr.review_forms f on f.cycle_id=c.id "
                              "join hr.employees e on e.id=f.employee_id where c.code=:c and e.code=:e"), {"c": cycle_code, "e": (subject_code or "").strip().upper()})).first()
    if not r:
        raise NotFound("Review not found")
    return r


async def request_360(ctx: HRRequestContext, cycle_code: str, subject_code: str, respondent_codes: list[str]) -> dict:
    """The reviewing manager asks colleagues about the person, while the cycle is open. At most MAX_360 per person and cycle."""
    rbac.authorize(ctx, "performance.evaluate")
    async with db.session() as s, s.begin():
        cid, status, reviewer, subject, name = await _form(s, cycle_code, subject_code)
        if reviewer != ctx.employee_id:
            raise NotFound("Review not found")
        if status != "open":
            raise Conflict("360 feedback is requested while the cycle is open.")
        asked = {r[0] for r in await s.execute(text("select respondent_id from hr.feedback_requests where cycle_id=:c and subject_id=:e"), {"c": cid, "e": subject})}
        new = []
        for code in dict.fromkeys(c.strip().upper() for c in respondent_codes if c.strip()):
            rid = await _current(s, code)
            if rid in (subject, ctx.employee_id):
                raise Invalid("Ask colleagues other than the person and yourself.")
            role = (await s.execute(text("select role from hr.users where employee_id=:e and is_active"), {"e": rid})).scalar()
            if "feedback.give" not in rbac.PERMISSIONS.get(role or "", set()):
                raise Invalid(f"{code} cannot answer 360 feedback (no sign-in, or a role without it).")
            if rid not in asked and rid not in new:
                new.append(rid)
        if not new:
            raise Invalid("Name at least one colleague who has not been asked yet.")
        if len(asked) + len(new) > MAX_360:
            raise Invalid(f"At most {MAX_360} colleagues can be asked about one person in a cycle ({len(asked)} asked already).")
        for rid in new:
            await s.execute(text("insert into hr.feedback_requests (cycle_id, subject_id, respondent_id, requested_by_id, status, created_at) values (:c,:e,:r,:b,'requested',:n)"),
                            {"c": cid, "e": subject, "r": rid, "b": ctx.employee_id, "n": clock.now()})
        await notifications.notify_many(s, new, "feedback", "360 feedback requested", f"Your feedback on {name} is requested for review {cycle_code}.", f"360:{cycle_code}")
        s.add(_audit(ctx, "feedback.request_360", subject_code.upper(), {"cycle": cycle_code, "asked": len(new)}))
    return {"asked": len(new), "total": len(asked) + len(new)}


async def my_360_requests(ctx: HRRequestContext) -> list[dict]:
    """Requests waiting for the caller's answer, in open cycles."""
    rbac.authorize(ctx, "feedback.give")
    async with db.session() as s:
        rows = (await s.execute(text("select r.id, c.code, c.name, e.full_name, e.code from hr.feedback_requests r join hr.review_cycles c on c.id=r.cycle_id "
                                     "join hr.employees e on e.id=r.subject_id where r.respondent_id=:me and r.status='requested' and c.status='open' order by r.id"),
                                {"me": ctx.employee_id})).all()
    return [{"request_id": r[0], "cycle_code": r[1], "cycle_name": r[2], "about": r[3], "about_code": r[4]} for r in rows]


async def answer_360(ctx: HRRequestContext, request_id: int, strengths: str, improve: str, rating: int | None, decline: bool = False) -> dict:
    rbac.authorize(ctx, "feedback.give")
    strengths, improve = (strengths or "").strip(), (improve or "").strip()
    if not decline and (not 3 <= len(strengths) <= 1000 or not 3 <= len(improve) <= 1000 or (rating is not None and not 1 <= rating <= 5)):
        raise Invalid("Write 3 to 1,000 characters for both questions; the rating, if given, is 1 to 5.")
    async with db.session() as s, s.begin():
        r = (await s.execute(text("select r.status, c.status, r.requested_by_id from hr.feedback_requests r join hr.review_cycles c on c.id=r.cycle_id "
                                  "where r.id=:i and r.respondent_id=:me for update of r"), {"i": request_id, "me": ctx.employee_id})).first()
        if not r:
            raise NotFound("Request not found")
        if r[0] != "requested" or r[1] != "open":
            raise Conflict("This request has already been answered, or its cycle is no longer open.")
        await s.execute(text("update hr.feedback_requests set status=:st, strengths=:a, improve=:b, rating=:r, submitted_at=:n where id=:i"),
                        {"st": "declined" if decline else "submitted", "a": None if decline else strengths, "b": None if decline else improve,
                         "r": None if decline else rating, "n": clock.now(), "i": request_id})
        s.add(_audit(ctx, "feedback.answer_360", f"360:{request_id}", {"declined": decline}))
    return {"request_id": request_id, "status": "declined" if decline else "submitted"}


async def results_360(ctx: HRRequestContext, cycle_code: str, subject_code: str | None = None) -> dict:
    """The 360 answers about a person. Their reviewer and HR: with names. The person: without names, after the cycle closes to answers, from MIN_360_ANSWERS answers."""
    rbac.authorize(ctx, "performance.self_review")
    async with db.session() as s:
        if subject_code:
            cid, cycle_status, reviewer, subject, _ = await _form(s, cycle_code, subject_code)
            if subject == ctx.employee_id:
                named = False
            elif reviewer == ctx.employee_id or rbac.can(ctx, "performance.read_all"):
                named = True
            else:
                raise NotFound("Review not found")
        else:
            cycle = (await s.execute(text("select id, status from hr.review_cycles where code=:c"), {"c": cycle_code})).first()
            if not cycle:
                raise NotFound("Cycle not found")
            cid, cycle_status = cycle
            subject, named = ctx.employee_id, False
        rows = (await s.execute(text("select r.status, r.strengths, r.improve, r.rating, e.full_name from hr.feedback_requests r join hr.employees e on e.id=r.respondent_id "
                                     "where r.cycle_id=:c and r.subject_id=:e order by r.id"), {"c": cid, "e": subject})).all()
    answers = [r for r in rows if r[0] == "submitted"]
    out = {"asked": len(rows), "answered": len(answers), "min_answers_to_show": MIN_360_ANSWERS, "cycle_open": cycle_status == "open"}
    if named:
        return out | {"visible": True, "answers": [{"from": r[4], "status": r[0], "strengths": r[1], "improve": r[2], "rating": r[3]} for r in rows]}
    if cycle_status == "open" or len(answers) < MIN_360_ANSWERS:
        return out | {"visible": False, "answers": []}
    shown = [{"strengths": r[1], "improve": r[2], "rating": r[3]} for r in answers]
    random.shuffle(shown)  # the order must not hint at who answered when
    return out | {"visible": True, "answers": shown}
