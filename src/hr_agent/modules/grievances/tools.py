"""Agent tools for grievances. Intake and status only: the assistant records a category and routes it. It never collects the story, investigates, judges or resolves."""
from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.toolkit import guarded
from hr_agent.modules.grievances import service


def _j(d: dict) -> dict:
    return {k: (v.isoformat(timespec="minutes") if hasattr(v, "isoformat") and hasattr(v, "hour") else v.isoformat() if hasattr(v, "isoformat") else v) for k, v in d.items()}


@tool
@guarded
async def register_grievance(category: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Record a workplace concern for the signed-in user and route it to a human HR officer. Give ONLY the category, exactly one of: Workplace harassment,
    Manager-related issues, Salary dispute, Workplace conflict, Discrimination, Workplace safety, Unfair treatment, Other.
    Never pass or ask for the story, names or details: the officer takes those in confidence. The user confirms first."""
    return _j(await service.register(runtime.context, category))


@tool
@guarded
async def get_my_grievance_status(runtime: ToolRuntime[HRRequestContext]) -> list[dict]:
    """Status of the signed-in user's own grievance cases: case code, category, status, whether HR has acknowledged it, and the acknowledgement deadline."""
    return [_j({k: v for k, v in c.items() if k not in ("assigned_to_me", "employee_code")}) for c in await service.my_cases(runtime.context)]


@tool
@guarded
async def list_open_grievances(runtime: ToolRuntime[HRRequestContext], status: str | None = None) -> list[dict]:
    """For HR officers: grievance cases they may work on (HR executives: assigned to them; HR manager: all). Case code, category, severity, status, age and whether
    the 2-working-day acknowledgement is overdue. It does not show who raised a case or any detail."""
    return [_j({k: v for k, v in c.items() if k not in ("employee_code",)}) for c in await service.list_cases(runtime.context, status=status, for_agent=True)]
