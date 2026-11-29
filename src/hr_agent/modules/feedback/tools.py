"""Agent tool for the anonymous-feedback aggregates (HR roles). There is deliberately no tool to submit feedback: a chat thread belongs to a user, so it would not be anonymous."""
from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.toolkit import guarded
from hr_agent.modules.feedback import service


@tool
@guarded
async def get_feedback_summary(runtime: ToolRuntime[HRRequestContext], months: int = 6, department_code: str | None = None) -> dict:
    """Anonymous employee feedback aggregates by topic (responses, average rating, sentiment, common words) for the company or one department code. Groups under 5 responses are not shown."""
    return await service.summary(runtime.context, months=months, department_code=department_code)
