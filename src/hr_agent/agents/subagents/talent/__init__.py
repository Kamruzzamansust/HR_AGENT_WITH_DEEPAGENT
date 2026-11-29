"""talent-acquisition: vacancies, ranking, CV screening, interviews, drafts. Proposes decisions; never makes them. Not offered to roles without recruitment access."""
from hr_agent.agents.subagents.talent.agent import spec, tools_for
from hr_agent.agents.subagents.talent.prompt import ROUTING_HINT

__all__ = ['ROUTING_HINT', 'spec', 'tools_for']
