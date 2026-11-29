"""hr-knowledge: policy Q&A with citations, the user's verification letter, HR tickets."""
from hr_agent.agents.subagents.knowledge.agent import spec
from hr_agent.agents.subagents.knowledge.prompt import ROUTING_HINT

__all__ = ['ROUTING_HINT', 'spec']
