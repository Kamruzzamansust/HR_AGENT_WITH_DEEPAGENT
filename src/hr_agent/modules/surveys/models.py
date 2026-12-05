"""Anonymous engagement surveys (stage S4), the same design as `modules/feedback`.

`hr.survey_responses` has no employee column, no time and no link to a receipt: a row holds the survey, the department (only when that
department has at least 5 current people) and the answers. `hr.survey_receipts` only records that a person answered a survey (one per
person per survey); its key is (survey, employee) with no id or time, so it cannot be lined up with a response by order.
"""
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class Survey(HrTable, Base):
    __tablename__ = "surveys"
    title: Mapped[str] = mapped_column(String(120))
    intro: Mapped[str] = mapped_column(Text, default="")
    questions: Mapped[list] = mapped_column(JSONB)  # [{key, kind: rating | enps | comment, text}]
    status: Mapped[str] = mapped_column(String(8))  # draft | open | closed
    opens_on: Mapped[date | None] = mapped_column(Date)
    closes_on: Mapped[date] = mapped_column(Date)  # last day to answer; results only after it
    created_by_id: Mapped[int] = fk("hr.employees.id")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SurveyResponse(HrTable, Base):
    __tablename__ = "survey_responses"
    survey_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.surveys.id", ondelete="CASCADE"), index=True)
    department_id: Mapped[int | None] = fk("hr.departments.id")  # NULL when the department is too small to be a group
    answers: Mapped[dict] = mapped_column(JSONB)  # {key: 1-5 | 0-10 | screened comment}; comments cleared 90 days after the survey closes


class SurveyReceipt(Base):
    __tablename__ = "survey_receipts"
    __table_args__ = {"schema": "hr"}
    survey_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.surveys.id", ondelete="CASCADE"), primary_key=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("hr.employees.id"), primary_key=True)
