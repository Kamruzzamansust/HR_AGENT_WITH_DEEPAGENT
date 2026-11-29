"""employee-relations: grievance intake and routing, tickets, holidays, announcements, notifications."""
from hr_agent.agents.subagents.employee_relations.agent import spec, tools_for
from hr_agent.agents.subagents.employee_relations.prompt import ROUTING_HINT

__all__ = ["ROUTING_HINT", "spec", "tools_for"]
