"""AI voice interviews: one row per invitation, and the transcript of what was said."""
from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class AiInterview(HrTable, Base):
    __tablename__ = "ai_interviews"
    application_id: Mapped[int] = fk("hr.applications.id")
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # company local time (Asia/Dhaka)
    duration_minutes: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(12))  # invited | in_progress | completed | no_show | cancelled | failed
    link_nonce: Mapped[str] = mapped_column(String(32))  # the personal link is an HMAC of (id, nonce): nothing secret is stored
    questions: Mapped[list] = mapped_column(JSON)  # the exact questions asked, fixed when the invitation is created
    language: Mapped[str | None] = mapped_column(String(2))  # en | bn: chosen by the candidate on the first join, then fixed for the interview
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consent_version: Mapped[str | None] = mapped_column(String(10))
    room_name: Mapped[str | None] = mapped_column(String(60))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_reason: Mapped[str | None] = mapped_column(String(20))  # finished | time | human_requested | candidate_left | error
    invite_status: Mapped[str] = mapped_column(String(10))  # queued | sent | failed
    invite_attempts: Mapped[int] = mapped_column(Integer, default=0)
    reminder_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # the day-before reminder email
    created_by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AiInterviewTurn(HrTable, Base):
    __tablename__ = "ai_interview_turns"
    interview_id: Mapped[int] = fk("hr.ai_interviews.id")
    seq: Mapped[int] = mapped_column(Integer)
    speaker: Mapped[str] = mapped_column(String(10))  # agent | candidate
    question_id: Mapped[str | None] = mapped_column(String(10))
    text: Mapped[str] = mapped_column(Text)
    offset_ms: Mapped[int] = mapped_column(Integer)  # since the interview started
