"""Letter templates (versioned, edited by the HR manager) and letters drafted from them (stage S4)."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class LetterTemplate(HrTable, Base):
    """One version of a template. Saving makes a new version and retires the older ones; issued letters keep the version they used."""
    __tablename__ = "letter_templates"
    __table_args__ = (UniqueConstraint("key", "version"), {"schema": "hr"})
    key: Mapped[str] = mapped_column(String(40))
    version: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(80))
    body: Mapped[str] = mapped_column(Text)  # plain text with {{ placeholder }} only
    fields: Mapped[list] = mapped_column(JSONB, default=list)  # [{name, label}] the drafter fills in
    requires_signature: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Letter(HrTable, Base):
    """A letter for one person: drafted by HR, approved by the HR manager, then issued as a PDF (and signed when the template asks)."""
    __tablename__ = "letters"
    employee_id: Mapped[int] = fk("hr.employees.id")
    template_id: Mapped[int] = fk("hr.letter_templates.id")
    fields: Mapped[dict] = mapped_column(JSONB, default=dict)
    body: Mapped[str] = mapped_column(Text)  # the text as approved: the PDF is made from this
    status: Mapped[str] = mapped_column(String(10))  # pending | issued | rejected | cancelled | expired
    approval_id: Mapped[int | None] = mapped_column(Integer, index=True)
    storage_key: Mapped[str | None] = mapped_column(String(80))
    sha256: Mapped[str | None] = mapped_column(String(64))
    signature_id: Mapped[int | None] = mapped_column(Integer)
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    drafted_by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
