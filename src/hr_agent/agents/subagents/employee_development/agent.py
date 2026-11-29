"""employee-development spec. Everyone gets their own appraisals, skill gaps, training and plans; a manager also sees their reports; HR roles see everyone and may assign training or propose
plan changes and promotions (the HR manager approves them, so the HR manager gets read tools only); the sysadmin gets nothing."""
from hr_agent.agents.middleware import guard_middleware
from hr_agent.agents.subagents.employee_development.prompt import PROMPT
from hr_agent.agents.toolkit import get_current_date, skills_for
from hr_agent.core import rbac
from hr_agent.modules.performance.tools import (
    analyze_skill_gaps,
    assign_training,
    generate_appraisal_summary,
    get_appraisal_history,
    get_pip_status,
    get_team_performance,
    list_active_pips,
    list_incomplete_mandatory_training,
    propose_promotion,
    recommend_training,
    training_report,
    update_pip_status,
)

SELF_TOOLS = [get_current_date, get_appraisal_history, generate_appraisal_summary, analyze_skill_gaps, list_incomplete_mandatory_training, recommend_training, get_pip_status]
CONFIRM = ("assign_training", "update_pip_status", "propose_promotion")


def tools_for(role: str) -> list:
    perms = rbac.PERMISSIONS.get(role, set())
    if "performance.read_self" not in perms:
        return []
    tools = list(SELF_TOOLS)
    if "performance.read_all" in perms or "performance.read_reports" in perms:
        tools += [get_team_performance, list_active_pips]
    if "performance.read_all" in perms:
        tools.append(training_report)
    if "training.assign" in perms and "pip.propose" in perms:  # the HR executive: proposes; the HR manager only approves
        tools += [assign_training, update_pip_status]
    if "promotion.propose" in perms:
        tools.append(propose_promotion)
    return tools


def spec(role: str, fallback=None) -> dict | None:
    tools = tools_for(role)
    if not tools:
        return None
    return {
        "name": "employee-development",
        "description": "Appraisal and KPI history, factual appraisal summary drafts, skill gaps against role requirements, mandatory and recommended training, performance improvement plan status, "
                       "and proposals (training assignment, plan completion or extension, promotion) that people confirm or the HR manager approves. Never decides a rating, pay or promotion.",
        "system_prompt": PROMPT,
        "tools": tools,
        "middleware": guard_middleware(fallback),
        "skills": skills_for("employee-development"),
        "interrupt_on": {n: {"allowed_decisions": ["approve", "reject"]} for n in CONFIRM if any(t.name == n for t in tools)},
    }
