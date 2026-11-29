"""Voluntary, anonymous employee feedback.

`hr.feedback` has no employee column on purpose: a row holds a topic, a 1-5 rating, an optional short comment, the sentiment score computed from it, the department (only when that
department has at least 5 people) and the month. `hr.feedback_receipts` only records that someone submitted this month (one per person per month) and is not linked to a row.
"""
from datetime import date

from sqlalchemy import CheckConstraint, Date, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class Feedback(HrTable, Base):
    __tablename__ = "feedback"
    __table_args__ = (CheckConstraint("rating between 1 and 5", name="ck_feedback_rating"), {"schema": "hr"})
    month: Mapped[date] = mapped_column(Date, index=True)  # first day of the month; nothing finer is stored
    department_id: Mapped[int | None] = fk("hr.departments.id")  # NULL when the department is too small to be a group
    topic: Mapped[str] = mapped_column(String(20))
    rating: Mapped[int] = mapped_column(Integer)
    sentiment: Mapped[int | None] = mapped_column(Integer)  # lexicon score of the comment, -3 to 3; NULL when there is no comment
    comment: Mapped[str | None] = mapped_column(String(500))  # cleared after 90 days; never shown one by one


class FeedbackReceipt(HrTable, Base):
    __tablename__ = "feedback_receipts"
    __table_args__ = (UniqueConstraint("employee_id", "month", name="uq_feedback_receipt"), {"schema": "hr"})
    employee_id: Mapped[int] = fk("hr.employees.id")
    month: Mapped[date] = mapped_column(Date)
