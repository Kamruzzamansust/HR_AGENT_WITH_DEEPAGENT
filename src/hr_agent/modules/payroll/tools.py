"""Agent tools for payroll. Read-only: preview, check, look up a slip. There is no tool that prepares, approves, hands over or pays anything.
Employee codes only (no names). Amounts are shown only to people allowed to see them (the service decides)."""
from datetime import date

from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.agents.toolkit import guarded
from hr_agent.modules.payroll import service


def _j(v):
    if isinstance(v, dict):
        return {k: _j(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_j(x) for x in v]
    return v.isoformat() if hasattr(v, "isoformat") else v


@tool
@guarded
async def calculate_payroll_preview(year: int, month: int, runtime: ToolRuntime[HRRequestContext], employee_code: str | None = None) -> dict:
    """What payroll for a month should be, recalculated from salary records, attendance and approved unpaid leave, and how it compares with the stored run.
    Totals and counts only; add employee_code for one person's lines. Also lists staff left out (joined mid-month). Payroll officer only. Does not change anything."""
    return _j(await service.preview(runtime.context, year, month, employee_code))


@tool
@guarded
async def find_payroll_discrepancies(year: int, month: int, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Every difference between a stored payroll run and the recalculation: paid after resignation, overtime without attendance, absence not deducted, stale salary,
    net-pay arithmetic and tax errors, missing people. Employee codes and BDT differences (positive = overpaid). Payroll officer only. Does not change anything."""
    return _j(await service.find_discrepancies(runtime.context, year, month))


@tool
@guarded
async def get_payroll_run_status(runtime: ToolRuntime[HRRequestContext]) -> list[dict]:
    """Payroll runs by month with status (draft, validated, approved, handed_to_finance), headcount and totals. Summaries only. Payroll officer and HR manager."""
    return _j(await service.list_runs(runtime.context))


@tool
@guarded
async def get_salary_slip(year: int, month: int, runtime: ToolRuntime[HRRequestContext], employee_code: str | None = None) -> dict:
    """The signed-in user's own salary slip for a month (available after payroll is handed to Finance). The payroll officer may pass employee_code to look up another employee's."""
    return _j(await service.get_slip(runtime.context, year, month, employee_code, for_agent=True))


@tool
@guarded
async def estimate_final_settlement(employee_code: str, runtime: ToolRuntime[HRRequestContext], last_working_day: str | None = None,
                                    separation_type: str | None = None) -> dict:
    """Final-settlement estimate for a leaver from the company's pay policy, line by line: days worked in the last month, unused annual leave, and whatever the
    policy offers (separation pay, gratuity, provident fund, approved adjustments). For planning only: the payroll officer prepares the real one in the payroll
    screen, the HR manager approves it and Finance pays it. last_working_day is YYYY-MM-DD (default: the recorded exit date). separation_type is one of
    resignation, termination, dismissal, retirement, death, contract_end (default: from an approved termination, else resignation). Payroll officer only."""
    return _j(await service.estimate_settlement(runtime.context, employee_code, date.fromisoformat(last_working_day.strip()) if last_working_day else None, separation_type))
