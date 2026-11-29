"""compliance-monitoring spec. HR roles see every monitor; the payroll officer sees only pay-related anomaly flags; everyone else gets nothing (they receive notifications instead).
Read-only: nothing here needs a confirm card."""
from hr_agent.agents.middleware import guard_middleware
from hr_agent.agents.subagents.compliance_monitoring.prompt import PROMPT
from hr_agent.agents.toolkit import get_current_date, skills_for
from hr_agent.core import rbac
from hr_agent.modules.monitoring.tools import check_policy_conflicts, list_monitor_findings, monitoring_overview


def tools_for(role: str) -> list:
    perms = rbac.PERMISSIONS.get(role, set())
    if not ({"monitor.read", "anomaly.payroll"} & perms):
        return []
    tools = [get_current_date, monitoring_overview, list_monitor_findings]
    if "policy.conflicts" in perms:
        tools.append(check_policy_conflicts)
    return tools


def spec(role: str, fallback=None) -> dict | None:
    tools = tools_for(role)
    if not tools:
        return None
    return {
        "name": "compliance-monitoring",
        "description": "Findings from the scheduled checks (probation and contract deadlines, overdue approvals and tasks, grievance acknowledgements, attendance reminders), compliance findings against labour rules, "
                       "anomaly flags for HR review (attendance, overtime, shared bank account, payroll after exit, pay jumps), and conflicts between policy documents. Read-only: it never acknowledges, decides or messages.",
        "system_prompt": PROMPT,
        "tools": tools,
        "middleware": guard_middleware(fallback),
        "skills": skills_for("compliance-monitoring"),
    }
