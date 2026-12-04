"""Approval requests decided by someone other than the requester (approval engine)."""
from datetime import datetime

from sqlalchemy import JSON, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, fk


class ApprovalRequest(Base):
    __tablename__ = "requests"
    __table_args__ = {"schema": "approval"}
    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(30))  # leave_request, salary_revision ...
    payload: Mapped[dict] = mapped_column(JSON)
    payload_hash: Mapped[str] = mapped_column(String(64))
    requested_by_id: Mapped[int] = fk("hr.employees.id")
    required_role: Mapped[str] = mapped_column(String(20))
    approver_id: Mapped[int | None] = fk("hr.employees.id")
    status: Mapped[str] = mapped_column(String(12))  # pending|approved|rejected|expired
    reason: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
