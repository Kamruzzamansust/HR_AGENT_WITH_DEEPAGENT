"""Monthly report jobs: one row per request, run by the Celery worker."""
from datetime import datetime

from sqlalchemy import JSON, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class ReportJob(HrTable, Base):
    __tablename__ = "report_jobs"
    user_id: Mapped[int] = fk("hr.users.id")  # the requester; the worker rebuilds their context from this row, never from the queue message
    month: Mapped[str] = mapped_column(String(7))  # YYYY-MM
    status: Mapped[str] = mapped_column(String(10))  # queued | running | done | failed
    result: Mapped[dict | None] = mapped_column(JSON)  # file names, links, headline numbers and highlights: aggregates only
    error: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
