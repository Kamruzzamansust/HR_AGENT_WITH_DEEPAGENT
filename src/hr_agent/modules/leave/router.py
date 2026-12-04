"""Leave for the web app: the same service the assistant's leave tools use, so the rules are identical."""
from datetime import date

from fastapi import APIRouter, Depends

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.leave import credits, service
from hr_agent.modules.leave.schemas import Away, Balance, CancelOut, CheckOut, ClaimIn, CompRules, CreditIn, CreditRow, CreditSent, LeaveIn, LeaveRequestRow, MyCredits, SubmitOut

router = APIRouter(prefix="/api/v1/leave", tags=["leave"])


@router.get("/balances/me", response_model=list[Balance])
async def my_balances(year: int | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.balances(ctx, year)


@router.get("/requests/me", response_model=list[LeaveRequestRow])
async def my_requests(ctx: HRRequestContext = Depends(current_ctx)):
    return await service.my_requests(ctx, limit=30)


@router.post("/requests/check", response_model=CheckOut)
async def check(body: LeaveIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.check(ctx, body.leave_type, body.start_date, None if body.half_day else body.end_date, half_day=body.half_day)


@router.post("/requests", response_model=SubmitOut)
async def submit(body: LeaveIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.submit(ctx, body.leave_type, body.start_date, body.start_date if body.half_day else body.end_date, body.reason, body.half_day)


@router.post("/requests/{leave_request_id}/cancel", response_model=CancelOut)
async def cancel(leave_request_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.cancel(ctx, leave_request_id)


@router.get("/calendar", response_model=list[Away])
async def calendar(start: date, end: date, ctx: HRRequestContext = Depends(current_ctx)):
    return await service.team_calendar(ctx, start, end)


@router.get("/credits/me", response_model=MyCredits)
async def my_credits(ctx: HRRequestContext = Depends(current_ctx)):
    return await credits.mine(ctx)


@router.post("/credits/claim", status_code=201, response_model=CreditSent)
async def claim_comp_day(body: ClaimIn, ctx: HRRequestContext = Depends(current_ctx)):
    """Ask for a compensatory day for working on a weekly holiday, public holiday or rostered day off (the line manager approves)."""
    return await credits.claim(ctx, body.work_date, body.note)


@router.get("/credits", response_model=list[CreditRow])
async def recent_credits(ctx: HRRequestContext = Depends(current_ctx)):
    return await credits.recent(ctx)


@router.post("/credits", status_code=201, response_model=CreditSent)
async def credit_leave(body: CreditIn, ctx: HRRequestContext = Depends(current_ctx)):
    """HR adds days to someone's leave; the HR manager approves."""
    return await credits.credit(ctx, body.employee_code, body.leave_type, body.days, body.year, body.reason)


@router.put("/policies/compensatory", response_model=CompRules)
async def set_comp_rules(body: CompRules, ctx: HRRequestContext = Depends(current_ctx)):
    return await credits.set_rules(ctx, body.expires_after_days, body.min_worked_minutes)
