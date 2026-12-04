"""Company and department announcements: drafted by an HR executive, published after HR manager approval."""
from datetime import datetime

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class Announcement(HrTable, Base):
    __tablename__ = "announcements"
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    audience: Mapped[str] = mapped_column(String(20))  # all | department code
    status: Mapped[str] = mapped_column(String(12))  # pending | published | rejected
    created_by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approval_id: Mapped[int | None] = mapped_column()
