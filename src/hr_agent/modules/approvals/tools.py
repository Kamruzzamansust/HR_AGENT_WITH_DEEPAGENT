from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.modules.approvals import service


@tool
async def list_pending_approvals(runtime: ToolRuntime[HRRequestContext]) -> list[dict]:
    """Requests waiting for the signed-in user's decision (for example their direct reports' leave). Read-only: decisions are made by the
    person in the approvals screen, never by the assistant."""
    return await service.list_pending(runtime.context, for_agent=True)
