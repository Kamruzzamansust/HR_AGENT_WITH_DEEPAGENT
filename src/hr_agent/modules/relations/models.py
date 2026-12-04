"""HR support tickets. (Grievances, workflow tasks, announcements and notifications have their own modules.)"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class HrTicket(HrTable, Base):
    __tablename__ = "hr_tickets"
    employee_id: Mapped[int] = fk("hr.employees.id")
    subject: Mapped[str] = mapped_column(String(120))
    details: Mapped[str | None] = mapped_column(Text)  # what the person wrote; read by HR, never sent to the assistant
    category: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    assignee_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.employees.id"))  # the HR person handling it
    priority: Mapped[str] = mapped_column(String(8), server_default="normal")  # low | normal | high
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # the SLA: created_at plus the priority's allowance
    first_response_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TicketComment(HrTable, Base):
    """A reply on a ticket. Internal notes are for HR only; the person sees the rest."""
    __tablename__ = "ticket_comments"
    ticket_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.hr_tickets.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = fk("hr.employees.id")
    body: Mapped[str] = mapped_column(Text)
    internal: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
