"""Vacancies, candidates, applications, interviews, screening batches, drafted candidate messages, offers and careers-page applications."""
from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class JobVacancy(HrTable, Base):
    __tablename__ = "job_vacancies"
    code: Mapped[str] = mapped_column(String(12), unique=True)
    title: Mapped[str] = mapped_column(String(80))
    department_id: Mapped[int] = fk("hr.departments.id")
    hiring_manager_id: Mapped[int] = fk("hr.employees.id")
    openings: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(15))  # open|closed|on_hold
    required_skills: Mapped[list] = mapped_column(JSON)
    min_experience_years: Mapped[int] = mapped_column(Integer)
    salary_min: Mapped[int] = mapped_column(Integer)
    salary_max: Mapped[int] = mapped_column(Integer)
    opened_on: Mapped[date] = mapped_column(Date)


class Candidate(HrTable, Base):
    __tablename__ = "candidates"
    full_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(120), unique=True)
    phone: Mapped[str] = mapped_column(String(30))
    source: Mapped[str] = mapped_column(String(30))
    profile: Mapped[dict] = mapped_column(JSON)  # structured source for rendering the CV file
    cv_file: Mapped[str | None] = mapped_column(String(200))  # set when CV files are generated


class Application(HrTable, Base):
    __tablename__ = "applications"
    vacancy_id: Mapped[int] = fk("hr.job_vacancies.id")
    candidate_id: Mapped[int] = fk("hr.candidates.id")
    status: Mapped[str] = mapped_column(String(15))  # applied|shortlisted|interview|rejected|offered
    applied_on: Mapped[date] = mapped_column(Date)
    match_score: Mapped[int | None] = mapped_column(Integer)  # filled by the agent
    missing_skills: Mapped[list | None] = mapped_column(JSON)
    screening_summary: Mapped[str | None] = mapped_column(Text)
    rubric_version: Mapped[str | None] = mapped_column(String(12))  # which scoring rubric produced match_score
    screened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    extracted: Mapped[dict | None] = mapped_column(JSON)  # closed-vocabulary facts only: skills, years, degree level, ocr
    screening_flags: Mapped[list | None] = mapped_column(JSON)  # e.g. hidden_text, injection_phrase: needs human review
    cv_file: Mapped[str | None] = mapped_column(String(200))  # the CV sent with this application; null means the candidate's (seed) CV


class ScreeningBatch(HrTable, Base):
    """One async CV-screening run for a vacancy. Progress counters are updated by the workers."""
    __tablename__ = "screening_batches"
    __table_args__ = (Index("uq_one_active_batch", "vacancy_id", unique=True, postgresql_where=text("status in ('queued','running')")), {"schema": "hr"})  # one run per vacancy at a time
    vacancy_id: Mapped[int] = fk("hr.job_vacancies.id")
    requested_by_id: Mapped[int] = fk("hr.employees.id")
    status: Mapped[str] = mapped_column(String(10))  # queued|running|done|failed
    total: Mapped[int] = mapped_column(Integer)
    done: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    rubric_version: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CandidateMessage(HrTable, Base):
    """Drafted candidate emails. Created only when an approver approves a decision; sending is a separate human step."""
    __tablename__ = "candidate_messages"
    application_id: Mapped[int] = fk("hr.applications.id")
    kind: Mapped[str] = mapped_column(String(20))  # rejection|offer_next_steps
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(15))  # ready_to_send|sent
    approval_id: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Interview(HrTable, Base):
    __tablename__ = "interviews"
    application_id: Mapped[int] = fk("hr.applications.id")
    interviewer_id: Mapped[int] = fk("hr.employees.id")
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    mode: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(12))  # scheduled|completed
    rating: Mapped[int | None] = mapped_column(Integer)
    feedback: Mapped[str | None] = mapped_column(String(300))


class Offer(HrTable, Base):
    """One job offer: its terms (approved by the HR manager), the letter sent to the candidate, and their answer through a personal link.
    The link is `<offer id>.<HMAC(secret, id, nonce)>` (like the interview link): nothing secret is stored."""
    __tablename__ = "offers"
    __table_args__ = (Index("uq_one_live_offer", "application_id", unique=True, postgresql_where=text("status in ('approved','sent','accepted')")), {"schema": "hr"})
    application_id: Mapped[int] = fk("hr.applications.id")
    designation_id: Mapped[int] = fk("hr.designations.id")
    monthly_gross: Mapped[int] = mapped_column(Integer)  # BDT
    start_date: Mapped[date] = mapped_column(Date)
    probation_months: Mapped[int] = mapped_column(Integer)
    respond_by: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(10))  # approved | sent | accepted | declined | withdrawn | hired
    letter: Mapped[str] = mapped_column(Text)  # the exact text sent
    link_nonce: Mapped[str] = mapped_column(String(32))
    approval_id: Mapped[int] = mapped_column(Integer)
    send_attempts: Mapped[int] = mapped_column(Integer, default=0)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    employee_id: Mapped[int | None] = fk("hr.employees.id")  # set when HR creates the employee record from the accepted offer
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CareerApplication(HrTable, Base):
    """An application from the public careers page, held until the applicant confirms their email. Only then does it become a candidate and an
    application HR sees. Unconfirmed ones (and their CV file) are deleted after CAREERS_CONFIRM_HOURS."""
    __tablename__ = "career_applications"
    vacancy_id: Mapped[int] = fk("hr.job_vacancies.id")
    full_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(30))
    cv_file: Mapped[str] = mapped_column(String(200))  # storage:cvs/<hex>.<ext>, encrypted at rest
    consent_version: Mapped[str] = mapped_column(String(10))
    link_nonce: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(10))  # pending | confirmed
    application_id: Mapped[int | None] = fk("hr.applications.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

