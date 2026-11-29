"""The curated analytics views: what each holds, who may query it, and the columns an analyst (or the assistant) may use.

The views are created by migration 0004. None has a personal column; small groups are hidden (NULL or absent) by `analytics.k`.
The `permission` here is the application-level check; the payroll and gender views enforce the same rule again inside the database.
"""
from dataclasses import dataclass

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import rbac

MIN_GROUP = 5


@dataclass(frozen=True)
class View:
    name: str
    description: str
    columns: tuple[tuple[str, str, str], ...]  # (name, type, meaning)
    permission: str = "analytics.query"


VIEWS: dict[str, View] = {v.name: v for v in (
    View("v_headcount", "Current headcount by department (active plus probation). Groups under 5 are hidden.",
         (("department", "text", "Department name"), ("headcount", "int", "Active and probation employees"), ("on_probation", "int", "Of those, on probation (NULL when under 5)"))),
    View("v_attrition_monthly", "Company-wide workforce movement per month for the last 24 months.",
         (("month", "date", "First day of the month"), ("headcount_start", "int", "Employees at the start of the month"), ("joiners", "int", "Joined during the month"),
          ("leavers", "int", "Left during the month"), ("attrition_rate_pct", "numeric", "Leavers divided by headcount_start, percent"))),
    View("v_attendance_summary", "Attendance per month and department. Departments under 5 employees are hidden.",
         (("month", "date", "First day of the month"), ("department", "text", ""), ("employees", "int", "Employees with records"), ("days_worked", "int", "Present plus late days"),
          ("late_days", "int", "Check-in more than 10 minutes after shift start"), ("absent_days", "int", ""), ("missing_checkout_days", "int", ""), ("leave_days", "int", ""),
          ("overtime_hours", "numeric", ""), ("late_rate_pct", "numeric", "late_days divided by days_worked, percent"))),
    View("v_leave_utilisation", "Leave entitlement and use per year, department and leave type. Groups under 5 employees are hidden.",
         (("year", "int", ""), ("department", "text", ""), ("leave_type", "text", "annual, casual, sick, maternity, paternity"), ("employees", "int", ""),
          ("days_entitled", "int", ""), ("days_used", "int", "Taken so far"), ("days_pending_or_upcoming", "int", "Awaiting approval or approved for a future date"),
          ("utilisation_pct", "numeric", "days_used divided by days_entitled, percent"))),
    View("v_recruitment_funnel", "Applications per vacancy by stage, with the average screening score. No candidate-level data.",
         (("vacancy_code", "text", ""), ("vacancy_title", "text", ""), ("vacancy_status", "text", "open, closed, on_hold"), ("department", "text", ""), ("openings", "int", ""),
          ("applications", "int", ""), ("applied", "int", "Current stage counts: applied, shortlisted, interview, offered, rejected"), ("shortlisted", "int", ""),
          ("interview", "int", ""), ("offered", "int", ""), ("rejected", "int", ""), ("screened", "int", "Applications with a CV screening score"),
          ("avg_match_score", "numeric", "Average advisory screening score, 0 to 100"))),
    View("v_payroll_dept_aggregates", "Payroll totals per month and department (BDT). Departments under 5 employees are hidden. A draft run is not final.",
         (("year", "int", ""), ("month", "int", ""), ("run_status", "text", "draft or handed_to_finance"), ("department", "text", ""), ("employees", "int", ""),
          ("total_gross", "int", "BDT"), ("avg_net_pay", "int", "BDT"), ("total_overtime_pay", "int", "BDT"), ("total_tax", "int", "BDT")), "analytics.payroll"),
    View("v_gender_headcount", "Headcount by department and gender for lawful diversity reporting. Groups under 5 are hidden. HR manager only.",
         (("department", "text", ""), ("gender", "text", ""), ("headcount", "int", "")), "analytics.demographics"),
)}


def allowed_views(ctx: HRRequestContext) -> dict[str, View]:
    perms = rbac.PERMISSIONS.get(ctx.role, set())
    return {n: v for n, v in VIEWS.items() if v.permission in perms}


def describe(ctx: HRRequestContext) -> list[dict]:
    rbac.authorize(ctx, "analytics.query")
    return [{"view": v.name, "description": v.description, "columns": [{"name": n, "type": t, "meaning": m} for n, t, m in v.columns]} for v in allowed_views(ctx).values()]
