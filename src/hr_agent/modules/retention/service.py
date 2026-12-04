"""Retention: how long personal records are kept, and the monthly job that removes what is past its time.

The periods in RULES are PLACEHOLDERS until HR and legal set them (Bangladesh Labour Act record keeping, the company's privacy notice).
Removing is OFF by default: with `RETENTION_ENABLED` false the job only counts what is due, and the administration page shows the counts.
Each run writes one audit row per rule with the counts (never the records).

What is never removed here: employee records and their pay history (statutory), appraisals, the audit log (append-only), approvals, and the
case row of a grievance (its category and dates stay for statistics; the officer's notes go).
"""
import logging
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from hr_agent.core import clock, storage
from hr_agent.core.config import settings
from hr_agent.core.db import get_engine
from hr_agent.modules.audit.models import AuditEvent

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Rule:
    name: str
    label: str
    months: int  # PLACEHOLDER: set by legal
    due_sql: str  # selects the ids past their time; :cutoff is today minus `months`


def _cutoff(today: date, months: int) -> datetime:
    i = today.year * 12 + today.month - 1 - months
    return datetime(i // 12, i % 12 + 1, min(today.day, 28), tzinfo=clock.TZ)


RULES = (
    Rule("resolved_tickets", "Help desk tickets, after resolution", 24,
         "select id from hr.hr_tickets where status='resolved' and resolved_at < :cutoff"),
    Rule("notifications", "In-app notices", 12,
         "select id from hr.notifications where created_at < :cutoff"),
    Rule("grievance_notes", "Grievance case notes, after the case is resolved", 84,
         "select n.id from hr.grievance_notes n join hr.grievances g on g.id=n.grievance_id where g.status='resolved' and g.resolved_at < :cutoff"),
    Rule("rejected_candidates", "Candidates not hired (name, contacts, CVs, messages, AI interview transcripts)", 12,
         "select c.id from hr.candidates c where c.full_name <> 'Removed candidate' and exists (select 1 from hr.applications a where a.candidate_id=c.id) "
         "and not exists (select 1 from hr.applications a where a.candidate_id=c.id and (a.status <> 'rejected' or a.applied_on >= :cutoff))"),
    Rule("ai_interview_transcripts", "AI interview transcripts, after the interview", 12,
         "select t.id from hr.ai_interview_turns t join hr.ai_interviews i on i.id=t.interview_id where coalesce(i.ended_at, i.scheduled_at) < :cutoff"),
)
REPORT_FILES = Rule("report_files", "Monthly report files", 24, "")


def _report_files_due(cutoff: datetime) -> list[Path]:
    root = Path(settings.REPORTS_DIR)
    return [p for p in root.glob("*") if p.is_file() and datetime.fromtimestamp(p.stat().st_mtime, tz=clock.TZ) < cutoff] if root.is_dir() else []


def preview(today: date | None = None) -> list[dict]:
    """Each rule with its period and how many records are past it now."""
    today = today or clock.today()
    with Session(get_engine()) as s:
        out = [{"rule": r.name, "label": r.label, "months": r.months, "due": len(s.execute(text(r.due_sql), {"cutoff": _cutoff(today, r.months)}).all())} for r in RULES]
    out.append({"rule": REPORT_FILES.name, "label": REPORT_FILES.label, "months": REPORT_FILES.months, "due": len(_report_files_due(_cutoff(today, REPORT_FILES.months)))})
    return out


def _purge(s: Session, rule: Rule, ids: list[int]) -> list[str]:
    """Remove or anonymise the rows; returns storage keys of files to delete once the transaction has committed."""
    if rule.name == "resolved_tickets":
        s.execute(text("delete from hr.hr_tickets where id = any(:i)"), {"i": ids})  # replies cascade
        return []
    if rule.name == "notifications":
        s.execute(text("delete from hr.notifications where id = any(:i)"), {"i": ids})
        return []
    if rule.name == "grievance_notes":
        s.execute(text("delete from hr.grievance_notes where id = any(:i)"), {"i": ids})
        return []
    if rule.name == "ai_interview_transcripts":
        s.execute(text("delete from hr.ai_interview_turns where id = any(:i)"), {"i": ids})
        return []
    if rule.name == "rejected_candidates":
        from hr_agent.modules.recruitment.ats import stored_cv_key
        files = s.execute(text("select a.cv_file from hr.applications a where a.candidate_id = any(:i) union select cv_file from hr.candidates where id = any(:i)"), {"i": ids}).scalars().all()
        apps = s.execute(text("select id from hr.applications where candidate_id = any(:i)"), {"i": ids}).scalars().all()
        s.execute(text("delete from hr.ai_interview_turns where interview_id in (select id from hr.ai_interviews where application_id = any(:a))"), {"a": apps})
        s.execute(text("delete from hr.candidate_messages where application_id = any(:a)"), {"a": apps})
        s.execute(text("update hr.interviews set feedback=null where application_id = any(:a)"), {"a": apps})  # the rating stays (no identity)
        s.execute(text("update hr.applications set cv_file=null, screening_summary=null where id = any(:a)"), {"a": apps})  # skills and scores stay (no identity)
        s.execute(text("update hr.candidates set full_name='Removed candidate', email='removed-' || id || '@invalid', phone='', cv_file=null, profile=cast('{}' as json) "
                       "where id = any(:i)"), {"i": ids})
        return list(filter(None, map(stored_cv_key, files)))
    raise ValueError(rule.name)


def run(today: date | None = None) -> dict:
    """Remove what is past its time (only when RETENTION_ENABLED); always returns the counts. One audit row per rule."""
    today = today or clock.today()
    enabled = settings.RETENTION_ENABLED
    counts: dict[str, int] = {}
    keys: list[str] = []
    with Session(get_engine()) as s, s.begin():
        for r in RULES:
            ids = list(s.execute(text(r.due_sql), {"cutoff": _cutoff(today, r.months)}).scalars())
            counts[r.name] = len(ids)
            if enabled and ids:
                keys += _purge(s, r, ids)
        files = _report_files_due(_cutoff(today, REPORT_FILES.months))
        counts[REPORT_FILES.name] = len(files)
        s.add(AuditEvent(actor_id=None, role="system", action="retention.run" if enabled else "retention.dry_run", target="retention", status="ok", meta=counts))
    if enabled:  # files go only after the database changes are committed: a failure leaves orphan files, never rows pointing at missing ones
        for key in keys:
            storage.delete(key)
        for f in files:
            f.unlink(missing_ok=True)
    log.info("retention %s: %s", "removed" if enabled else "due (removal is off)", counts)
    return {"enabled": enabled, "counts": counts}
