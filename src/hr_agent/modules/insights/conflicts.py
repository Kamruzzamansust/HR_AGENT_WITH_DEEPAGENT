"""Policy conflict detection: finds the same rule stated with different numbers in different ACTIVE policy documents (for example annual leave in the handbook and in the leave policy).

Deterministic, no model. A topic is a set of key phrases and a unit. For every clause of every active document that holds a key phrase and a number in that unit, the number is
normalised (months to 30 days, weeks to 7 days, number words to digits). A topic with more than one distinct value across documents is a conflict. The result is a list for the HR
manager to resolve: which document should change is their decision, so the service only suggests the more specific and newer one. Superseded documents are ignored.
"""
import re
from dataclasses import dataclass

from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import db, rbac

WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
_NUM = r"(\d+|" + "|".join(w for w in WORDS if w != "zero") + r")"
UNITS = {"days": 1, "day": 1, "weeks": 7, "week": 7, "months": 30, "month": 30, "minutes": 1, "minute": 1, "hours": 1, "hour": 1}


@dataclass(frozen=True)
class Topic:
    name: str
    phrases: tuple[str, ...]
    unit: str  # days | minutes
    category: str  # the policy category that owns the topic (the specific document)


TOPICS = (
    Topic("annual leave days", ("annual leave", "annual (earned) leave"), "days", "leave"),
    Topic("casual leave days", ("casual leave",), "days", "leave"),
    Topic("sick leave days", ("sick leave",), "days", "leave"),
    Topic("maternity leave days", ("maternity leave",), "days", "leave"),
    Topic("paternity leave days", ("paternity leave",), "days", "leave"),
    Topic("late grace period", ("marked late", "without being marked late"), "minutes", "attendance"),
    Topic("probation period", ("probation period",), "days", "probation"),
    Topic("grievance acknowledgement", ("acknowledges every grievance", "acknowledged within"), "days", "conduct"),
)
NOT_AN_ENTITLEMENT = ("notice", "carried forward", "carry forward", "consecutive", "exceed", "beyond")  # clauses about notice, carry-forward or thresholds are not the rule itself
_CLAUSE = re.compile(r"[.;]|, | and ")
_VALUE = re.compile(_NUM + r"\s+(?:working\s+|calendar\s+)?(days?|weeks?|months?|minutes?|hours?)\b", re.I)


def value_in(clause: str, topic: Topic) -> int | None:
    """The first number with a matching unit in a clause that holds one of the topic's phrases, normalised to the topic unit (days or minutes)."""
    low = clause.lower()
    if not any(p in low for p in topic.phrases) or any(w in low for w in NOT_AN_ENTITLEMENT):
        return None
    for num, unit in _VALUE.findall(clause):
        n = int(num) if num.isdigit() else WORDS[num.lower()]
        unit = unit.lower()
        if topic.unit == "days" and unit in ("day", "days", "week", "weeks", "month", "months"):
            return n * UNITS[unit]
        if topic.unit == "minutes" and unit in ("minute", "minutes"):
            return n
    return None


def clauses(text_: str) -> list[str]:
    """Split a sentence into clauses, but keep a leading 'Label: value' together (the label and its number belong to one clause)."""
    return [c.strip() for c in _CLAUSE.split(text_) if c.strip()]


async def find_conflicts(ctx: HRRequestContext) -> dict:
    rbac.authorize(ctx, "policy.conflicts")
    async with db.session() as s:
        rows = (await s.execute(text(
            "select d.file, d.title, d.version, d.category, d.effective_date, c.section, c.text from rag.document_chunks c join rag.documents d on d.id=c.document_id "
            "where d.is_active and :r = any(d.allowed_roles) order by d.file, c.id"), {"r": ctx.role})).all()
        inactive = (await s.execute(text("select count(*) from rag.documents where not is_active and :r = any(allowed_roles)"), {"r": ctx.role})).scalar()
    found: dict[str, list[dict]] = {t.name: [] for t in TOPICS}
    for file, title, version, category, eff, section, body in rows:
        for t in TOPICS:
            for clause in clauses(body):
                v = value_in(clause, t)
                if v is not None:
                    found[t.name].append({"document": title, "file": file, "version": version, "category": category, "effective_date": eff.isoformat(), "section": section, "value": v, "clause": clause[:160]})
    conflicts = []
    for t in TOPICS:
        hits = found[t.name]
        if len({h["value"] for h in hits}) > 1:
            specific = [h for h in hits if h["category"] == t.category]
            pick = max(specific or hits, key=lambda h: h["effective_date"])
            conflicts.append({"topic": t.name, "unit": t.unit, "statements": hits, "suggested_source": f"{pick['document']} v{pick['version']} (section {pick['section']}): the document that owns this topic, newest first",
                              "decision": "HR Manager decides which document to correct"})
    return {"checked_topics": len(TOPICS), "active_documents_scanned": len({r[0] for r in rows}), "superseded_documents_ignored": inactive, "conflicts": conflicts}
