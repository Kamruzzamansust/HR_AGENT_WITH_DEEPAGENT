"""Stage S5 reporting: saved reports (private, or shared with one role), their schedules, and the files they produced.

A saved report holds a definition only (a library key and its options, or a builder spec over the guarded analytics views), never data.
Whoever runs it is checked at run time with their own role. Files are stored encrypted (`core/storage.py`, area `reports`) and only their
owner downloads them, after sign-in; nothing is emailed.
"""
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class SavedReport(HrTable, Base):
    __tablename__ = "saved_reports"
    owner_user_id: Mapped[int] = fk("hr.users.id")
    name: Mapped[str] = mapped_column(String(120))
    report_key: Mapped[str | None] = mapped_column(String(40))  # a library report; None for a builder report
    spec: Mapped[dict] = mapped_column(JSONB)  # library options, or the builder spec (view, columns, filters, sort, limit)
    shared_role: Mapped[str | None] = mapped_column(String(20))  # None: private
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ReportSchedule(HrTable, Base):
    """One schedule per saved report and owner. Runs as the owner's current role; paused if the owner may no longer run it."""
    __tablename__ = "report_schedules"
    saved_report_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.saved_reports.id", ondelete="CASCADE"), index=True)
    owner_user_id: Mapped[int] = fk("hr.users.id")
    frequency: Mapped[str] = mapped_column(String(10))  # weekly | monthly
    day: Mapped[int] = mapped_column(Integer)  # weekly: 0 Monday .. 6 Sunday; monthly: 1 to 28
    format: Mapped[str] = mapped_column(String(4))  # csv | xlsx | pdf
    next_run_on: Mapped[date] = mapped_column(Date, index=True)
    active: Mapped[bool] = mapped_column(default=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_status: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ReportExport(HrTable, Base):
    """A file made from a report (now, or by a schedule). Kept `EXPORT_DAYS` days, then removed."""
    __tablename__ = "report_exports"
    user_id: Mapped[int] = fk("hr.users.id")
    title: Mapped[str] = mapped_column(String(160))
    report_key: Mapped[str | None] = mapped_column(String(40))
    spec: Mapped[dict] = mapped_column(JSONB)  # what was run, so the download can re-check the owner may still see it
    format: Mapped[str] = mapped_column(String(4))
    storage_key: Mapped[str] = mapped_column(String(80))
    rows: Mapped[int] = mapped_column(Integer)
    schedule_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.report_schedules.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
