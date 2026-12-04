"""talent-acquisition: vacancies, ranking, CV screening, interviews, drafts. Proposes decisions; never makes them. Not offered to roles without recruitment access."""
from hr_agent.agents.middleware import guard_middleware
from hr_agent.agents.subagents.talent.prompt import PROMPT
from hr_agent.agents.toolkit import get_current_date, skills_for
from hr_agent.core import rbac
from hr_agent.modules.interviews.tools import invite_candidate_to_ai_interview
from hr_agent.modules.recruitment.tools import (
    draft_candidate_email,
    get_application_screening,
    get_screening_status,
    get_vacancy,
    list_vacancies,
    propose_candidate_decision,
    schedule_interview,
    search_candidates,
    start_cv_screening,
)

READ_TOOLS = [get_current_date, list_vacancies, get_vacancy, search_candidates, get_application_screening]
HR_TOOLS = READ_TOOLS + [start_cv_screening, get_screening_status, schedule_interview, invite_candidate_to_ai_interview, draft_candidate_email]
CONFIRM = ("start_cv_screening", "schedule_interview", "invite_candidate_to_ai_interview", "propose_candidate_decision")

def tools_for(role: str) -> list:
    """Empty for roles with no recruitment access (the subagent is not offered to them)."""
    perms = rbac.PERMISSIONS.get(role, set())
    if "recruit.read_all" not in perms:
        return READ_TOOLS if "recruit.read_assigned" in perms else []
    return HR_TOOLS + ([propose_candidate_decision] if "recruit.propose_decision" in perms else [])

def spec(role: str, fallback=None) -> dict | None:
    tools = tools_for(role)
    if not tools:
        return None
    return {
        "name": "talent-acquisition",
        "description": "Recruitment: vacancies, ranking screened candidates, running CV screening, booking interviews for shortlisted applicants, job descriptions, interview questions, "
                       "candidate email drafts, and proposing a rejection or offer for the HR manager to approve. Never decides.",
        "system_prompt": PROMPT,
        "tools": tools,
        "middleware": guard_middleware(fallback),
        "skills": skills_for("talent-acquisition"),  # playbooks loaded on demand; the prompt keeps only the always-on safety rules
        "interrupt_on": {n: {"allowed_decisions": ["approve", "reject"]} for n in CONFIRM if any(t.name == n for t in tools)},
    }
