"""Voluntary, anonymous feedback and its aggregate view.

Privacy design (flagged for the DPO): a feedback row has no employee id; the department is stored only when it has 5 or more people; time is the month only. The receipt table keeps one row per
person per month so nobody can stuff the box, and it holds no feedback id. Comments are screened for contact details, employee codes and employee names, cleared after 90 days, and never
returned one by one: HR sees counts, average ratings, sentiment and words used by at least 5 people, and only for groups of 5 or more responses. The assistant does not submit feedback (a chat
thread belongs to a user); the submit endpoint writes no audit row with the person's id.
"""
import re
from datetime import date, timedelta

from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import Conflict, Invalid
from hr_agent.modules.audit import service as audit
from hr_agent.modules.feedback import sentiment
from hr_agent.modules.monitoring import rules

TOPICS = ("workload", "management", "pay", "growth", "culture", "tools", "other")
MIN_GROUP = 5
_CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\+?\d[\d\s-]{6,}|\bEMP-\d+\b|\bhttps?://", re.I)


async def _names(s) -> list[str]:
    return [r[0].lower() for r in await s.execute(text("select full_name from hr.employees"))]


def _screen(comment: str, names: list[str]) -> None:
    if _CONTACT.search(comment):
        raise Invalid("Please remove phone numbers, email addresses, links and employee codes from your comment. Feedback is anonymous and should not identify anyone.")
    low = comment.lower()
    if any(n in low for n in names if " " in n):
        raise Invalid("Please do not name people in your comment. Describe the situation instead; feedback is anonymous and should not identify anyone.")


async def submit(ctx: HRRequestContext, topic: str, rating: int, comment: str | None = None) -> dict:
    rbac.authorize(ctx, "feedback.submit")
    if topic not in TOPICS:
        raise Invalid(f"topic must be one of: {', '.join(TOPICS)}")
    if not 1 <= rating <= 5:
        raise Invalid("rating must be 1 to 5")
    comment = (comment or "").strip()[:500] or None
    month = clock.today().replace(day=1)
    async with db.session() as s, s.begin():
        if comment:
            _screen(comment, await _names(s))
        taken = (await s.execute(text("insert into hr.feedback_receipts (employee_id, month) values (:e,:m) on conflict do nothing returning employee_id"), {"e": ctx.employee_id, "m": month})).scalar()
        if not taken:
            raise Conflict("You have already sent feedback this month. Thank you; you can send more next month.")
        size = (await s.execute(text("select count(*) from hr.employees where department_id=:d and status in ('active','probation')"), {"d": ctx.department_id})).scalar() if ctx.department_id else 0
        await s.execute(text("insert into hr.feedback (month, department_id, topic, rating, sentiment, comment) values (:m,:d,:t,:r,:s,:c)"),
                        {"m": month, "d": ctx.department_id if size >= MIN_GROUP else None, "t": topic, "r": rating, "s": sentiment.score(comment) if comment else None, "c": comment})
    return {"received": True, "anonymous": True, "note": "Your feedback is stored without your name or employee id."}


async def summary(ctx: HRRequestContext, *, months: int = 6, department_code: str | None = None) -> dict:
    """Aggregates per topic for the last `months` months, for the company or one department. A group with fewer than 5 responses is not shown at all."""
    rbac.authorize(ctx, "feedback.read")
    if not 1 <= months <= 24:
        raise Invalid("months must be between 1 and 24")
    i = clock.today().year * 12 + clock.today().month - 1 - (months - 1)  # exactly `months` calendar months, this one included
    since = date(i // 12, i % 12 + 1, 1)
    async with db.session() as s:
        dept_id = None
        if department_code:
            dept_id = (await s.execute(text("select id from hr.departments where upper(code)=upper(:c)"), {"c": department_code})).scalar()
            if dept_id is None:
                raise Invalid("Unknown department code")
        rows = (await s.execute(text("select topic, rating, sentiment, comment, month from hr.feedback where month >= :m and (cast(:d as int) is null or department_id = :d)"), {"m": since, "d": dept_id})).all()
    total = len(rows)
    await audit.record(ctx, "feedback.read", target=department_code or "company", meta={"months": months})
    if total < MIN_GROUP:
        return {"responses": None, "shown": False, "reason": f"Fewer than {MIN_GROUP} responses in this group and period, so it is not shown.", "topics": []}
    topics = []
    for t in TOPICS:
        sub = [r for r in rows if r[0] == t]
        if len(sub) < MIN_GROUP:
            continue
        sents = [r[2] for r in sub if r[2] is not None]
        comments = [r[3] for r in sub if r[3]]
        topics.append({"topic": t, "responses": len(sub), "average_rating": round(sum(r[1] for r in sub) / len(sub), 2), "low_ratings_pct": round(100 * sum(1 for r in sub if r[1] <= 2) / len(sub)),
                       "average_sentiment": round(sum(sents) / len(sents), 2) if len(sents) >= MIN_GROUP else None, "common_words": sentiment.common_words(comments, MIN_GROUP) if len(comments) >= MIN_GROUP else []})
    hidden = sum(1 for t in TOPICS if 0 < len([r for r in rows if r[0] == t]) < MIN_GROUP)
    monthly = {}
    for r in rows:
        monthly.setdefault(r[4].strftime("%Y-%m"), []).append(r[1])
    return {"responses": total, "shown": True, "average_rating": round(sum(r[1] for r in rows) / total, 2), "topics": topics, "topics_hidden_small_group": hidden,
            "by_month": [{"month": m, "responses": len(v), "average_rating": round(sum(v) / len(v), 2)} for m, v in sorted(monthly.items()) if len(v) >= MIN_GROUP],
            "note": "Voluntary and anonymous; only a signal. Words and sentiment come from a simple English word list and are shown only for groups of 5 or more."}


async def purge_comments(today: date | None = None) -> int:
    """Scheduled: clear comments older than 90 days (ratings and sentiment stay). Returns how many were cleared."""
    cutoff = (today or clock.today()) - timedelta(days=rules.FEEDBACK_COMMENT_DAYS)
    async with db.session() as s, s.begin():
        res = await s.execute(text("update hr.feedback set comment=null where comment is not null and month < :c"), {"c": cutoff.replace(day=1)})
        return res.rowcount
