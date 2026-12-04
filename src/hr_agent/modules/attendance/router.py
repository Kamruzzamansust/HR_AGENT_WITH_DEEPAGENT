from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx, read_capped
from hr_agent.modules.attendance import home_office, overtime, rosters, service
from hr_agent.modules.attendance.schemas import (
    HomeOfficeCancelled,
    HomeOfficeMine,
    HomeOfficePolicyOut,
    HomeOfficeSent,
    ImportOut,
    MonthSummary,
    MyRoster,
    OvertimeApproved,
    OvertimeMonth,
    RosterSaved,
    RosterWeek,
)

router = APIRouter(prefix="/api/v1", tags=["attendance"])


@router.post("/attendance/import", response_model=ImportOut)
async def import_attendance(request: Request, ctx: HRRequestContext = Depends(current_ctx)):
    """Body is the CSV text (Content-Type: text/csv). Columns: employee_code,date,check_in,check_out."""
    return await service.import_csv(ctx, await read_capped(request, service.MAX_BYTES))


@router.get("/attendance/me", response_model=MonthSummary)
async def my_month(month: str | None = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"), ctx: HRRequestContext = Depends(current_ctx)):
    return await service.summary(ctx, month)


class RosterIn(BaseModel):
    entries: list[rosters.Entry] = Field(min_length=1, max_length=rosters.MAX_ENTRIES)


@router.get("/rosters", response_model=RosterWeek)
async def roster_week(start: date, days: int = Query(default=7, ge=1, le=31), department_code: str | None = None, ctx: HRRequestContext = Depends(current_ctx)):
    """HR: anyone (optionally one department); a manager: their direct reports."""
    return await rosters.week(ctx, start, department_code, days)


@router.put("/rosters", response_model=RosterSaved)
async def save_roster(body: RosterIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await rosters.save(ctx, body.entries)


@router.get("/rosters/me", response_model=MyRoster)
async def my_roster(start: date, ctx: HRRequestContext = Depends(current_ctx)):
    return await rosters.mine(ctx, start)


class OvertimeApproveIn(BaseModel):
    employee_code: str = Field(max_length=12)
    month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")


@router.get("/attendance/overtime", response_model=OvertimeMonth)
async def overtime_month(month: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"), ctx: HRRequestContext = Depends(current_ctx)):
    """Overtime of the people you roster (a manager: direct reports; HR: everyone), with what payroll will pay."""
    return await overtime.team(ctx, month)


@router.post("/attendance/overtime/approve", response_model=OvertimeApproved)
async def approve_overtime(body: OvertimeApproveIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await overtime.approve(ctx, body.employee_code, body.month)


class HomeOfficeIn(BaseModel):
    start_date: date
    end_date: date
    reason: str = Field(default="", max_length=200)


class HomeOfficePolicyIn(BaseModel):
    enabled: bool
    max_days_per_month: int = Field(ge=1, le=home_office.MAX_CAP)


@router.get("/attendance/home-office/me", response_model=HomeOfficeMine)
async def my_home_office(ctx: HRRequestContext = Depends(current_ctx)):
    return await home_office.mine(ctx)


@router.post("/attendance/home-office", response_model=HomeOfficeSent, status_code=201)
async def ask_home_office(body: HomeOfficeIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await home_office.request(ctx, body.start_date, body.end_date, body.reason)


@router.post("/attendance/home-office/{home_office_id}/cancel", response_model=HomeOfficeCancelled)
async def cancel_home_office(home_office_id: int, ctx: HRRequestContext = Depends(current_ctx)):
    return await home_office.cancel(ctx, home_office_id)


@router.put("/attendance/home-office/policy", response_model=HomeOfficePolicyOut)
async def set_home_office_policy(body: HomeOfficePolicyIn, ctx: HRRequestContext = Depends(current_ctx)):
    return await home_office.set_policy(ctx, body.enabled, body.max_days_per_month)
