from fastapi import APIRouter, Depends, Query, Request

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx, read_capped
from hr_agent.modules.attendance import service
from hr_agent.modules.attendance.schemas import ImportOut, MonthSummary

router = APIRouter(prefix="/api/v1", tags=["attendance"])


@router.post("/attendance/import", response_model=ImportOut)
async def import_attendance(request: Request, ctx: HRRequestContext = Depends(current_ctx)):
    """Body is the CSV text (Content-Type: text/csv). Columns: employee_code,date,check_in,check_out."""
    return await service.import_csv(ctx, await read_capped(request, service.MAX_BYTES))


@router.get("/attendance/me", response_model=MonthSummary)
async def my_month(month: str | None = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"), ctx: HRRequestContext = Depends(current_ctx)):
    return await service.summary(ctx, month)
