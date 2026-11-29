"""workforce-intelligence: read-only analytics and the monthly HR report."""
from hr_agent.agents.subagents.workforce_intelligence.agent import spec, tools_for
from hr_agent.agents.subagents.workforce_intelligence.prompt import ROUTING_HINT

__all__ = ["ROUTING_HINT", "spec", "tools_for"]
