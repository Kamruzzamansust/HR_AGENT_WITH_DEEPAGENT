"""Agent tools for performance and development. Employee codes only. Read and draft; the only writes are `assign_training` (after a confirmation card) and two
*proposals* (`propose_pip_update`, `propose_promotion`) that need the HR manager's approval. Nothing here changes a rating, a salary or an employment status."""
from datetime import date

from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.toolkit import guarded
from hr_agent.modules.performance import service


def _j(v):
    if isinstance(v, dict):
        return {k: _j(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_j(x) for x in v]
    return v.isoformat() if hasattr(v, "isoformat") else v


def _day(v: str) -> date:
    return date.fromisoformat(v.strip())


@tool
@guarded
async def get_appraisal_history(runtime: ToolRuntime[HRRequestContext], employee_code: str | None = None) -> dict:
    """Finalized appraisal reviews (cycle, KPI achievement %, rating 1-5, manager comment) and the KPI change since the previous cycle. No code: the signed-in user's own.
    A manager may pass a report's code; HR may pass anyone's."""
    return _j(await service.appraisal_history(runtime.context, employee_code))


@tool
@guarded
async def get_team_performance(runtime: ToolRuntime[HRRequestContext], department_code: str | None = None, cycle: str | None = None) -> dict:
    """A manager: each report's latest KPI, rating and whether they are on a PIP. HR: rating distribution by department for a cycle such as 2026-H1 (departments under 5 hidden)
    and the codes rated 1 or 2. Optional department_code (HR only)."""
    return _j(await service.team_performance(runtime.context, department_code, cycle))


@tool
@guarded
async def generate_appraisal_summary(runtime: ToolRuntime[HRRequestContext], employee_code: str | None = None) -> dict:
    """A factual DRAFT summary of one person's performance for the manager to edit: latest rating and KPI trend, PIP status, skill gaps, overdue mandatory training.
    It never suggests a rating, pay change or promotion. No code: the signed-in user's own."""
    return _j(await service.appraisal_summary(runtime.context, employee_code))


@tool
@guarded
async def analyze_skill_gaps(runtime: ToolRuntime[HRRequestContext], employee_code: str | None = None, department_code: str | None = None) -> dict:
    """Skill gaps against the requirements of the person's designation (required vs current level 1-5; 0 means no level recorded). With employee_code (or none for yourself): one person.
    With department_code (HR, or a manager for their own reporting line): which skills most people are below the requirement in; groups under 5 are refused."""
    return _j(await service.skill_gaps(runtime.context, employee_code, department_code))


@tool
@guarded
async def list_incomplete_mandatory_training(runtime: ToolRuntime[HRRequestContext], department_code: str | None = None, overdue_only: bool = True) -> dict:
    """Mandatory training not yet completed: yours (employee), your reports' (manager) or everyone's (HR, optional department_code). overdue_only=false also lists items not yet due."""
    return _j(await service.incomplete_training(runtime.context, department_code=department_code, overdue_only=overdue_only))


@tool
@guarded
async def training_report(runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Mandatory-training completion by programme and by department (departments under 5 people hidden). HR roles only."""
    return _j(await service.training_report(runtime.context))


@tool
@guarded
async def recommend_training(runtime: ToolRuntime[HRRequestContext], employee_code: str | None = None) -> dict:
    """Programmes that would close a person's skill gaps, skills with no matching programme, and mandatory training still to complete. Suggestions only; nothing is assigned.
    No code: the signed-in user's own."""
    return _j(await service.recommend_training(runtime.context, employee_code))


@tool
@guarded
async def get_pip_status(runtime: ToolRuntime[HRRequestContext], employee_code: str | None = None) -> dict:
    """A person's performance improvement plans (active and past) with days left. No code: yours. A manager may pass a report's code; HR anyone's."""
    return _j(await service.pips(runtime.context, employee_code))


@tool
@guarded
async def list_active_pips(runtime: ToolRuntime[HRRequestContext]) -> list[dict]:
    """Every active PIP in scope (HR: all; manager: reports) with days left and whether the end date has passed and a review is due."""
    return _j(await service.list_active_pips(runtime.context))


@tool
@guarded
async def assign_training(employee_code: str, programme: str, due_date: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Assign a training programme (exact name from recommend_training) to an employee with a due date YYYY-MM-DD within a year. HR roles only. The user confirms first."""
    return _j(await service.assign_training(runtime.context, employee_code, programme, _day(due_date)))


@tool
@guarded
async def update_pip_status(employee_code: str, action: str, runtime: ToolRuntime[HRRequestContext], new_end_date: str | None = None) -> dict:
    """Propose to 'complete' or 'extend' an active PIP (extend needs new_end_date YYYY-MM-DD, at most 60 days after the current end). Only creates an approval request for the
    HR manager; nothing changes until they approve. Starting a PIP is a manual HR procedure. HR executive only. The user confirms first."""
    return _j(await service.propose_pip_update(runtime.context, employee_code, action, _day(new_end_date) if new_end_date else None))


@tool
@guarded
async def propose_promotion(employee_code: str, new_designation: str, increment_pct: int, effective_date: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Propose a one-level promotion (same department, up to senior level) with a percentage increment 5-25 and an effective date YYYY-MM-DD within 30 days. The proposer never needs
    the salary. Only creates an approval request for the HR manager; eligibility (tenure, rating, no PIP, pay band) is checked now and again at approval. The user confirms first."""
    return _j(await service.propose_promotion(runtime.context, employee_code, new_designation, increment_pct, _day(effective_date)))
