from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.modules.attendance import service


@tool
async def get_my_attendance_summary(runtime: ToolRuntime[HRRequestContext], month: str | None = None) -> dict:
    """The signed-in user's attendance for one month (YYYY-MM, default this month): counts by status, late days, missing check-outs, overtime."""
    try:
        return await service.summary(runtime.context, month)
    except ValueError:
        return {"error": "month must look like 2026-11"}
