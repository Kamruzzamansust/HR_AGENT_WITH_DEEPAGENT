"""The standard report library (S5). Aggregate reports are preset builder specs over the guarded analytics views; person-level reports
(payroll register, leave balances, mandatory training) are fixed functions in their owning modules, each with its own permission and audit
row. The builder never reaches people."""
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from hr_agent.agents.context import HRRequestContext


@dataclass(frozen=True)
class Report:
    key: str
    title: str
    description: str
    spec: dict = field(default_factory=dict)  # aggregate: the builder spec it starts from
    people: Callable[[HRRequestContext, dict], Awaitable[dict]] | None = None  # person-level: runner(ctx, params) -> {columns, rows}
    permission: str | None = None  # person-level only; aggregate reports follow their view's permission
    params: tuple[str, ...] = ()  # person-level options: year, month


def _v(view: str, columns: list[str] | None = None, sort: list[tuple[str, bool]] = ()) -> dict:
    return {"view": view, "columns": columns, "filters": [], "sort": [{"column": c, "desc": d} for c, d in sort]}


async def _payroll_register(ctx: HRRequestContext, p: dict) -> dict:
    from hr_agent.modules.payroll import service as payroll
    return await payroll.register(ctx, p["year"], p["month"])


async def _leave_balances(ctx: HRRequestContext, p: dict) -> dict:
    from hr_agent.modules.leave import service as leave
    return await leave.balances_report(ctx, p["year"])


async def _mandatory_training(ctx: HRRequestContext, p: dict) -> dict:
    from hr_agent.modules.performance import development
    return await development.mandatory_training_report(ctx)


REPORTS: dict[str, Report] = {r.key: r for r in (
    Report("headcount", "Headcount by department", "Current staff per department, with those on probation.", _v("v_headcount", sort=[("department", False)])),
    Report("joiners_leavers", "Joiners and leavers", "Per month and department, last 24 months.", _v("v_movement_dept", sort=[("month", True), ("department", False)])),
    Report("attrition", "Attrition", "Company-wide headcount, joiners, leavers and attrition rate per month.", _v("v_attrition_monthly", sort=[("month", True)])),
    Report("absence", "Absence and lateness", "Absent, leave and late days per month and department.",
           _v("v_attendance_summary", ["month", "department", "employees", "absent_days", "leave_days", "late_days", "late_rate_pct"], [("month", True), ("department", False)])),
    Report("overtime", "Overtime", "Overtime hours per month and department.",
           _v("v_attendance_summary", ["month", "department", "employees", "overtime_hours"], [("month", True), ("department", False)])),
    Report("leave_liability", "Leave liability", "Leave days still owed per department and leave type.", _v("v_leave_liability", sort=[("year", True), ("department", False)])),
    Report("cost_by_department", "Payroll cost by department", "Gross, overtime and tax per month and department.",
           _v("v_payroll_dept_aggregates", sort=[("year", True), ("month", True), ("department", False)])),
    Report("diversity", "Diversity", "Headcount by department and gender (groups under 5 hidden).", _v("v_gender_headcount", sort=[("department", False)])),
    Report("training_compliance", "Training compliance", "Completion and overdue training per department and programme.",
           _v("v_training_compliance", sort=[("department", False), ("program", False)])),
    Report("recruitment_funnel", "Recruitment funnel", "Applications per vacancy by stage.", _v("v_recruitment_funnel", sort=[("vacancy_code", False)])),
    Report("time_to_hire", "Time to hire", "Accepted offers and average days from application, per month and department.", _v("v_time_to_hire", sort=[("month", True)])),
    Report("payroll_register", "Payroll register", "One line per person with pay for a month (no bank details). Payroll officer only; audited.",
           people=_payroll_register, permission="payroll.prepare", params=("year", "month")),
    Report("leave_balances", "Leave balances per person", "Leave owed per person and leave type for a year. HR only; audited.",
           people=_leave_balances, permission="leave.read_all", params=("year",)),
    Report("mandatory_training", "Mandatory training not completed", "Per person, with days overdue. HR only; audited.",
           people=_mandatory_training, permission="performance.read_all"),
)}
