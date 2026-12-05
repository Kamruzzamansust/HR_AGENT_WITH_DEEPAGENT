"""Disciplinary cases (stage S4): Labour Act steps, timelines as policy data. Free text is encrypted at rest (core/crypto.py)."""
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class DisciplinePolicy(HrTable, Base):
    """One row (id 1): the timelines. Defaults are placeholders until legal confirms them (Labour Act 2006 s.23-24)."""
    __tablename__ = "discipline_policy"
    reply_days: Mapped[int] = mapped_column(Integer, default=7)  # the show-cause reply window (s.24: at least 7 days)
    hearing_notice_days: Mapped[int] = mapped_column(Integer, default=3)  # notice of the hearing to the person
    suspension_max_days: Mapped[int] = mapped_column(Integer, default=60)  # suspension while the enquiry runs
    penalty_suspension_max_days: Mapped[int] = mapped_column(Integer, default=7)  # suspension as the outcome
    appeal_days: Mapped[int] = mapped_column(Integer, default=30, server_default="30")  # the person may appeal a decision within this many days
    increment_hold_max_months: Mapped[int] = mapped_column(Integer, default=12, server_default="12")  # longest withheld increment
    set_by_id: Mapped[int | None] = fk("hr.employees.id")
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DisciplinaryCase(HrTable, Base):
    """One case about one person. Seen by the HR managers (never their own) and the assigned enquiry officer; the person sees only their
    charge, their reply, the hearing and the outcome; whoever raised it sees only that it is open or closed. Never the assistant."""
    __tablename__ = "disciplinary_cases"
    employee_id: Mapped[int] = fk("hr.employees.id")
    raised_by_id: Mapped[int] = fk("hr.employees.id")
    source: Mapped[str] = mapped_column(String(10))  # manager (a line manager's complaint) | hr
    allegation: Mapped[str] = mapped_column(Text)  # encrypted
    status: Mapped[str] = mapped_column(String(10))  # reported | open | charged | hearing | enquired | decided | closed
    officer_id: Mapped[int | None] = fk("hr.employees.id")
    charge_text: Mapped[str | None] = mapped_column(Text)  # encrypted; the show-cause letter's text
    charge_storage_key: Mapped[str | None] = mapped_column(String(80))
    charge_signature_id: Mapped[int | None] = mapped_column(Integer)  # the person signs for receipt
    charged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reply_due_on: Mapped[date | None] = mapped_column(Date)
    reply_text: Mapped[str | None] = mapped_column(Text)  # encrypted
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suspended_from: Mapped[date | None] = mapped_column(Date)
    suspended_until: Mapped[date | None] = mapped_column(Date)
    hearing_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hearing_place: Mapped[str | None] = mapped_column(String(120))
    enquiry_report: Mapped[str | None] = mapped_column(Text)  # encrypted
    outcome: Mapped[str | None] = mapped_column(String(20))
    outcome_note: Mapped[str | None] = mapped_column(Text)  # encrypted; shown to the person
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by_id: Mapped[int | None] = fk("hr.employees.id")
    termination_id: Mapped[int | None] = mapped_column(Integer)  # dismissal: the termination request it opened
    approval_id: Mapped[int | None] = mapped_column(Integer)  # dismissal or demotion: the approval that carries it out
    appeal_due_on: Mapped[date | None] = mapped_column(Date)
    appeal_text: Mapped[str | None] = mapped_column(Text)  # encrypted
    appealed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    appeal_outcome: Mapped[str | None] = mapped_column(String(12))  # upheld | reduced | overturned
    appeal_note: Mapped[str | None] = mapped_column(Text)  # encrypted; shown to the person
    appeal_decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    appeal_decided_by_id: Mapped[int | None] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class DisciplinaryEvent(HrTable, Base):
    """The case timeline (who did which step, when). Same readers as the case file."""
    __tablename__ = "disciplinary_events"
    case_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.disciplinary_cases.id", ondelete="CASCADE"), index=True)
    actor_id: Mapped[int | None] = fk("hr.employees.id")
    step: Mapped[str] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(Text)  # encrypted
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class IncrementHold(HrTable, Base):
    """A withheld increment decided in a case: pay rises (revisions and promotion increments) are refused from `from_date` to `until_date`
    unless lifted (an appeal). Read by `payroll/compensation.py` and `performance/service.py` through `holds.withheld_until`."""
    __tablename__ = "increment_holds"
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id"), index=True)
    case_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.disciplinary_cases.id", ondelete="CASCADE"))
    from_date: Mapped[date] = mapped_column(Date)
    until_date: Mapped[date] = mapped_column(Date)
    lifted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
