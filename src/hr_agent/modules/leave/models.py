"""Leave policy, balances and requests."""
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Integer, String, UniqueConstraint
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


class LeaveBalance(HrTable, Base):
    __tablename__ = "leave_balances"
    __table_args__ = (UniqueConstraint("employee_id", "leave_type", "year"), {"schema": "hr"})
    employee_id: Mapped[int] = fk("hr.employees.id")
    leave_type: Mapped[str] = mapped_column(String(20))
    year: Mapped[int] = mapped_column(Integer)
    entitled: Mapped[int] = mapped_column(Integer)
    used: Mapped[int] = mapped_column(Integer, default=0)  # approved and already taken
    pending: Mapped[int] = mapped_column(Integer, default=0)  # pending approval + approved-upcoming
    carried_forward: Mapped[int | None] = mapped_column(Integer)  # annual days carried from the previous year; null until that year is over


class LeaveRequest(HrTable, Base):
    __tablename__ = "leave_requests"
    employee_id: Mapped[int] = fk("hr.employees.id")
    leave_type: Mapped[str] = mapped_column(String(20))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    days: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(15))  # pending|approved|rejected|cancelled
    approver_id: Mapped[int | None] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
