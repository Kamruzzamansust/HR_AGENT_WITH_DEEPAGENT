"""hr-knowledge: policy Q&A with citations, the user's verification letter, HR tickets."""
from hr_agent.agents.middleware import guard_middleware
from hr_agent.agents.subagents.knowledge.prompt import PROMPT
from hr_agent.agents.toolkit import skills_for
from hr_agent.modules.knowledge.tools import generate_employment_verification_letter, search_hr_documents
from hr_agent.modules.relations.tools import create_hr_ticket

TOOLS = [search_hr_documents, create_hr_ticket, generate_employment_verification_letter]

def spec(role: str, fallback=None) -> dict | None:
    return {
        "name": "hr-knowledge",
        "description": "Answers HR policy and handbook questions with citations, drafts the signed-in user's employment verification letter (needs no input from the user), and opens HR tickets. "
                       "Use for any question about company policies, leave entitlements, working hours, overtime, payroll rules, probation, onboarding or holidays.",
        "system_prompt": PROMPT,
        "tools": TOOLS,
        "middleware": guard_middleware(fallback),
        "skills": skills_for("hr-knowledge"),  # playbooks loaded on demand; the prompt keeps only the always-on safety rules
        "interrupt_on": {"create_hr_ticket": {"allowed_decisions": ["approve", "reject"]}},  # user confirms before a ticket is opened
    }
