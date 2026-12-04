"""Dependants and claims (expense and medical). Receipts are files in encrypted storage (`core/storage.py`), never in the database."""
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class Dependant(HrTable, Base):
    """A spouse or child an employee registers; HR verifies it before medical claims can name them."""
    __tablename__ = "dependants"
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id", ondelete="CASCADE"), index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    relation: Mapped[str] = mapped_column(String(10))  # spouse | child
    birth_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(10))  # pending | verified | rejected | removed
    verified_by_id: Mapped[int | None] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Claim(HrTable, Base):
    """Money an employee spent for work (expense) or on medical care (medical), paid back with salary once approved."""
    __tablename__ = "claims"
    __table_args__ = (Index("uq_claims_open_receipt", "receipt_hash", unique=True, postgresql_where=text("status in ('pending','approved')")),
                      {"schema": "hr"})
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))  # expense | medical
    category: Mapped[str] = mapped_column(String(20))  # expense: travel | meals | phone | supplies | other; medical: consultation | medicine | test | hospital | other
    dependant_id: Mapped[int | None] = fk("hr.dependants.id")  # medical, for a registered dependant; None = the employee
    spent_on: Mapped[date] = mapped_column(Date)
    amount: Mapped[int] = mapped_column(Integer)  # BDT
    description: Mapped[str] = mapped_column(String(200))
    receipt_file: Mapped[str] = mapped_column(String(80))  # storage:<key>.<ext>
    receipt_hash: Mapped[str] = mapped_column(String(64))  # keyed hash of the bytes: the same receipt is never claimed twice
    status: Mapped[str] = mapped_column(String(10))  # pending | approved | rejected | cancelled | expired
    stage: Mapped[str] = mapped_column(String(10))  # manager | hr: who decides now
    approval_id: Mapped[int | None] = mapped_column(Integer, index=True)
    pay_year: Mapped[int | None] = mapped_column(Integer)
    pay_month: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
