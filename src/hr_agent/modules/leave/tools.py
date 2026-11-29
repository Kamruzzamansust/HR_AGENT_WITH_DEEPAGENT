from typing import Literal

from langchain.tools import ToolRuntime, tool

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import rbac
from hr_agent.modules.leave import service

LeaveType = Literal["annual", "casual", "sick", "maternity", "paternity", "unpaid"]


def _day(value: str):
    from datetime import date
    return date.fromisoformat(value.strip())


@tool
async def get_leave_balance(runtime: ToolRuntime[HRRequestContext], year: int | None = None) -> list[dict]:
    """The signed-in user's leave balances: entitled, used, pending or upcoming, and available days per leave type."""
    rbac.authorize(runtime.context, "leave.read_self")
    return await service.balances(runtime.context.employee_id, year)


@tool
async def list_my_leave_requests(runtime: ToolRuntime[HRRequestContext]) -> list[dict]:
    """The signed-in user's 10 most recent leave requests with their status (pending, approved, rejected, cancelled)."""
    rbac.authorize(runtime.context, "leave.read_self")
    return await service.my_requests(runtime.context.employee_id)


@tool
async def validate_leave_request(leave_type: LeaveType, start_date: str, runtime: ToolRuntime[HRRequestContext],
                                 end_date: str | None = None, days: int | None = None) -> dict:
    """Check a leave request against policy WITHOUT submitting it. Dates are YYYY-MM-DD. Give exactly one of end_date or days
    (days = working days counted from start_date). Returns ok, errors, warnings, the resolved end_date, days used, and who must approve."""
    try:
        return await service.check(runtime.context, leave_type, _day(start_date), _day(end_date) if end_date else None, days)
    except ValueError as exc:
        return {"ok": False, "errors": [f"Invalid input: {exc}"]}


@tool
async def submit_leave_request(leave_type: LeaveType, start_date: str, end_date: str, reason: str, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Submit a leave request for approval. Use the exact start_date and end_date returned by validate_leave_request. The user confirms first.
    This only sends the request to the approver; it does not approve it. For sick leave do not ask for or include any medical detail."""
    try:
        return await service.submit(runtime.context, leave_type, _day(start_date), _day(end_date), reason)
    except ValueError as exc:
        return {"submitted": False, "errors": [f"Invalid input: {exc}"]}


@tool
async def cancel_my_leave_request(leave_request_id: int, runtime: ToolRuntime[HRRequestContext]) -> dict:
    """Withdraw one of the signed-in user's own PENDING leave requests (ids come from list_my_leave_requests). The user confirms first."""
    return await service.cancel(runtime.context, leave_request_id)
