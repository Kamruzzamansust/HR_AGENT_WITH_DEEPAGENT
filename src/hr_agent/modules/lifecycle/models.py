"""Employee lifecycle workflows (onboarding, offboarding, transfer) and their cross-department tasks."""
from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class Workflow(HrTable, Base):
    """One run of a lifecycle template for one employee. Completes when every task is done."""
    __tablename__ = "workflows"
    __table_args__ = (Index("uq_one_open_workflow", "kind", "employee_id", unique=True, postgresql_where=text("status = 'open'")), {"schema": "hr"})  # one open run per kind and employee
    kind: Mapped[str] = mapped_column(String(15))  # onboarding | offboarding | transfer
    employee_id: Mapped[int] = fk("hr.employees.id")
    status: Mapped[str] = mapped_column(String(12))  # open | completed | cancelled
    started_by_id: Mapped[int] = fk("hr.employees.id")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    params: Mapped[dict] = mapped_column(JSON)  # anchor date and what the completion step applies
    approval_id: Mapped[int | None] = mapped_column()  # approval.requests id when a person had to approve the start


class HrTask(HrTable, Base):
    __tablename__ = "hr_tasks"
    workflow: Mapped[str] = mapped_column(String(60))  # label, e.g. onboarding:EMP-181
    workflow_id: Mapped[int | None] = fk("hr.workflows.id")  # NULL for ad-hoc tasks such as contract renewals
    title: Mapped[str] = mapped_column(String(120))
    owner_department: Mapped[str] = mapped_column(String(20))  # HR | IT | ADMIN | FIN
    related_employee_id: Mapped[int | None] = fk("hr.employees.id")
    due_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(12))  # open | done
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_by_id: Mapped[int | None] = fk("hr.employees.id")


class Termination(HrTable, Base):
    """A line manager's request to end a direct report's employment. HR reviews it and forwards it to the HR manager, who decides."""
    __tablename__ = "terminations"
    __table_args__ = (Index("uq_one_open_termination", "employee_id", unique=True, postgresql_where=text("status in ('requested','forwarded')")), {"schema": "hr"})
    employee_id: Mapped[int] = fk("hr.employees.id")
    requested_by_id: Mapped[int] = fk("hr.employees.id")
    reason: Mapped[str] = mapped_column(String(15))  # misconduct | performance | redundancy | other
    details: Mapped[str] = mapped_column(String(2000))
    last_working_day: Mapped[date] = mapped_column(Date)
    notice: Mapped[str] = mapped_column(String(10))  # worked | paid (paid in lieu)
    status: Mapped[str] = mapped_column(String(12))  # requested | forwarded | declined | withdrawn | approved | rejected
    hr_note: Mapped[str | None] = mapped_column(String(1000))
    reviewed_by_id: Mapped[int | None] = fk("hr.employees.id")
    approval_id: Mapped[int | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
