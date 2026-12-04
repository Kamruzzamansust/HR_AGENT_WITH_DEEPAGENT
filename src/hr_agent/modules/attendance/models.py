"""Daily attendance records (check-in/out, status, worked and overtime minutes)."""
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class AttendanceRecord(HrTable, Base):
    __tablename__ = "attendance_records"
    __table_args__ = (UniqueConstraint("employee_id", "work_date"), {"schema": "hr"})
    employee_id: Mapped[int] = fk("hr.employees.id")
    work_date: Mapped[date] = mapped_column(Date, index=True)
    check_in: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # naive, Asia/Dhaka local time
    check_out: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20))  # present|late|absent|leave|missing_checkout
    worked_minutes: Mapped[int] = mapped_column(Integer, default=0)
    overtime_minutes: Mapped[int] = mapped_column(Integer, default=0)
    overtime_approved_by_id: Mapped[int | None] = fk("hr.employees.id")  # S1: the manager who approved the overtime, when the policy asks for it
    overtime_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Roster(HrTable, Base):
    """S1 weekly roster: for one person and day, a shift other than their default (`shift_id`) or a day off. No row: the default shift
    from the dated job record. Written through `attendance/rosters.py`."""
    __tablename__ = "rosters"
    __table_args__ = (UniqueConstraint("employee_id", "work_date", name="uq_rosters_employee_date"), {"schema": "hr"})
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id", ondelete="CASCADE"))
    work_date: Mapped[date] = mapped_column(Date, index=True)
    shift_id: Mapped[int | None] = fk("hr.shifts.id")
    day_off: Mapped[bool] = mapped_column(Boolean, default=False)
    set_by_id: Mapped[int] = fk("hr.employees.id")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
