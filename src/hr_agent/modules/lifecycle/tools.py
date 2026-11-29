"""Agent tools for lifecycle. Employee codes and task titles only (no names, no pay). Nothing here completes a task or changes an employee record."""
from datetime import date

from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.toolkit import guarded
from hr_agent.modules.lifecycle import service


def _day(v: str) -> date:
    return date.fromisoformat(v.strip())


def _j(d: dict) -> dict:
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in d.items()}


@tool
@guarded
async def list_workflows(runtime: ToolRuntime[HRRequestContext], status: str | None = None, kind: str | None = None) -> list[dict]:
    """Lifecycle workflows the user may see (HR: all; a manager: their direct reports). Filters: status open|completed, kind onboarding|offboarding|transfer.
    Returns employee code, kind, status, tasks done of total and overdue tasks."""
    return [_j({k: v for k, v in w.items() if k not in ("started_at", "completed_at")}) for w in await service.list_workflows(runtime.context, status=status, kind=kind)]


@tool
@guarded
async def get_workflow_status(employee_code: str, runtime: ToolRuntime[HRRequestContext], kind: str | None = None) -> dict:
    """Progress of one employee's workflow (latest, open first): each task with owner department, due date, done or open, and whether it is overdue."""
    w = await service.get_workflow(runtime.context, employee_code=employee_code, kind=kind)
    return _j({**{k: v for k, v in w.items() if k not in ("tasks", "started_at", "completed_at", "params")},
               "tasks": [_j({k: t[k] for k in ("title", "owner_department", "due_date", "status", "overdue")}) for t in w["tasks"]]})


@tool
@guarded
async def preview_offboarding(employee_code: str, resignation_date: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Before proposing an offboarding: notice days, tentative last working day and unused annual leave days for an employee who resigned on resignation_date (YYYY-MM-DD). No salary figures."""
    return _j(await service.preview_offboarding(runtime.context, employee_code, _day(resignation_date)))


@tool
@guarded
async def start_onboarding(employee_code: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Start the onboarding checklist for an employee whose record HR already created with status 'onboarding'. Creates the cross-department tasks. The user confirms first."""
    return _j(await service.start_onboarding(runtime.context, employee_code))


@tool
@guarded
async def propose_offboarding(employee_code: str, resignation_date: str, runtime: ToolRuntime[HRRequestContext], last_working_day: str | None = None) -> dict:
    """Propose offboarding for an employee who has resigned (dates YYYY-MM-DD). Without last_working_day it is resignation date plus the notice period. Only creates an approval
    request for the HR manager; nothing changes until they approve. The user confirms first."""
    return _j(await service.propose_offboarding(runtime.context, employee_code, _day(resignation_date), _day(last_working_day) if last_working_day else None))


@tool
@guarded
async def propose_transfer(employee_code: str, to_department_code: str, effective_date: str, runtime: ToolRuntime[HRRequestContext], to_manager_code: str | None = None) -> dict:
    """Propose moving an employee to another department (code such as ENG, SAL, HR) and optionally a new manager (employee code), effective on a date YYYY-MM-DD within 90 days.
    Only creates an approval request for the HR manager. Pay and designation do not change. The user confirms first."""
    return _j(await service.propose_transfer(runtime.context, employee_code, to_department_code, _day(effective_date), to_manager_code))
