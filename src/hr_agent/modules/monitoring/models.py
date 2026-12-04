"""Findings raised by the scheduled monitors, compliance checks and anomaly scans, and a log of every scheduled run.

A finding holds a short closed-vocabulary description and numbers, never free text about a person. `(monitor, dedupe_key)` is unique, so a monitor that runs
every day raises each problem once and the people are told once.
"""
from datetime import datetime

from sqlalchemy import JSON, DateTime, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from hr_agent.core.db import Base, HrTable, fk


class MonitorFinding(HrTable, Base):
    __tablename__ = "monitor_findings"
    __table_args__ = (Index("uq_monitor_finding_key", "monitor", "dedupe_key", unique=True), {"schema": "hr"})
    monitor: Mapped[str] = mapped_column(String(40))  # probation_ending | contract_expiring | compliance:<rule> | anomaly:<detector> ...
    dedupe_key: Mapped[str] = mapped_column(String(120))
    employee_id: Mapped[int | None] = fk("hr.employees.id")  # the person the finding is about, if any
    ref: Mapped[str | None] = mapped_column(String(40))  # e.g. approval:12, GRV-004, task:9
    severity: Mapped[str] = mapped_column(String(10))  # info | warning | critical
    detail: Mapped[str] = mapped_column(String(200))
    data: Mapped[dict | None] = mapped_column(JSON)  # numbers and dates only
    rules_version: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(14))  # open | acknowledged | resolved
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledged_by_id: Mapped[int | None] = fk("hr.employees.id")
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    note: Mapped[str | None] = mapped_column(String(200))


class MonitorRun(HrTable, Base):
    __tablename__ = "monitor_runs"
    monitor: Mapped[str] = mapped_column(String(40), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(10))  # ok | failed
    found: Mapped[int] = mapped_column(Integer, default=0)  # conditions present now
    new: Mapped[int] = mapped_column(Integer, default=0)  # raised for the first time
    resolved: Mapped[int] = mapped_column(Integer, default=0)  # cleared since the last run
    error: Mapped[str | None] = mapped_column(String(200))  # exception class only, never a message that could hold data
