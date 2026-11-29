"""employee-lifecycle: onboarding, offboarding and transfer workflows."""
from hr_agent.agents.subagents.employee_lifecycle.agent import spec, tools_for
from hr_agent.agents.subagents.employee_lifecycle.prompt import ROUTING_HINT

__all__ = ["ROUTING_HINT", "spec", "tools_for"]
