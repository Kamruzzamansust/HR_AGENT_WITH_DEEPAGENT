"""Agent tools for monitor, compliance and anomaly findings. Read-only: the assistant reports what the scheduled checks found; people acknowledge and decide."""
from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.toolkit import guarded
from hr_agent.modules.insights import conflicts
from hr_agent.modules.monitoring import service


@tool
@guarded
async def monitoring_overview(runtime: ToolRuntime[HRRequestContext]) -> list[dict]:
    """Every scheduled check the signed-in user may see: how many findings are open, when it last ran and whether it worked."""
    return await service.overview(runtime.context)


@tool
@guarded
async def list_monitor_findings(runtime: ToolRuntime[HRRequestContext], monitor: str | None = None, status: str = "open", employee_code: str | None = None) -> list[dict]:
    """Findings from the scheduled checks, most severe first. `monitor` is a name from monitoring_overview (for example probation_ending, compliance:minimum_wage, anomaly:late_pattern).
    status: open (default), acknowledged, resolved or all. At most 50 are returned. Findings are flags for a person to review, never conclusions about anyone."""
    rows = await service.list_findings(runtime.context, monitor=monitor, status=status, employee_code=employee_code, limit=50)
    return rows


@tool
@guarded
async def check_policy_conflicts(runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Compare the active policy documents and list rules stated with different numbers in different documents (for example annual leave days), with the documents and clauses involved."""
    return await conflicts.find_conflicts(runtime.context)
