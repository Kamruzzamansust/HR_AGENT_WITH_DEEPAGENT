"""employee-operations: the signed-in user's own leave and attendance; a manager's pending approvals. Never approves anything."""
from hr_agent.agents.subagents.employee_ops.agent import spec, tools_for
from hr_agent.agents.subagents.employee_ops.prompt import ROUTING_HINT

__all__ = ['ROUTING_HINT', 'spec', 'tools_for']
