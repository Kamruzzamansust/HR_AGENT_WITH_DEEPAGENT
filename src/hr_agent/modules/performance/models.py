"""Skills, reviews, PIPs and training."""
from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class Skill(HrTable, Base):
    __tablename__ = "skills"
    name: Mapped[str] = mapped_column(String(60), unique=True)
    category: Mapped[str] = mapped_column(String(30))


class EmployeeSkill(HrTable, Base):
    __tablename__ = "employee_skills"
    employee_id: Mapped[int] = fk("hr.employees.id")
    skill_id: Mapped[int] = fk("hr.skills.id")
    level: Mapped[int] = mapped_column(Integer)  # 1-5


class DesignationSkill(HrTable, Base):
    __tablename__ = "designation_skills"
    designation_id: Mapped[int] = fk("hr.designations.id")
    skill_id: Mapped[int] = fk("hr.skills.id")
    required_level: Mapped[int] = mapped_column(Integer)


class PerformanceReview(HrTable, Base):
    __tablename__ = "performance_reviews"
    employee_id: Mapped[int] = fk("hr.employees.id")
    cycle: Mapped[str] = mapped_column(String(20))  # 2026-H1 | PROBATION
    kpi_achievement_pct: Mapped[int] = mapped_column(Integer)
    rating: Mapped[int] = mapped_column(Integer)  # 1-5
    manager_comment: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(12))  # finalized


class Pip(HrTable, Base):
    __tablename__ = "pips"
    employee_id: Mapped[int] = fk("hr.employees.id")
    started_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(12))  # active|completed
    reason: Mapped[str] = mapped_column(String(200))


class TrainingProgram(HrTable, Base):
    __tablename__ = "training_programs"
    name: Mapped[str] = mapped_column(String(80), unique=True)
    category: Mapped[str] = mapped_column(String(30))
    mandatory: Mapped[bool] = mapped_column(Boolean)
    duration_hours: Mapped[int] = mapped_column(Integer)


class TrainingRecord(HrTable, Base):
    __tablename__ = "training_records"
    employee_id: Mapped[int] = fk("hr.employees.id")
    program_id: Mapped[int] = fk("hr.training_programs.id")
    status: Mapped[str] = mapped_column(String(12))  # completed|in_progress|not_started
    due_date: Mapped[date] = mapped_column(Date)
    completed_on: Mapped[date | None] = mapped_column(Date)
    assigned_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.employees.id"))  # null for records that came with the seed
