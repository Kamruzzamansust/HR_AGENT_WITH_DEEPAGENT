"""Leave policy, balances and requests."""
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class LeavePolicy(HrTable, Base):
    __tablename__ = "leave_policies"
    leave_type: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(60))
    annual_quota: Mapped[int | None] = mapped_column(Integer)  # None = no cap
    carry_forward_max: Mapped[int] = mapped_column(Integer, default=0)
    paid: Mapped[bool] = mapped_column(Boolean, default=True)
    requires_document: Mapped[bool] = mapped_column(Boolean, default=False)
    gender: Mapped[str | None] = mapped_column(String(10))
    version: Mapped[str] = mapped_column(String(10), default="2026.1")
    expires_after_days: Mapped[int | None] = mapped_column(Integer)  # compensatory: an earned day lapses this many days after the day worked
    min_worked_minutes: Mapped[int | None] = mapped_column(Integer)  # compensatory: work on a day off that earns a day


class LeaveBalance(HrTable, Base):
    __tablename__ = "leave_balances"
    __table_args__ = (UniqueConstraint("employee_id", "leave_type", "year"), {"schema": "hr"})
    employee_id: Mapped[int] = fk("hr.employees.id")
    leave_type: Mapped[str] = mapped_column(String(20))
    year: Mapped[int] = mapped_column(Integer)
    entitled: Mapped[float] = mapped_column(Float)  # days, in halves (half-day leave)
    used: Mapped[float] = mapped_column(Float, default=0)  # approved and already taken
    pending: Mapped[float] = mapped_column(Float, default=0)  # pending approval + approved-upcoming
    carried_forward: Mapped[float | None] = mapped_column(Float)  # annual days carried from the previous year; null until that year is over


class LeaveRequest(HrTable, Base):
    __tablename__ = "leave_requests"
    employee_id: Mapped[int] = fk("hr.employees.id")
    leave_type: Mapped[str] = mapped_column(String(20))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    days: Mapped[float] = mapped_column(Float)  # 0.5 for a half-day request
    half_day: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    reason: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(15))  # pending|approved|rejected|cancelled
    approver_id: Mapped[int | None] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LeaveCredit(HrTable, Base):
    """Days added to a person's leave (`credits.py`): a compensatory day for working on a day off, or HR's manual credit. Approved first."""
    __tablename__ = "leave_credits"
    __table_args__ = (Index("uq_leave_credits_worked_day", "employee_id", "work_date", unique=True,
                            postgresql_where=text("kind = 'worked_day' and status in ('pending', 'approved')")), {"schema": "hr"})
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id", ondelete="CASCADE"), index=True)
    leave_type: Mapped[str] = mapped_column(String(20))
    kind: Mapped[str] = mapped_column(String(12))  # worked_day | manual
    days: Mapped[int] = mapped_column(Integer)
    year: Mapped[int | None] = mapped_column(Integer)  # manual credit to a yearly balance
    work_date: Mapped[date | None] = mapped_column(Date)  # worked_day: the day off that was worked
    expires_on: Mapped[date | None] = mapped_column(Date)  # compensatory days only
    reason: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(12))  # pending | approved | rejected | cancelled | expired
    requested_by_id: Mapped[int] = fk("hr.employees.id")
    decided_by_id: Mapped[int | None] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
