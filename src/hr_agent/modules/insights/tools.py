"""Agent tool for the headcount forecast (HR roles). Read-only; the numbers come from the service, not from the model."""
from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.toolkit import guarded
from hr_agent.modules.insights import forecast


@tool
@guarded
async def forecast_headcount(runtime: ToolRuntime[HRRequestContext], months: int = 6) -> dict:
    """Company-wide headcount forecast for the next 1 to 12 months with a range, the method, a backtest of how well it would have done recently, and the number of replacement hires needed to hold headcount."""
    return await forecast.forecast_headcount(runtime.context, months)
