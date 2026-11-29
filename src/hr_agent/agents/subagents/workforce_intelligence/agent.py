"""workforce-intelligence spec. Offered only to roles that may query analytics (HR roles and payroll officer). Read-only: nothing here needs a confirm card."""
from hr_agent.agents.middleware import guard_middleware
from hr_agent.agents.subagents.workforce_intelligence.prompt import PROMPT
from hr_agent.agents.toolkit import skills_for
from hr_agent.core import rbac
from hr_agent.modules.analytics.tools import execute_readonly_sql, get_report_status, list_analytics_views, start_monthly_report
from hr_agent.modules.feedback.tools import get_feedback_summary
from hr_agent.modules.insights.tools import forecast_headcount

TOOLS = [list_analytics_views, execute_readonly_sql, start_monthly_report, get_report_status]


def tools_for(role: str) -> list:
    perms = rbac.PERMISSIONS.get(role, set())
    if "analytics.query" not in perms:
        return []
    return TOOLS + ([forecast_headcount] if "forecast.read" in perms else []) + ([get_feedback_summary] if "feedback.read" in perms else [])


def spec(role: str, fallback=None) -> dict | None:
    tools = tools_for(role)
    if not tools:
        return None
    return {
        "name": "workforce-intelligence",
        "description": "HR analytics from curated read-only views (aggregates only): headcount, attrition, attendance, leave use, recruitment funnel, payroll totals, and the monthly HR report (HTML and PDF), "
                       "a company-wide headcount forecast with a backtest, and anonymous employee-feedback aggregates (HR roles). Never shows individual records.",
        "system_prompt": PROMPT,
        "tools": tools,
        "middleware": guard_middleware(fallback),
        "skills": skills_for("workforce-intelligence"),
    }
