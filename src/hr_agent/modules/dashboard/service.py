"""The home page: a few counts per person, each shown only if the caller's role allows the underlying read. Reuses each module's own service."""
from datetime import timedelta

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, rbac
from hr_agent.core.errors import DomainError
from hr_agent.modules.analytics import catalog
from hr_agent.modules.approvals import service as approvals
from hr_agent.modules.attendance import service as attendance
from hr_agent.modules.audit import service as audit
from hr_agent.modules.insights import forecast
from hr_agent.modules.knowledge import library
from hr_agent.modules.leave import service as leave
from hr_agent.modules.lifecycle import service as lifecycle
from hr_agent.modules.monitoring import service as monitoring
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.reports import builder


async def cards(ctx: HRRequestContext) -> list[dict]:
    out = [{"key": "my_requests_pending", "label": "My requests waiting for a decision", "value": await approvals.count_mine_pending(ctx)}]
    if rbac.can(ctx, "notification.read_self"):
        out.append({"key": "unread_notices", "label": "Unread notices", "value": await notifications.unread_count(ctx)})
    if rbac.can(ctx, "knowledge.search"):
        out.append({"key": "policies_to_read", "label": "Policies waiting for my confirmation", "value": await library.unread_required_count(ctx)})
    if rbac.can(ctx, "approval.list"):
        out.append({"key": "approvals_waiting", "label": "Requests waiting for my decision", "value": await approvals.count_pending(ctx)})
    if rbac.can(ctx, "lifecycle.complete_task"):
        out.append({"key": "open_tasks", "label": "Open onboarding and exit tasks for my department", "value": len(await lifecycle.my_tasks(ctx))})
    if monitoring.visible_monitors(ctx):
        out.append({"key": "open_findings", "label": "Open compliance and monitoring findings", "value": sum(m["open_findings"] for m in await monitoring.overview(ctx))})
    return out


# ---- role dashboards (S5) ------------------------------------------------------------------------------------------------------------------
# Each widget is shown only when the caller's role allows the read behind it, and is made by the owning module's own service (own data for
# everyone, the direct team for managers, aggregates over the guarded analytics views for HR and payroll; never a person-level list there).
# One audit row per dashboard view (the aggregate queries inside it are not audited one by one).

def _w(key: str, title: str, kind: str, columns: list[str], rows: list[list], note: str | None = None) -> dict:
    return {"key": key, "title": title, "kind": kind, "columns": columns, "rows": rows, "note": note}


async def _view(ctx: HRRequestContext, spec: dict) -> tuple[list[str], list[list]]:
    out = await builder.run(ctx, spec, audited=False)
    return out["columns"], out["rows"]


async def _mine(ctx: HRRequestContext) -> list[dict]:
    out = []
    if rbac.can(ctx, "leave.read_self"):
        rows = [[b["leave_type"], b.get("available")] for b in await leave.balances(ctx) if "available" in b]
        out.append(_w("my_leave", "My leave days left this year", "bars", ["leave_type", "available"], rows))
    if rbac.can(ctx, "attendance.read_self"):
        a = await attendance.summary(ctx)
        out.append(_w("my_attendance", f"My attendance, {a['month']}", "table", ["status", "days"], [[k, v] for k, v in sorted(a["by_status"].items())],
                      f"Overtime {round(a['overtime_minutes'] / 60, 1)} hours."))
    return out


async def _team(ctx: HRRequestContext) -> list[dict]:
    if not rbac.can(ctx, "leave.read_team") or rbac.can(ctx, "leave.read_all"):
        return []
    t = clock.today()
    away = await leave.team_calendar(ctx, t, t + timedelta(days=13))
    return [_w("team_away", "My team away in the next two weeks", "table", ["employee_name", "start_date", "end_date", "status"],
               [[a["employee_name"], a["start_date"], a["end_date"], a["status"]] for a in away], "Leave type is not shown.")]


async def _hr(ctx: HRRequestContext) -> list[dict]:
    views = catalog.allowed_views(ctx)
    out = []
    if "v_headcount" in views:
        out.append(_w("headcount", "Headcount by department", "bars", *await _view(ctx, {"view": "v_headcount", "columns": ["department", "headcount"],
                                                                                          "sort": [{"column": "headcount", "desc": True}]})))
    if "v_attrition_monthly" in views:
        cols, rows = await _view(ctx, {"view": "v_attrition_monthly", "columns": ["month", "attrition_rate_pct"], "sort": [{"column": "month", "desc": True}], "limit": 12})
        out.append(_w("attrition", "Attrition rate, last 12 months (%)", "line", cols, rows[::-1]))
    if "v_attendance_summary" in views:
        last = (clock.today().replace(day=1) - timedelta(days=1)).replace(day=1)
        out.append(_w("absence", f"Absent days by department, {last:%B %Y}", "bars", *await _view(ctx, {
            "view": "v_attendance_summary", "columns": ["department", "absent_days"], "filters": [{"column": "month", "op": "eq", "value": last.isoformat()}],
            "sort": [{"column": "absent_days", "desc": True}]})))
    if "v_training_compliance" in views:
        out.append(_w("training", "Mandatory training, lowest completion", "table", *await _view(ctx, {
            "view": "v_training_compliance", "columns": ["department", "program", "completion_pct", "overdue"], "filters": [{"column": "mandatory", "op": "eq", "value": True},
                                                                                                                              {"column": "completion_pct", "op": "not_null"}],
            "sort": [{"column": "completion_pct", "desc": False}], "limit": 8}), "Groups under 5 people are not shown."))
    if "v_recruitment_funnel" in views:
        out.append(_w("vacancies", "Open vacancies", "table", *await _view(ctx, {
            "view": "v_recruitment_funnel", "columns": ["vacancy_title", "department", "applications", "shortlisted", "interview", "offered"],
            "filters": [{"column": "vacancy_status", "op": "eq", "value": "open"}], "sort": [{"column": "applications", "desc": True}], "limit": 10})))
    if rbac.can(ctx, "forecast.read"):
        try:
            f = await forecast.forecast_headcount(ctx, 6, audited=False)
            out.append(_w("forecast", "Headcount forecast, next 6 months", "line", ["month", "headcount"], [[p["month"], p["headcount"]] for p in f.get("forecast", [])],
                          f"From {f['as_of']}; the range is on the Insights page."))
        except DomainError:  # too little history: the dashboard shows the rest
            pass
    if "v_payroll_dept_aggregates" in views:
        cols, rows = await _view(ctx, {"view": "v_payroll_dept_aggregates", "columns": ["year", "month", "total_gross"],
                                       "sort": [{"column": "year", "desc": True}, {"column": "month", "desc": True}], "limit": 200})
        totals: dict[str, int] = {}
        for y, m, g in rows:
            totals[f"{y}-{m:02d}"] = totals.get(f"{y}-{m:02d}", 0) + (g or 0)
        out.append(_w("payroll_cost", "Payroll gross by month (BDT)", "line", ["month", "total_gross"], [[k, v] for k, v in sorted(totals.items())[-6:]],
                      "Departments under 5 people are left out of the totals."))
    return out


async def widgets(ctx: HRRequestContext) -> list[dict]:
    """The caller's role dashboard: own data, then the team, then company aggregates, each only if the role may read it."""
    out = [*await _mine(ctx), *await _team(ctx)]
    if rbac.can(ctx, "analytics.query"):
        out += await _hr(ctx)
    await audit.record(ctx, "dashboard.view", target="dashboard", meta={"widgets": [w["key"] for w in out]})
    return out
