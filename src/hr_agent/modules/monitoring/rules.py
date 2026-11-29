"""Thresholds the monitors use, and the versioned compliance rule table.

Every number here comes from a company policy document (named in the comment) or is a FICTIONAL placeholder for a statutory rule. The statutory rows are NOT legal advice: qualified HR and
legal staff must replace them with the current Bangladesh Labour Act and rules, and bump `STATUTORY_VERSION`. Each compliance finding stores the version it was checked against.
"""
from dataclasses import dataclass
from datetime import date

# ---- monitors (company policy) ---------------------------------------------------------------------------------------------------
PROBATION_WARN_DAYS = 7  # probation policy 2.2: no evaluation 7 days before the end date -> notify the manager and the HR manager
EXPIRY_WARN_DAYS = 30  # contracts and employee documents expiring within 30 days
LATE_MONTHLY_LIMIT = 3  # attendance policy 2.2: after 3 late arrivals in a calendar month the manager and the employee are notified (the 4th one triggers it)
MISSING_CHECKOUT_FIX_WORKING_DAYS = 3  # attendance policy 3.1: correct a missing check-out within 3 working days; after that the manager is told as well
APPROVAL_REMIND_HOURS = 48  # a pending approval older than this reminds the approver
APPROVAL_ESCALATE_HOURS = 96  # ... and after this the HR manager is told as well
TASK_ESCALATE_DAYS = 3  # an open task this many days past due is escalated to the HR manager
GRIEVANCE_ESCALATE_WORKING_DAYS = 2  # a case still unacknowledged this many working days after its acknowledgement date goes to the HR manager as well
FEEDBACK_COMMENT_DAYS = 90  # voluntary feedback comments are cleared after this many days


# ---- compliance rule table -------------------------------------------------------------------------------------------------------
STATUTORY_VERSION = "FICTIONAL-BD-2026.1"


@dataclass(frozen=True)
class Rule:
    key: str
    title: str
    limit: int
    unit: str
    kind: str  # statute (FICTIONAL placeholder, needs legal sign-off) | policy (company document)
    source: str
    effective_from: date = date(2026, 1, 1)


RULES: dict[str, Rule] = {r.key: r for r in (
    Rule("weekly_hours_max", "Total weekly working hours including overtime", 60, "hours", "statute", "FICTIONAL placeholder; replace from the Labour Act"),
    Rule("daily_overtime_max", "Overtime per day without an HR Manager exception", 3, "hours", "policy", "overtime policy v1.1 section 2.3"),
    Rule("weekly_overtime_max", "Overtime per week without an HR Manager exception", 12, "hours", "policy", "overtime policy v1.1 section 2.3"),
    Rule("annual_leave_min", "Annual leave entitlement, minimum", 14, "days", "statute", "FICTIONAL placeholder; replace from the Labour Act"),
    Rule("casual_leave_min", "Casual leave entitlement, minimum", 10, "days", "statute", "FICTIONAL placeholder; replace from the Labour Act"),
    Rule("sick_leave_min", "Sick leave entitlement, minimum", 14, "days", "statute", "FICTIONAL placeholder; replace from the Labour Act"),
    Rule("probation_max", "Probation period, maximum", 180, "days", "statute", "FICTIONAL placeholder; probation policy v1.0 section 1.1"),
    Rule("min_monthly_gross", "Monthly gross salary, minimum", 15000, "BDT", "statute", "FICTIONAL placeholder; replace from the wage board"),
    Rule("documents_grace", "Mandatory documents complete within", 30, "days of joining", "policy", "compliance policy v0.9 section 2.2"),
)}
LEAVE_MINIMUM_RULES = {"annual": "annual_leave_min", "casual": "casual_leave_min", "sick": "sick_leave_min"}


def limit(key: str) -> int:
    return RULES[key].limit
