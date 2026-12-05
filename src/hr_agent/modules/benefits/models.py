"""Dependants and claims (expense and medical). Receipts are files in encrypted storage (`core/storage.py`), never in the database."""
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB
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


class BenefitPlan(HrTable, Base):
    """A health or life insurance plan or an allowance scheme. Never edited: the HR manager closes it and adds a new one, so a run can
    always be worked out again from what people enrolled in."""
    __tablename__ = "benefit_plans"
    name: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(10))  # health | life | allowance
    employee_share: Mapped[int] = mapped_column(Integer, default=0)  # BDT a month per person covered (health: employee + dependants); 0 = company pays
    allowance: Mapped[int] = mapped_column(Integer, default=0)  # allowance schemes: BDT a month paid with salary (taxable)
    description: Mapped[str] = mapped_column(String(300))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class BenefitWindow(HrTable, Base):
    """The yearly enrolment window the HR manager opens; inside it people enrol or change without approval."""
    __tablename__ = "benefit_windows"
    opens_on: Mapped[date] = mapped_column(Date)
    closes_on: Mapped[date] = mapped_column(Date)
    opened_by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class BenefitEnrolment(HrTable, Base):
    """One person in one plan from a payroll month on. Outside a window it needs a life event or a recent join, and HR approves."""
    __tablename__ = "benefit_enrolments"
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id"), index=True)
    plan_id: Mapped[int] = fk("hr.benefit_plans.id")
    dependant_ids: Mapped[list] = mapped_column(JSONB, default=list)  # health: verified dependants covered
    nominees: Mapped[list] = mapped_column(JSONB, default=list)  # life: [{name, relation, share}] shares add up to 100
    action: Mapped[str] = mapped_column(String(5), default="join")  # join (or change cover) | leave (a marker row that ends cover)
    reason: Mapped[str] = mapped_column(String(12))  # window | life_event | joiner | leave
    event_note: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(10))  # pending | active | ended | rejected | cancelled | expired
    start_year: Mapped[int | None] = mapped_column(Integer)
    start_month: Mapped[int | None] = mapped_column(Integer)
    end_year: Mapped[int | None] = mapped_column(Integer)  # last month covered; None = ongoing
    end_month: Mapped[int | None] = mapped_column(Integer)
    approval_id: Mapped[int | None] = mapped_column(Integer, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
