"""Grievance cases. Restricted: the owner, the assigned officer and the HR manager (service checks plus row-level security, migration 0005)."""
from datetime import date, datetime

from sqlalchemy import Date, DateTime, String, Text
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
    created_at: Mapped[datetime] = mapped_column(DateTime)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)
    acknowledge_by: Mapped[date | None] = mapped_column(Date)  # Conduct policy: acknowledged within 2 working days
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime)
