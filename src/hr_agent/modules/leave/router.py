"""Leave for the web app: the same service the assistant's leave tools use, so the rules are identical."""
from datetime import date

from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.leave import service
from hr_agent.modules.leave.schemas import Away, Balance, CancelOut, CheckOut, LeaveIn, LeaveRequestRow, SubmitOut

router = APIRouter(prefix="/api/v1/leave", tags=["leave"])


@router.get("/balances/me", response_model=list[Balance])
async def my_balances(year: int | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.balances(ctx, year)


@router.get("/requests/me", response_model=list[LeaveRequestRow])
async def my_requests(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.my_requests(ctx, limit=30)


@router.post("/requests/check", response_model=CheckOut)
async def check(body: LeaveIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.check(ctx, body.leave_type, body.start_date, body.end_date)


@router.post("/requests", response_model=SubmitOut)
async def submit(body: LeaveIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.submit(ctx, body.leave_type, body.start_date, body.end_date, body.reason)


@router.post("/requests/{leave_request_id}/cancel", response_model=CancelOut)
async def cancel(leave_request_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.cancel(ctx, leave_request_id)


@router.get("/calendar", response_model=list[Away])
async def calendar(start: date, end: date, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.team_calendar(ctx, start, end)
