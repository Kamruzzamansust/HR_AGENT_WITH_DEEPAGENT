"""Salary structures, history and payroll runs. A run moves draft -> validated -> approved -> handed_to_finance; after hand-off nothing in it can change (database trigger)."""
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, UniqueConstraint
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
    records_hash: Mapped[str | None] = mapped_column(String(64))  # set at validation; checked at approval and hand-off
    prepared_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.employees.id"))
    prepared_at: Mapped[datetime | None] = mapped_column(DateTime)
    validated_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.employees.id"))
    validated_at: Mapped[datetime | None] = mapped_column(DateTime)
    approved_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.employees.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    handed_off_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.employees.id"))
    handed_off_at: Mapped[datetime | None] = mapped_column(DateTime)


class PayrollRecord(HrTable, Base):
    __tablename__ = "payroll_records"
    __table_args__ = (UniqueConstraint("run_id", "employee_id"), {"schema": "hr"})
    run_id: Mapped[int] = fk("hr.payroll_runs.id")
    employee_id: Mapped[int] = fk("hr.employees.id")
    gross: Mapped[int] = mapped_column(Integer)
    days_unpaid: Mapped[int] = mapped_column(Integer, default=0)
    overtime_minutes: Mapped[int] = mapped_column(Integer, default=0)
    overtime_pay: Mapped[int] = mapped_column(Integer, default=0)
    absence_deduction: Mapped[int] = mapped_column(Integer, default=0)
    tax: Mapped[int] = mapped_column(Integer, default=0)
    other_deduction: Mapped[int] = mapped_column(Integer, default=0)
    net_pay: Mapped[int] = mapped_column(Integer)
