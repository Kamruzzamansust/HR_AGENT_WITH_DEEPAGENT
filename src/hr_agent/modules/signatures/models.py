"""Internal e-signature requests (stage S4): one person signs one exact file (letter or policy version)."""
from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class SignatureRequest(HrTable, Base):
    """Evidence of acceptance, not a licensed-CA digital signature (ICT Act 2006): the file's SHA-256, the typed name, the one-time code check,
    the time, the login and the address it came from. Once signed nothing here changes."""
    __tablename__ = "signature_requests"
    __table_args__ = (Index("uq_signature_open", "kind", "subject_id", "employee_id", unique=True, postgresql_where=text("status in ('pending','signed')")),
                      {"schema": "hr"})
    kind: Mapped[str] = mapped_column(String(10))  # letter | policy
    subject_id: Mapped[int] = mapped_column(Integer)
    employee_id: Mapped[int] = fk("hr.employees.id")
    title: Mapped[str] = mapped_column(String(200))
    document_sha256: Mapped[str] = mapped_column(String(64))  # of the exact bytes shown to the signer
    status: Mapped[str] = mapped_column(String(10))  # pending | signed | cancelled
    code_hash: Mapped[str | None] = mapped_column(String(64))  # HMAC of the current one-time code; cleared when used or locked
    code_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    code_attempts: Mapped[int] = mapped_column(Integer, default=0)
    codes_sent: Mapped[int] = mapped_column(Integer, default=0)  # in the current hour
    codes_window_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    code_notification_id: Mapped[int | None] = mapped_column(Integer)  # the notice that carried the code: blanked once used
    signed_name: Mapped[str | None] = mapped_column(String(100))
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    signed_user_id: Mapped[int | None] = mapped_column(Integer)
    signed_from: Mapped[str | None] = mapped_column(String(45))  # client address
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
