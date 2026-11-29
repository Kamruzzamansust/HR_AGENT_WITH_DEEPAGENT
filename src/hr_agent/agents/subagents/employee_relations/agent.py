"""employee-relations spec. Offered to every chat role: anyone can raise a concern and read announcements; HR roles get the case list and drafting."""
from hr_agent.agents.middleware import guard_middleware
from hr_agent.agents.subagents.employee_relations.prompt import PROMPT
from hr_agent.agents.toolkit import get_current_date, skills_for
from hr_agent.core import rbac
from hr_agent.modules.announcements.tools import draft_announcement, list_announcements
from hr_agent.modules.employees.tools import list_holidays
from hr_agent.modules.grievances.tools import get_my_grievance_status, list_open_grievances, register_grievance
from hr_agent.modules.notifications.tools import list_my_notifications
from hr_agent.modules.relations.tools import list_my_tickets

SELF_TOOLS = [get_current_date, register_grievance, get_my_grievance_status, list_my_tickets, list_holidays, list_announcements, list_my_notifications]
CONFIRM = ("register_grievance", "draft_announcement")


def tools_for(role: str) -> list:
    perms = rbac.PERMISSIONS.get(role, set())
    if "grievance.register_self" not in perms:
        return []
    extra = []
    if "grievance.read_assigned" in perms or "grievance.read_all" in perms:
        extra.append(list_open_grievances)
    if "announcement.draft" in perms:
        extra.append(draft_announcement)
    return SELF_TOOLS + extra


def spec(role: str, fallback=None) -> dict | None:
    tools = tools_for(role)
    if not tools:
        return None
    return {
        "name": "employee-relations",
        "description": "Raising a workplace concern (records only a category and routes it to a human HR officer), status of the user's concerns and HR tickets, holidays, announcements and notifications; "
                       "for HR officers the open grievance cases and announcement drafting. Never investigates or judges.",
        "system_prompt": PROMPT,
        "tools": tools,
        "middleware": guard_middleware(fallback),
        "skills": skills_for("employee-relations"),
        "interrupt_on": {n: {"allowed_decisions": ["approve", "reject"]} for n in CONFIRM if any(t.name == n for t in tools)},
    }
