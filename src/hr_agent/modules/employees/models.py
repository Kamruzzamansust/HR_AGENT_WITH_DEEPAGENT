"""Organisation and people master data: departments, designations, shifts, holidays, employees, login users, history, documents."""
from datetime import date, time

from sqlalchemy import Date, Integer, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class Department(HrTable, Base):
    __tablename__ = "departments"
    code: Mapped[str] = mapped_column(String(10), unique=True)
    name: Mapped[str] = mapped_column(String(80))


class Designation(HrTable, Base):
    __tablename__ = "designations"
    title: Mapped[str] = mapped_column(String(80))
    department_id: Mapped[int | None] = fk("hr.departments.id")
    level: Mapped[int] = mapped_column(Integer)  # 1 staff, 2 senior, 3 manager, 4 head, 5 ceo
    gross_min: Mapped[int] = mapped_column(Integer)
    gross_max: Mapped[int] = mapped_column(Integer)


class Shift(HrTable, Base):
    __tablename__ = "shifts"
    name: Mapped[str] = mapped_column(String(40))
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)


class Holiday(HrTable, Base):
    __tablename__ = "holidays"
    holiday_date: Mapped[date] = mapped_column(Date, unique=True)
    name: Mapped[str] = mapped_column(String(80))


class Employee(HrTable, Base):
    __tablename__ = "employees"
    code: Mapped[str] = mapped_column(String(12), unique=True)  # EMP-102
    full_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(120), unique=True)
    phone: Mapped[str] = mapped_column(String(30))  # fake placeholder
    gender: Mapped[str] = mapped_column(String(10))
    date_of_birth: Mapped[date] = mapped_column(Date)
    department_id: Mapped[int | None] = fk("hr.departments.id")
    designation_id: Mapped[int] = fk("hr.designations.id")
    manager_id: Mapped[int | None] = fk("hr.employees.id")
    shift_id: Mapped[int | None] = fk("hr.shifts.id")
    work_location: Mapped[str] = mapped_column(String(30))
    join_date: Mapped[date] = mapped_column(Date)
    employment_type: Mapped[str] = mapped_column(String(20))  # permanent | contract
    status: Mapped[str] = mapped_column(String(20))  # active | probation | onboarding | resigned
    probation_end: Mapped[date | None] = mapped_column(Date)
    contract_end: Mapped[date | None] = mapped_column(Date)
    exit_date: Mapped[date | None] = mapped_column(Date)
    nid_number: Mapped[str] = mapped_column(String(40))  # [FAKE-NID-xxxx]
    tin_number: Mapped[str] = mapped_column(String(40))  # [FAKE-TIN-xxxx]
    bank_account: Mapped[str] = mapped_column(String(40))  # [FAKE-ACCT-xxxx]


class AppUser(HrTable, Base):
    """Login identity + role. Auth itself (OIDC) comes later."""
    __tablename__ = "users"
    employee_id: Mapped[int] = fk("hr.employees.id")
    email: Mapped[str] = mapped_column(String(120), unique=True)
    role: Mapped[str] = mapped_column(String(20))  # employee|manager|hr_executive|hr_manager|payroll_officer|sysadmin


class EmploymentHistory(HrTable, Base):
    __tablename__ = "employment_history"
    employee_id: Mapped[int] = fk("hr.employees.id")
    event_type: Mapped[str] = mapped_column(String(20))  # join|promotion|transfer|resignation
    effective_date: Mapped[date] = mapped_column(Date)
    from_designation_id: Mapped[int | None] = fk("hr.designations.id")
    to_designation_id: Mapped[int | None] = fk("hr.designations.id")
    from_department_id: Mapped[int | None] = fk("hr.departments.id")
    to_department_id: Mapped[int | None] = fk("hr.departments.id")
    note: Mapped[str | None] = mapped_column(String(200))


class EmployeeDocument(HrTable, Base):
    __tablename__ = "employee_documents"
    employee_id: Mapped[int] = fk("hr.employees.id")
    doc_type: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(10))  # received | missing
    expires_on: Mapped[date | None] = mapped_column(Date)
