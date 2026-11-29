from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.modules.employees import service


@tool
async def get_my_profile(runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Return the signed-in user's own basic profile: name, code, department, designation, manager, join date, status."""
    return await service.my_profile(runtime.context)


@tool
async def list_holidays(runtime: ToolRuntime[HRRequestContext], year: int | None = None, upcoming_only: bool = True) -> list[dict]:
    """Public holidays in the company calendar (default: the ones still to come this year). Friday and Saturday are weekly holidays and are not listed."""
    return await service.list_holidays(runtime.context, year=year, upcoming_only=upcoming_only)
