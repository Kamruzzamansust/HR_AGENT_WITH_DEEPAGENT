"""Skills, reviews, review cycles and goals, PIPs and training."""
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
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
    manager_comment: Mapped[str] = mapped_column(String(1000))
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
    cost: Mapped[int] = mapped_column(Integer, server_default="0")  # BDT per person, counted against the department's training budget
    provider: Mapped[str | None] = mapped_column(String(80))


class TrainingRecord(HrTable, Base):
    __tablename__ = "training_records"
    employee_id: Mapped[int] = fk("hr.employees.id")
    program_id: Mapped[int] = fk("hr.training_programs.id")
    status: Mapped[str] = mapped_column(String(12))  # completed|in_progress|not_started
    due_date: Mapped[date] = mapped_column(Date)
    completed_on: Mapped[date | None] = mapped_column(Date)
    assigned_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.employees.id"))  # null for records that came with the seed
    cost: Mapped[int | None] = mapped_column(Integer)  # the programme's cost when an enrolment was approved (budget spend); null when HR assigned it
    enrolment_approval_id: Mapped[int | None] = mapped_column(Integer)
    certificate_file: Mapped[str | None] = mapped_column(String(200))  # storage:certificates/<hex>.<ext>, encrypted at rest
    certificate_expires: Mapped[date | None] = mapped_column(Date)


class ReviewCycle(HrTable, Base):
    """A review round (e.g. 2027-H1). draft -> open (goals, self and manager reviews) -> calibration (HR manager sets final ratings) -> closed."""
    __tablename__ = "review_cycles"
    code: Mapped[str] = mapped_column(String(20), unique=True)  # becomes performance_reviews.cycle when the cycle closes
    name: Mapped[str] = mapped_column(String(80))
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    self_due: Mapped[date] = mapped_column(Date)
    manager_due: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(12))  # draft|open|calibration|closed
    created_by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ReviewForm(HrTable, Base):
    """One person's review in one cycle. The reviewer is the manager at the time the cycle opened."""
    __tablename__ = "review_forms"
    __table_args__ = (UniqueConstraint("cycle_id", "employee_id"), {"schema": "hr"})
    cycle_id: Mapped[int] = fk("hr.review_cycles.id")
    employee_id: Mapped[int] = fk("hr.employees.id")
    manager_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.employees.id"))
    status: Mapped[str] = mapped_column(String(14))  # self_review|manager_review|calibration|finalized
    self_rating: Mapped[int | None] = mapped_column(Integer)  # 1-5
    self_comment: Mapped[str | None] = mapped_column(String(1000))
    self_submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    kpi_achievement_pct: Mapped[int | None] = mapped_column(Integer)
    manager_rating: Mapped[int | None] = mapped_column(Integer)
    manager_comment: Mapped[str | None] = mapped_column(String(1000))
    manager_submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    final_rating: Mapped[int | None] = mapped_column(Integer)  # set by the HR manager in calibration, never by the assistant
    calibration_note: Mapped[str | None] = mapped_column(String(300))
    calibrated_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.employees.id"))


class Goal(HrTable, Base):
    __tablename__ = "goals"
    __table_args__ = (Index("ix_goals_employee_cycle", "employee_id", "cycle_id"), {"schema": "hr"})
    employee_id: Mapped[int] = fk("hr.employees.id")
    cycle_id: Mapped[int] = fk("hr.review_cycles.id")
    title: Mapped[str] = mapped_column(String(120))
    measure: Mapped[str] = mapped_column(String(200))  # how success is measured
    weight: Mapped[int] = mapped_column(Integer)  # percent; a person's goals in a cycle add up to at most 100
    progress: Mapped[int] = mapped_column(Integer)  # 0-100
    status: Mapped[str] = mapped_column(String(10))  # active|done|dropped
    created_by_id: Mapped[int] = fk("hr.employees.id")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    parent_goal_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hr.goals.id", ondelete="SET NULL"))  # cascading: one of the manager's goals in the same cycle


class GoalCheckin(HrTable, Base):
    """A progress update on a goal, by its owner or their manager. The latest one sets the goal's progress."""
    __tablename__ = "goal_checkins"
    goal_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.goals.id", ondelete="CASCADE"), index=True)
    progress: Mapped[int] = mapped_column(Integer)  # 0-100
    note: Mapped[str] = mapped_column(String(500))
    by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ContinuousFeedback(HrTable, Base):
    """A short note from one colleague to another (recognition or a suggestion). Seen by the receiver and their manager.
    Not the anonymous pulse feedback (hr.feedback), which never holds an employee id."""
    __tablename__ = "continuous_feedback"
    giver_id: Mapped[int] = fk("hr.employees.id")
    receiver_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id"), index=True)
    kind: Mapped[str] = mapped_column(String(12))  # recognition | suggestion
    text: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class FeedbackRequest(HrTable, Base):
    """360 feedback: in a review cycle, the reviewing manager asks a colleague about a person. The person sees the answers without names,
    and only when at least MIN_360_ANSWERS have answered; the manager and HR see them with names."""
    __tablename__ = "feedback_requests"
    __table_args__ = (UniqueConstraint("cycle_id", "subject_id", "respondent_id"), {"schema": "hr"})
    cycle_id: Mapped[int] = fk("hr.review_cycles.id")
    subject_id: Mapped[int] = fk("hr.employees.id")
    respondent_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id"), index=True)
    requested_by_id: Mapped[int] = fk("hr.employees.id")
    status: Mapped[str] = mapped_column(String(10))  # requested | submitted | declined
    strengths: Mapped[str | None] = mapped_column(String(1000))
    improve: Mapped[str | None] = mapped_column(String(1000))
    rating: Mapped[int | None] = mapped_column(Integer)  # 1-5, optional
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TrainingBudget(HrTable, Base):
    """A department's training budget for a calendar year (BDT), set by the HR manager. Spend = the cost of approved enrolments that year."""
    __tablename__ = "training_budgets"
    __table_args__ = (UniqueConstraint("department_id", "year"), {"schema": "hr"})
    department_id: Mapped[int] = fk("hr.departments.id")
    year: Mapped[int] = mapped_column(Integer)
    amount: Mapped[int] = mapped_column(Integer)
    set_by_id: Mapped[int] = fk("hr.employees.id")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

