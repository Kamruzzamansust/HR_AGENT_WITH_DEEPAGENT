"""employee-lifecycle spec. HR roles get the full set; a manager gets read-only progress of their own reports' workflows; other roles do not get it."""
from hr_agent.agents.middleware import guard_middleware
from hr_agent.agents.subagents.employee_lifecycle.prompt import PROMPT
from hr_agent.agents.toolkit import get_current_date, skills_for
from hr_agent.core import rbac
from hr_agent.modules.lifecycle.tools import get_workflow_status, list_workflows, preview_offboarding, propose_offboarding, propose_transfer, start_onboarding

READ_TOOLS = [list_workflows, get_workflow_status]
CONFIRM = ("start_onboarding", "propose_offboarding", "propose_transfer")


def tools_for(role: str) -> list:
    perms = rbac.PERMISSIONS.get(role, set())
    if "lifecycle.read_all" not in perms:
        return READ_TOOLS if "lifecycle.read_reports" in perms else []
    tools = [get_current_date, *READ_TOOLS, preview_offboarding]
    if "lifecycle.start_onboarding" in perms:
        tools.append(start_onboarding)
    if "lifecycle.propose" in perms:
        tools += [propose_offboarding, propose_transfer]
    return tools


def spec(role: str, fallback=None) -> dict | None:
    tools = tools_for(role)
    if not tools:
        return None
    return {
        "name": "employee-lifecycle",
        "description": "Onboarding, offboarding (resignations) and transfers: starts onboarding checklists, previews notice periods, proposes offboarding or transfers for HR manager approval, "
                       "and reports workflow progress across IT, Finance, HR and Admin tasks. Never completes tasks or changes records.",
        "system_prompt": PROMPT,
        "tools": tools,
        "middleware": guard_middleware(fallback),
        "skills": skills_for("employee-lifecycle"),
        "interrupt_on": {n: {"allowed_decisions": ["approve", "reject"]} for n in CONFIRM if any(t.name == n for t in tools)},
    }
