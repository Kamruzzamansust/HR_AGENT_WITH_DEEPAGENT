"""Maps a LangGraph thread id to its owner so resume/read can be authorised."""
from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, fk


class Thread(Base):
    """Maps a LangGraph thread_id to its owner so resume/read can be authorised."""
    __tablename__ = "threads"
    __table_args__ = {"schema": "app"}
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_user_id: Mapped[int] = fk("hr.users.id")
    role: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(120), default="New chat")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
