"""Salary structures, history and payroll runs. A run moves draft -> validated -> approved -> handed_to_finance; after hand-off nothing in it can change (database trigger)."""
from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class SalaryStructure(HrTable, Base):
    __tablename__ = "salary_structures"
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id"), unique=True)
    basic: Mapped[int] = mapped_column(Integer)
    house_rent: Mapped[int] = mapped_column(Integer)
    medical: Mapped[int] = mapped_column(Integer)
    conveyance: Mapped[int] = mapped_column(Integer)
    gross: Mapped[int] = mapped_column(Integer)
    effective_from: Mapped[date] = mapped_column(Date)


class SalaryHistory(HrTable, Base):
    __tablename__ = "salary_history"
    employee_id: Mapped[int] = fk("hr.employees.id")
    effective_date: Mapped[date] = mapped_column(Date)
    old_gross: Mapped[int | None] = mapped_column(Integer)
    new_gross: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(80))


class PayrollRun(HrTable, Base):
    __tablename__ = "payroll_runs"
    __table_args__ = (UniqueConstraint("year", "month"), {"schema": "hr"})
    year: Mapped[int] = mapped_column(Integer)
    month: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20))  # draft|validated|approved|handed_to_finance
    rules_version: Mapped[str | None] = mapped_column(String(40))  # which pay rules produced the numbers
    policy_version: Mapped[int | None] = mapped_column(Integer)  # the pay policy (structure, provident fund) the records were made with
    records_hash: Mapped[str | None] = mapped_column(String(64))  # set at validation; checked at approval and hand-off
    prepared_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.employees.id"))
    prepared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    validated_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.employees.id"))
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.employees.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    handed_off_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.employees.id"))
    handed_off_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PayrollRecord(HrTable, Base):
    __tablename__ = "payroll_records"
    __table_args__ = (UniqueConstraint("run_id", "employee_id"), {"schema": "hr"})
    run_id: Mapped[int] = fk("hr.payroll_runs.id")
    employee_id: Mapped[int] = fk("hr.employees.id")
    gross: Mapped[int] = mapped_column(Integer)
    days_unpaid: Mapped[float] = mapped_column(Float, default=0)  # absent days, half-day absences (0.5) and unpaid leave
    overtime_minutes: Mapped[int] = mapped_column(Integer, default=0)
    overtime_pay: Mapped[int] = mapped_column(Integer, default=0)
    absence_deduction: Mapped[int] = mapped_column(Integer, default=0)
    tax: Mapped[int] = mapped_column(Integer, default=0)
    other_deduction: Mapped[int] = mapped_column(Integer, default=0)  # approved deduction adjustments (recoveries)
    additions: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # approved earning adjustments (bonuses, arrears)
    pf_employee: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # provident fund, deducted from pay
    pf_employer: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # provident fund, the company's share (not in net pay)
    net_pay: Mapped[int] = mapped_column(Integer)


class PayPolicy(HrTable, Base):
    """The company's pay policy: which benefits it offers and their numbers (see `policy.py`). Every change is a new row; the newest is in force."""
    __tablename__ = "pay_policies"
    version: Mapped[int] = mapped_column(Integer, unique=True)
    policy: Mapped[dict] = mapped_column(JSONB)
    set_by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PayrollAdjustment(HrTable, Base):
    """A one-off line for one person and month (a bonus, an arrear, a recovery). Lines asked for together share one approval request."""
    __tablename__ = "payroll_adjustments"
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id"), index=True)
    year: Mapped[int] = mapped_column(Integer)
    month: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(24))
    amount: Mapped[int] = mapped_column(Integer)  # always positive; the kind says whether it is paid or deducted
    note: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(10))  # pending | approved | rejected
    approval_id: Mapped[int | None] = mapped_column(Integer, index=True)  # None: at or below the approval limit, counted at once
    created_by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Loan(HrTable, Base):
    """A staff loan or salary advance: paid with salary, repaid in equal monthly deductions (`loans.py`). Interest-free."""
    __tablename__ = "loans"
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id"), index=True)
    amount: Mapped[int] = mapped_column(Integer)
    months: Mapped[int] = mapped_column(Integer)
    instalment: Mapped[int] = mapped_column(Integer)  # the last instalment takes the rounding remainder
    reason: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(10))  # pending | approved | rejected | cancelled | expired
    approval_id: Mapped[int | None] = mapped_column(Integer, index=True)
    first_year: Mapped[int | None] = mapped_column(Integer)  # the month the money is paid; instalments start the month after
    first_month: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FinalSettlement(HrTable, Base):
    """A leaver's final settlement statement, worked out from the pay policy and approved by the HR manager. Finance pays it."""
    __tablename__ = "final_settlements"
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id"), index=True)
    separation_type: Mapped[str] = mapped_column(String(20))
    last_working_day: Mapped[date] = mapped_column(Date)
    lines: Mapped[dict] = mapped_column(JSONB)
    total: Mapped[int] = mapped_column(Integer)
    policy_version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10))  # pending | approved | rejected
    approval_id: Mapped[int] = mapped_column(Integer)
    prepared_by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PfReturn(HrTable, Base):
    """The provident fund's return for one income year (July to June), credited once to every member's balance."""
    __tablename__ = "pf_returns"
    fund_year: Mapped[str] = mapped_column(String(7), unique=True)  # 2025-26
    rate: Mapped[float] = mapped_column(Float)  # percent
    members: Mapped[int] = mapped_column(Integer)
    total: Mapped[int] = mapped_column(Integer)
    credited_by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PfCredit(HrTable, Base):
    __tablename__ = "pf_credits"
    __table_args__ = (UniqueConstraint("return_id", "employee_id"), {"schema": "hr"})
    return_id: Mapped[int] = fk("hr.pf_returns.id")
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id"), index=True)
    own: Mapped[int] = mapped_column(Integer)  # return on the person's own share
    company: Mapped[int] = mapped_column(Integer)  # return on the company's share (paid out only once vested)


class TaxYear(HrTable, Base):
    """Salary tax rules for one income year (July to June): slabs, thresholds, exemption, rebate, minimum tax. Set by people, never in code."""
    __tablename__ = "tax_years"
    code: Mapped[str] = mapped_column(String(7), unique=True)  # 2026-27
    rules: Mapped[dict] = mapped_column(JSONB)
    source: Mapped[str] = mapped_column(String(300))  # where the numbers come from (the Finance Act, an NBR circular)
    set_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.employees.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class TaxProfile(HrTable, Base):
    """What changes one person's tax in a year: their threshold category and the investment they declared for the rebate."""
    __tablename__ = "tax_profiles"
    __table_args__ = (UniqueConstraint("employee_id", "tax_year"), {"schema": "hr"})
    employee_id: Mapped[int] = fk("hr.employees.id")
    tax_year: Mapped[str] = mapped_column(String(7))
    category: Mapped[str | None] = mapped_column(String(20))  # None: from gender and age
    parent_of_disabled: Mapped[bool] = mapped_column(Boolean, default=False)
    declared_investment: Mapped[int] = mapped_column(Integer, default=0)
    set_by_id: Mapped[int] = fk("hr.employees.id")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PaymentDetail(HrTable, Base):
    """How a person is paid: bank transfer (BEFTN: branch routing number; the account number stays encrypted on the employee) or a mobile
    wallet. Changed only through an approved request, since a changed account is the classic payroll fraud."""
    __tablename__ = "payment_details"
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id"), unique=True)
    method: Mapped[str] = mapped_column(String(10))  # bank | bkash | nagad | rocket
    routing_number: Mapped[str | None] = mapped_column(String(9))  # 9-digit BEFTN branch routing number; not secret
    wallet_number: Mapped[str | None] = mapped_column(String(255))  # encrypted (core/crypto.py)
    wallet_index: Mapped[str | None] = mapped_column(String(64), index=True)  # keyed blind index: one wallet is never two people's
    approval_id: Mapped[int | None] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PaymentFile(HrTable, Base):
    """A salary payment file for a handed-off run. Requested by payroll, approved by the HR manager, downloaded once by the requester."""
    __tablename__ = "payment_files"
    run_id: Mapped[int] = fk("hr.payroll_runs.id")
    kind: Mapped[str] = mapped_column(String(10))  # bank | wallet
    status: Mapped[str] = mapped_column(String(12))  # pending | approved | rejected | downloaded | stale (details changed: ask again)
    people: Mapped[int] = mapped_column(Integer)
    total: Mapped[int] = mapped_column(Integer)
    approval_id: Mapped[int | None] = mapped_column(Integer)
    requested_by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    downloaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sha256: Mapped[str | None] = mapped_column(String(64))  # of the file handed out, so a copy can be checked later
    content_hash: Mapped[str | None] = mapped_column(String(64))  # keyed hash of every line at request: approval and download must see the same


class WppfYear(HrTable, Base):
    """One year's Workers' Profit Participation Fund allocation, approved by the HR manager. Payment is outside payroll."""
    __tablename__ = "wppf_years"
    fund_year: Mapped[str] = mapped_column(String(7), unique=True)
    net_profit: Mapped[int] = mapped_column(BigInteger)  # BDT; can pass 2 billion
    contribution: Mapped[int] = mapped_column(BigInteger)
    participation: Mapped[int] = mapped_column(BigInteger)
    welfare: Mapped[int] = mapped_column(BigInteger)
    foundation: Mapped[int] = mapped_column(BigInteger)
    cash: Mapped[int] = mapped_column(BigInteger)  # the part of the participation fund paid out now
    members: Mapped[int] = mapped_column(Integer)
    share: Mapped[int] = mapped_column(Integer)
    policy_version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10))  # pending | approved | rejected
    approval_id: Mapped[int | None] = mapped_column(Integer)
    proposed_by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class WppfShare(HrTable, Base):
    __tablename__ = "wppf_shares"
    __table_args__ = (UniqueConstraint("wppf_id", "employee_id"), {"schema": "hr"})
    wppf_id: Mapped[int] = fk("hr.wppf_years.id")
    employee_id: Mapped[int] = fk("hr.employees.id")
    amount: Mapped[int] = mapped_column(Integer)


class GratuityPosting(HrTable, Base):
    """The gratuity provision the journal posted for a month: the next month posts its liability less this one, so the account never drifts."""
    __tablename__ = "gratuity_postings"
    __table_args__ = (UniqueConstraint("year", "month"), {"schema": "hr"})
    year: Mapped[int] = mapped_column(Integer)
    month: Mapped[int] = mapped_column(Integer)
    liability: Mapped[int] = mapped_column(BigInteger)  # the provision at the month end, as posted
    previous: Mapped[int] = mapped_column(BigInteger)  # the posted figure it moved from (0 for the first posting: the opening balance)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
