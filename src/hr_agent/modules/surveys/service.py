"""Anonymous engagement surveys (stage S4). People only: the assistant has no tool here (it neither answers nor reads results).

The HR manager (`survey.manage`) writes a survey (1 to 20 questions: ratings 1-5, eNPS 0-10, comments), opens it (everyone with a login
who is a current employee is told) and may close it early; it closes itself after `closes_on`. Everyone (`survey.respond`) answers each
open survey once. HR (`survey.read`) sees results only after it closes, and only for groups of `MIN_GROUP` or more:
- ratings: average and how many answered 1-5; eNPS: promoters (9-10), passives, detractors (0-6) and the score;
- comments: never shown one by one; average sentiment and words used by 5 or more people;
- by department: only departments with 5 or more responses whose remainder (the other departments together) is also 0 or 5 or more, so a
  small group cannot be worked out by subtracting from the total.
Privacy (same design as `modules/feedback`, flagged for the DPO): a response has no employee id and no time; the receipt only says who
answered which survey; comments are screened for contact details, employee codes and names, and cleared 90 days after the survey closes.
No audit row ties a person to a response.
"""
import json
from collections import Counter
from datetime import date, timedelta

from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid, NotFound
from hr_agent.modules.audit import service as audit
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.feedback import sentiment
from hr_agent.modules.feedback.service import _names, _screen
from hr_agent.modules.monitoring import rules

MIN_GROUP = 5
KINDS = ("rating", "enps", "comment")
MAX_QUESTIONS = 20
_READERS = ("from hr.employees e join hr.users u on u.employee_id=e.id where e.status in ('active','probation') and u.is_active "
            "and u.role <> 'sysadmin'")


def _state(status: str, closes_on: date) -> str:
    return "closed" if status == "closed" or (status == "open" and closes_on < clock.today()) else status


def _out(r) -> dict:
    return {"id": r[0], "title": r[1], "intro": r[2], "questions": r[3], "status": _state(r[4], r[6]), "opens_on": r[5].isoformat() if r[5] else None,
            "closes_on": r[6].isoformat()}


_COLS = "s.id, s.title, s.intro, s.questions, s.status, s.opens_on, s.closes_on"


# ---- HR: write, open, close ------------------------------------------------------------------------------------------------------------------------
def _questions(qs: list[dict]) -> list[dict]:
    if not 1 <= len(qs or []) <= MAX_QUESTIONS:
        raise Invalid(f"A survey has 1 to {MAX_QUESTIONS} questions.")
    out = []
    for i, q in enumerate(qs, 1):
        kind, txt = q.get("kind"), " ".join(str(q.get("text", "")).split())
        if kind not in KINDS or not 5 <= len(txt) <= 200:
            raise Invalid(f"Question {i}: the kind is rating, enps or comment, and the text is 5 to 200 characters.")
        out.append({"key": f"q{i}", "kind": kind, "text": txt})
    if all(q["kind"] == "comment" for q in out):
        raise Invalid("Add at least one rating or eNPS question.")
    return out


async def create(ctx: HRRequestContext, title: str, intro: str, questions: list[dict], closes_on: date) -> dict:
    rbac.authorize(ctx, "survey.manage")
    title, intro = " ".join((title or "").split()), (intro or "").strip()
    if not 3 <= len(title) <= 120 or len(intro) > 1000:
        raise Invalid("The title is 3 to 120 characters and the introduction at most 1,000.")
    qs = _questions(questions)
    if closes_on <= clock.today():
        raise Invalid("The closing date is after today.")
    async with db.session() as s, s.begin():
        sid = (await s.execute(text("insert into hr.surveys (title, intro, questions, status, closes_on, created_by_id, created_at) "
                                    "values (:t,:i,cast(:q as jsonb),'draft',:c,:e,:n) returning id"),
                               {"t": title, "i": intro, "q": json.dumps(qs), "c": closes_on, "e": ctx.employee_id, "n": clock.now()})).scalar_one()
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="survey.create", target=f"survey:{sid}", status="ok", meta=None))
    return {"id": sid, "title": title, "intro": intro, "questions": qs, "status": "draft", "opens_on": None, "closes_on": closes_on.isoformat()}


async def _set(ctx: HRRequestContext, sid: int, frm: tuple[str, ...], to: str) -> dict:
    rbac.authorize(ctx, "survey.manage")
    async with db.session() as s, s.begin():
        r = (await s.execute(text(f"select {_COLS} from hr.surveys s where s.id=:i for update"), {"i": sid})).first()
        if r is None:
            raise NotFound("Survey not found")
        if _state(r[4], r[6]) not in frm:
            raise Conflict(f"This survey is {_state(r[4], r[6])}.")
        if to == "open":
            if r[6] < clock.today():
                raise Conflict("Its closing date has passed; write a new survey.")
            await s.execute(text("update hr.surveys set status='open', opens_on=:d where id=:i"), {"d": clock.today(), "i": sid})
            await s.execute(text(f"insert into hr.notifications (employee_id, kind, title, body, ref, created_at) select e.id, 'survey', :t, :b, :ref, :n {_READERS}"),
                            {"t": f"Survey: {r[1]}"[:120], "b": f"Anonymous; open until {r[6].isoformat()}. Open Surveys to answer.", "ref": f"survey:{sid}", "n": clock.now()})
        else:
            await s.execute(text("update hr.surveys set status='closed', closes_on=least(closes_on, :t) where id=:i"), {"t": clock.today(), "i": sid})  # status stops answers today
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action=f"survey.{to}", target=f"survey:{sid}", status="ok", meta=None))
    return {"id": sid, "status": to}


async def open_survey(ctx: HRRequestContext, sid: int) -> dict:
    return await _set(ctx, sid, ("draft",), "open")


async def close_survey(ctx: HRRequestContext, sid: int) -> dict:
    """Close now (answers stop today; results can be read from now on)."""
    return await _set(ctx, sid, ("open",), "closed")


async def listing(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "survey.read")
    async with db.session() as s:
        rows = (await s.execute(text(f"select {_COLS}, (select count(*) from hr.survey_receipts r where r.survey_id=s.id) from hr.surveys s order by s.id desc limit 100"))).all()
    return [{**_out(r), "responses": r[7] if r[7] >= MIN_GROUP else None} for r in rows]  # under 5: not shown, as in results()


# ---- everyone: answer ------------------------------------------------------------------------------------------------------------------------------
async def open_for_me(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "survey.respond")
    async with db.session() as s:
        rows = (await s.execute(text(f"select {_COLS}, exists(select 1 from hr.survey_receipts r where r.survey_id=s.id and r.employee_id=:e) from hr.surveys s "
                                     "where s.status='open' and s.closes_on >= :t order by s.closes_on"), {"e": ctx.employee_id, "t": clock.today()})).all()
    return [{**_out(r), "answered": r[7]} for r in rows]


def _answers(qs: list[dict], given: dict, names: list[str]) -> dict:
    given = given or {}
    if set(given) - {q["key"] for q in qs}:
        raise Invalid("An answer does not match a question.")
    out = {}
    for q in qs:
        v = given.get(q["key"])
        if q["kind"] == "comment":
            v = (str(v) if v is not None else "").strip()[:500]
            if v:
                _screen(v, names)
                out[q["key"]] = v
            continue
        lo, hi = (1, 5) if q["kind"] == "rating" else (0, 10)
        if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
            raise Invalid(f"Answer \"{q['text']}\" with {lo} to {hi}.")
        out[q["key"]] = v
    return out


async def respond(ctx: HRRequestContext, sid: int, answers: dict) -> dict:
    """One anonymous response per person per survey. No audit row or log line names the person."""
    rbac.authorize(ctx, "survey.respond")
    async with db.session() as s, s.begin():
        r = (await s.execute(text(f"select {_COLS} from hr.surveys s where s.id=:i and s.status='open' and s.closes_on >= :t"), {"i": sid, "t": clock.today()})).first()
        if r is None:
            raise NotFound("No open survey with that id")
        if not (await s.execute(text(f"select 1 {_READERS} and e.id=:e"), {"e": ctx.employee_id})).first():
            raise NotFound("No open survey with that id")
        clean = _answers(r[3], answers, await _names(s))
        taken = (await s.execute(text("insert into hr.survey_receipts (survey_id, employee_id) values (:s,:e) on conflict do nothing returning survey_id"),
                                 {"s": sid, "e": ctx.employee_id})).scalar()
        if not taken:
            raise Conflict("You have already answered this survey. Thank you.")
        size = (await s.execute(text("select count(*) from hr.employees where department_id=:d and status in ('active','probation')"), {"d": ctx.department_id})).scalar() \
            if ctx.department_id else 0
        await s.execute(text("insert into hr.survey_responses (survey_id, department_id, answers) values (:s,:d,cast(:a as jsonb))"),
                        {"s": sid, "d": ctx.department_id if size >= MIN_GROUP else None, "a": json.dumps(clean)})
    return {"received": True, "anonymous": True, "note": "Your answers are stored without your name or employee id."}


# ---- HR: results -----------------------------------------------------------------------------------------------------------------------------------
def _block(qs: list[dict], rows: list[dict]) -> list[dict]:
    out = []
    for q in qs:
        vals = [a[q["key"]] for a in rows if q["key"] in a]
        if len(vals) < MIN_GROUP:
            out.append({"key": q["key"], "kind": q["kind"], "text": q["text"], "shown": False})
            continue
        item = {"key": q["key"], "kind": q["kind"], "text": q["text"], "shown": True, "responses": len(vals)}
        if q["kind"] == "rating":
            c = Counter(vals)
            item |= {"average": round(sum(vals) / len(vals), 2), "counts": [c.get(i, 0) for i in range(1, 6)]}
        elif q["kind"] == "enps":
            pro, det = sum(v >= 9 for v in vals), sum(v <= 6 for v in vals)
            item |= {"promoters_pct": round(100 * pro / len(vals)), "detractors_pct": round(100 * det / len(vals)),
                     "passives_pct": round(100 * (len(vals) - pro - det) / len(vals)), "enps": round(100 * (pro - det) / len(vals))}
        else:
            item |= {"average_sentiment": round(sum(sentiment.score(v) for v in vals) / len(vals), 2),
                     "common_words": sentiment.common_words(vals, MIN_GROUP)}
        out.append(item)
    return out


async def results(ctx: HRRequestContext, sid: int) -> dict:
    rbac.authorize(ctx, "survey.read")
    async with db.session() as s:
        r = (await s.execute(text(f"select {_COLS} from hr.surveys s where s.id=:i"), {"i": sid})).first()
        if r is None:
            raise NotFound("Survey not found")
        if _state(r[4], r[6]) != "closed":
            raise Conflict("Results are shown once the survey closes, so answers cannot be told apart as they arrive.")
        rows = (await s.execute(text("select x.department_id, d.name, x.answers from hr.survey_responses x left join hr.departments d on d.id=x.department_id "
                                     "where x.survey_id=:i"), {"i": sid})).all()
    await audit.record(ctx, "survey.results", target=f"survey:{sid}")
    base = {**_out(r), "responses": len(rows) if len(rows) >= MIN_GROUP else None}
    if len(rows) < MIN_GROUP:
        return {**base, "shown": False, "reason": f"Fewer than {MIN_GROUP} responses, so nothing is shown.", "questions": [], "departments": []}
    groups: dict[str, list[dict]] = {}
    for _, name, a in rows:
        if name:
            groups.setdefault(name, []).append(a)
    shown = sorted(((n, g) for n, g in groups.items() if len(g) >= MIN_GROUP), key=lambda x: len(x[1]))
    while shown and 0 < len(rows) - sum(len(g) for _, g in shown) < MIN_GROUP:  # what is left over would be a small group: hide the smallest
        shown.pop(0)
    depts = [{"department": n, "responses": len(g), "questions": _block(r[3], g)} for n, g in sorted(shown)]
    for i, q in enumerate(r[3]):  # optional questions (comments) have their own counts: the same leftover rule per question
        left = sum(q["key"] in a for *_, a in rows) - sum(d["questions"][i].get("responses", 0) for d in depts)
        if 0 < left < MIN_GROUP:
            for d in depts:
                d["questions"][i] = {"key": q["key"], "kind": q["kind"], "text": q["text"], "shown": False}
    return {**base, "shown": True, "questions": _block(r[3], [a for *_, a in rows]), "departments": depts,
            "note": "Anonymous and voluntary; only a signal. Groups under 5 are not shown, and comments only as words used by 5 or more people."}


async def purge_comments(today: date | None = None) -> int:
    """Scheduled: clear comments of surveys closed more than 90 days ago (scores stay). Returns how many responses changed."""
    cutoff = (today or clock.today()) - timedelta(days=rules.FEEDBACK_COMMENT_DAYS)
    async with db.session() as s, s.begin():
        qs = (await s.execute(text("select id, questions from hr.surveys where closes_on < :c"), {"c": cutoff})).all()
        n = 0
        for sid, questions in qs:
            keys = [q["key"] for q in questions if q["kind"] == "comment"]
            if keys:
                n += (await s.execute(text("update hr.survey_responses set answers = answers - cast(:k as text[]) where survey_id=:s and answers ?| cast(:k as text[])"),
                                      {"k": keys, "s": sid})).rowcount
        return n
