from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.modules.relations import service


@tool
async def create_hr_ticket(subject: str, details: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Open an HR support ticket for the signed-in user when a question is not covered by policy or needs a human. The user confirms first."""
    return await service.create_ticket(runtime.context, subject, details)


@tool
async def list_my_tickets(runtime: ToolRuntime[HRRequestContext]) -> list[dict]:
    """The signed-in user's recent HR support tickets with their status (open, in_progress, resolved)."""
    return await service.list_my_tickets(runtime.context)
