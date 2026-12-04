"""Organisation and people master data: departments, designations, shifts, holidays, employees, login users, history, documents."""
from datetime import date, datetime, time

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Time, UniqueConstraint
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
    status: Mapped[str] = mapped_column(String(20))  # active | probation | onboarding | resigned | terminated
    probation_end: Mapped[date | None] = mapped_column(Date)
    contract_end: Mapped[date | None] = mapped_column(Date)
    exit_date: Mapped[date | None] = mapped_column(Date)
    nid_number: Mapped[str] = mapped_column(String(255))  # encrypted (core/crypto.py); seed values are [FAKE-NID-xxxx]
    tin_number: Mapped[str] = mapped_column(String(255))  # encrypted
    bank_account: Mapped[str] = mapped_column(String(255))  # encrypted
    bank_account_index: Mapped[str | None] = mapped_column(String(64), index=True)  # blind index: finds shared accounts without decrypting


class AppUser(HrTable, Base):
    """Login identity + role. The company IdP (OIDC) proves the email; this row says who it is and what they may do."""
    __tablename__ = "users"
    employee_id: Mapped[int] = fk("hr.employees.id")
    email: Mapped[str] = mapped_column(String(120), unique=True)
    role: Mapped[str] = mapped_column(String(20))  # employee|manager|hr_executive|hr_manager|payroll_officer|sysadmin
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="true")  # false: the login is refused even while the employee record is current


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


class Assignment(HrTable, Base):
    """Effective-dated job record (S1): where the person worked, as what, for whom, on which default shift, from `valid_from` to `valid_to`
    (null: still in force). One row in force per day; written only through `employees/history.py`. `hr.employees` holds today's values."""
    __tablename__ = "assignments"
    __table_args__ = (UniqueConstraint("employee_id", "valid_from", name="uq_assignments_employee_from"),
                      Index("ix_assignments_employee_valid", "employee_id", "valid_from", "valid_to"), {"schema": "hr"})
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id", ondelete="CASCADE"))  # the person's own records
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)
    department_id: Mapped[int | None] = fk("hr.departments.id")
    designation_id: Mapped[int] = fk("hr.designations.id")
    manager_id: Mapped[int | None] = fk("hr.employees.id")
    shift_id: Mapped[int | None] = fk("hr.shifts.id")
    work_location: Mapped[str] = mapped_column(String(30))
    reason: Mapped[str] = mapped_column(String(40))  # join | transfer | promotion | correction | backfill
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class EmployeeDocument(HrTable, Base):
    __tablename__ = "employee_documents"
    __table_args__ = (UniqueConstraint("employee_id", "doc_type", name="uq_employee_documents_employee_doc_type"), {"schema": "hr"})
    employee_id: Mapped[int] = fk("hr.employees.id")
    doc_type: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(10))  # received | missing
    expires_on: Mapped[date | None] = mapped_column(Date)
    storage_key: Mapped[str | None] = mapped_column(String(80))  # the encrypted file in core/storage.py; None = recorded without a file
    file_name: Mapped[str | None] = mapped_column(String(120))
    content_type: Mapped[str | None] = mapped_column(String(40))
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    uploaded_by_id: Mapped[int | None] = fk("hr.employees.id")
    uploaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
