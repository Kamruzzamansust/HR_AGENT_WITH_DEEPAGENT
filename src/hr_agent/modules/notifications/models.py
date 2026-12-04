"""In-app notifications. Bodies are short and never carry sensitive content (no medical reasons, no grievance details)."""
from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class Notification(HrTable, Base):
    __tablename__ = "notifications"
    employee_id: Mapped[int] = fk("hr.employees.id")
    kind: Mapped[str] = mapped_column(String(30))  # leave_decision | grievance | workflow | announcement | ...
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(String(300))
    ref: Mapped[str | None] = mapped_column(String(40))  # e.g. leave_request:12, GRV-009, workflow:5
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
