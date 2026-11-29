from fastapi import APIRouter, Depends, HTTPException, Request

from hr_agent.agents.context import HRRequestContext
from hr_agent.api.deps import current_ctx
from hr_agent.modules.attendance import service
from hr_agent.modules.attendance.schemas import ImportOut

router = APIRouter(prefix="/api/v1", tags=["attendance"])


@router.post("/attendance/import", response_model=ImportOut)
async def import_attendance(request: Request, ctx: HRRequestContext = Depends(current_ctx)):
    """Body is the CSV text (Content-Type: text/csv). Columns: employee_code,date,check_in,check_out."""
    if int(request.headers.get("content-length") or 0) > service.MAX_BYTES:
        raise HTTPException(413, "File too large")
    return await service.import_csv(ctx, await request.body())
