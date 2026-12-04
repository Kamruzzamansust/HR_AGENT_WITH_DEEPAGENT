"""Grievance cases. Restricted: the owner, the assigned officer and the HR manager (service checks plus row-level security, migration 0005)."""
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class Grievance(HrTable, Base):
    __tablename__ = "grievances"
    case_code: Mapped[str] = mapped_column(String(12), unique=True)
    employee_id: Mapped[int] = fk("hr.employees.id")
    category: Mapped[str] = mapped_column(String(30))
    severity: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(15))  # open | in_review | resolved
    assigned_officer_id: Mapped[int] = fk("hr.employees.id")
    summary: Mapped[str] = mapped_column(Text)  # generic text only: the story is taken by the officer, never by the assistant
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledge_by: Mapped[date | None] = mapped_column(Date)  # Conduct policy: acknowledged within 2 working days
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class GrievanceNote(HrTable, Base):
    """The officer's confidential case file: what the person said, steps taken, outcome. Encrypted at rest (core/crypto.py); only the
    assigned officer and the HR manager read it, never the assistant."""
    __tablename__ = "grievance_notes"
    grievance_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.grievances.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = fk("hr.employees.id")
    body: Mapped[str] = mapped_column(Text)  # "v1:" + Fernet token
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
