"""HR support tickets. (Grievances, workflow tasks, announcements and notifications have their own modules.)"""
from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class HrTicket(HrTable, Base):
    __tablename__ = "hr_tickets"
    employee_id: Mapped[int] = fk("hr.employees.id")
    subject: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)
