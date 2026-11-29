"""employee-development: appraisals, skill gaps, training, performance plans and promotion proposals."""
from hr_agent.agents.subagents.employee_development.agent import spec, tools_for
from hr_agent.agents.subagents.employee_development.prompt import ROUTING_HINT

__all__ = ["ROUTING_HINT", "spec", "tools_for"]
